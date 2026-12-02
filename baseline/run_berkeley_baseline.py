"""T6 PostgreSQL Berkeley aggregate-registry baseline.

Reads the CarbonTrace Berkeley manifest and exercises an audited PostgreSQL
registry using real SQL transactions. Does not benchmark token transfers:
the existing SQL schema models project-level issuance/retirement only.

Usage:
    python baseline/run_berkeley_baseline.py --reset
    python baseline/run_berkeley_baseline.py  # rejects existing IDs

DATABASE_URL must point to a disposable, dedicated local database.
--reset TRUNCATES project and audit_log; do not use on shared data.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import statistics
import time
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data/processed/berkeley_replay_manifest.csv"
OUTPUT = ROOT / "results/baseline"


def operation_id(project_id: str, action: str) -> str:
    """Deterministic application-level idempotency key for one snapshot replay."""
    payload = f"carbontrace:T6:berkeley-v2026-08:{project_id}:{action}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_manifest(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        required = {"canonical_key", "issued", "retired", "remaining"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"Missing CSV columns: {required - set(reader.fieldnames or [])}")
        records = []
        seen = set()
        for row in reader:
            key = row["canonical_key"].strip()
            issued = int(row["issued"])
            retired = int(row["retired"])
            remaining = int(row["remaining"])
            if not key or key in seen:
                raise ValueError(f"Empty or duplicate project key: {key!r}")
            if not (0 <= retired <= issued and issued > 0 and remaining == issued - retired):
                raise ValueError(f"Invalid balances for project {key}")
            # SQL schema uses signed BIGINT.
            if issued > (2**63 - 1):
                raise ValueError(f"Project amount exceeds PostgreSQL BIGINT: {key}")
            seen.add(key)
            records.append({"project_id": key, "issued": issued,
                            "retired": retired, "remaining": remaining})
    if not records:
        raise ValueError("Manifest is empty")
    return records


def run(conn: psycopg.Connection, records: list[dict]) -> list[dict]:
    operation_rows = []
    for r in records:
        pid, issued, retired = r["project_id"], r["issued"], r["retired"]
        begin = time.perf_counter_ns()
        # One committed SQL transaction per project; real database I/O.
        with conn.transaction():
            conn.execute("INSERT INTO project (id,quota) VALUES (%s,%s)", (pid, issued))
            issue_start = time.perf_counter_ns()
            changed = conn.execute(
                "UPDATE project SET issued=issued+%s "
                "WHERE id=%s AND issued+%s<=quota RETURNING issued",
                (issued, pid, issued),
            ).fetchone()
            if changed is None or changed[0] != issued:
                raise AssertionError(f"Failed issue for {pid}")
            conn.execute(
                "INSERT INTO audit_log (operation_id,project_id,actor,action,amount) "
                "VALUES (%s,%s,%s,'issue',%s)",
                (operation_id(pid, "issue"), pid, "authorized_issuer", issued),
            )
            issue_ms = (time.perf_counter_ns() - issue_start) / 1e6
            retire_ms = 0.0
            if retired:
                retire_start = time.perf_counter_ns()
                changed = conn.execute(
                    "UPDATE project SET retired=retired+%s "
                    "WHERE id=%s AND retired+%s<=issued RETURNING retired",
                    (retired, pid, retired),
                ).fetchone()
                if changed is None or changed[0] != retired:
                    raise AssertionError(f"Failed retirement for {pid}")
                conn.execute(
                    "INSERT INTO audit_log (operation_id,project_id,actor,action,amount) "
                    "VALUES (%s,%s,%s,'retire',%s)",
                    (operation_id(pid, "retire"), pid, "authorized_holder", retired),
                )
                retire_ms = (time.perf_counter_ns() - retire_start) / 1e6
        # Includes per-project transaction commit; excludes initial schema/load.
        operation_rows.append({
            "project_id": pid,
            "issued": issued,
            "retired": retired,
            "remaining": r["remaining"],
            "issue_sql_ms": round(issue_ms, 6),
            "retire_sql_ms": round(retire_ms, 6),
            "project_transaction_ms": round((time.perf_counter_ns() - begin) / 1e6, 6),
        })
    return operation_rows


def verify(conn: psycopg.Connection, records: list[dict]) -> list[dict]:
    expected = {r["project_id"]: r for r in records}
    rows = conn.execute(
        "SELECT id, quota, issued, retired FROM project ORDER BY id"
    ).fetchall()
    if len(rows) != len(expected):
        raise AssertionError(f"Project count mismatch: {len(rows)} != {len(expected)}")
    validation = []
    for pid, quota, issued, retired in rows:
        src = expected[pid]
        ok = (quota == src["issued"] and issued == src["issued"]
              and retired == src["retired"] and issued - retired == src["remaining"])
        validation.append({"project_id": pid, "issued_match": issued == src["issued"],
                           "retired_match": retired == src["retired"],
                           "remaining_match": issued - retired == src["remaining"],
                           "status": "pass" if ok else "fail"})
    expected_audit = len(records) + sum(r["retired"] > 0 for r in records)
    actual_audit = conn.execute("SELECT count(*) FROM audit_log").fetchone()[0]
    if actual_audit != expected_audit:
        raise AssertionError(f"Audit count mismatch: {actual_audit} != {expected_audit}")
    if any(r["status"] != "pass" for r in validation):
        raise AssertionError("One or more project balances failed verification")
    return validation


def csv_write(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--reset", action="store_true",
                        help="Delete ALL existing project/audit rows in target DB before replay")
    args = parser.parse_args()

    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        raise SystemExit("DATABASE_URL is required; use a dedicated disposable local database")
    records = load_manifest(args.input)
    total_start = time.perf_counter_ns()
    with psycopg.connect(dsn, autocommit=True) as conn:
        # Bootstraps the original existing schema.
        conn.execute((ROOT / "baseline/schema.sql").read_text(encoding="utf-8"))
        count = conn.execute("SELECT count(*) FROM project").fetchone()[0]
        count_audit = conn.execute("SELECT count(*) FROM audit_log").fetchone()[0]
        if count or count_audit:
            if not args.reset:
                raise SystemExit("Database contains baseline records. Re-run with --reset ONLY on a dedicated disposable database.")
            with conn.transaction():
                conn.execute("TRUNCATE TABLE audit_log, project RESTART IDENTITY")
        operations = run(conn, records)
        checks = verify(conn, records)
        version = conn.execute("SHOW server_version").fetchone()[0]
    elapsed_s = (time.perf_counter_ns() - total_start) / 1e9
    OUTPUT.mkdir(parents=True, exist_ok=True)
    csv_write(OUTPUT / "berkeley_operations.csv", operations)
    csv_write(OUTPUT / "berkeley_reconciliation.csv", checks)
    summary = {
        "dataset": str(args.input.relative_to(ROOT)) if args.input.is_relative_to(ROOT) else str(args.input),
        "projects": len(records),
        "projects_verified": sum(x["status"] == "pass" for x in checks),
        "audit_rows": len(records) + sum(x["retired"] > 0 for x in records),
        "total_issued": sum(r["issued"] for r in records),
        "total_retired": sum(r["retired"] for r in records),
        "total_remaining": sum(r["remaining"] for r in records),
        "mean_project_transaction_ms": statistics.mean(x["project_transaction_ms"] for x in operations),
        "median_project_transaction_ms": statistics.median(x["project_transaction_ms"] for x in operations),
        "postgresql_version": version,
        "total_runtime_s_including_setup_verification": round(elapsed_s, 6),
        "note": "DB project transaction timings include commit; do not compare directly with EVM gas units or infer throughput from this sequential run.",
    }
    (OUTPUT / "berkeley_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("POSTGRESQL BERKELEY BASELINE - PASS")
    for key, value in summary.items():
        print(f"{key}: {value}")
    print(f"Outputs: {OUTPUT}")


if __name__ == "__main__":
    main()
