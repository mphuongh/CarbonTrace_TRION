"""Independent Berkeley reconstructions and labelled schema robustness."""

import hashlib
import sys
import time
from collections import Counter
from decimal import Decimal

from web3 import Web3

from common import ROOT, Chain, digest, read_csv, t_summary
from indexing import Index, ledger, verify

sys.path.insert(0, str(ROOT / "src"))
from carbontrace.data import normalize


def replay_input(run):
    path = ROOT / run.config["replay_input"]
    rows = read_csv(path)
    assert len(rows) == 100 and {r["registry"] for r in rows} == {"ACR"}
    assert len({r["canonical_key"] for r in rows}) == len({r["token_id"] for r in rows}) == len(rows)
    return path, rows


def eligible_workbook_rows(run):
    from openpyxl import load_workbook

    _, original = replay_input(run)
    path = ROOT / "data/raw/Voluntary-Registry-Offsets-Database--v2026-08.xlsx"
    source_hash = digest(path)
    assert {r["source_hash"] for r in original} == {source_hash}
    rejected = {int(row["excel_row"]) for row in read_csv(ROOT / "data/processed/berkeley_rejected_manifest.csv")}
    book = load_workbook(path, read_only=True, data_only=True)
    selected = []
    try:
        sheet = book["PROJECTS"]
        header = next(sheet.iter_rows(min_row=4, max_row=4, max_col=23, values_only=True))
        assert header[0] == "Project ID" and header[2] == "Voluntary Registry"
        assert all(word in " ".join(header[i].split()) for i, word in (
            (15, "Total Credits Issued"), (16, "Total Credits Retired"), (17, "Total Credits Remaining"),
        ))
        for number, row in enumerate(sheet.iter_rows(min_row=5, max_col=23, values_only=True), 5):
            if number in rejected:
                continue
            registry, project_id, status = (str(row[i]).strip() for i in (2, 0, 4))
            quantities = [Decimal(str(row[i])) for i in (15, 16, 17, 22)]
            assert all(q.is_finite() and q == q.to_integral_value() for q in quantities)
            issued, retired, remaining, vintage = map(int, quantities)
            assert issued > 0 and 0 <= retired <= issued and remaining == issued - retired
            assert status in ("Active: Registered", "Completed") and 1990 <= vintage <= 2026
            canonical = f"berkeley-v2026-08|{registry}|{project_id}"
            selected.append({
                "excel_row": number, "source_id": "berkeley-v2026-08", "registry": registry, "project_id": project_id,
                "canonical_key": canonical, "token_id": int.from_bytes(Web3.keccak(text=canonical), "big"),
                "vintage": vintage, "status": status, "issued": issued, "retired": retired, "remaining": remaining,
                "unit": "tCO2e", "source_hash": source_hash,
            })
    finally:
        book.close()
    selected.sort(key=lambda r: (r["registry"], r["project_id"]))
    assert len(selected) == len({r["token_id"] for r in selected}) == 967
    assert Counter(r["registry"] for r in selected) == {"ACR": 608, "CAR": 359}
    assert [{k: str(r[k]) for k in original[0]} for r in selected[:100]] == original
    return selected


def execute_replay(chain, rows):
    started = time.perf_counter()
    expected = {}
    for pid, row in enumerate(rows, 1):
        project_key = row["canonical_key"]
        token = int(row["token_id"])
        assert token == int.from_bytes(chain.w3.keccak(text=project_key), "big")
        issued, retired, remaining = (int(row[k]) for k in ("issued", "retired", "remaining"))
        assert 0 <= retired <= issued and issued > 0 and remaining == issued - retired
        source_hash = bytes.fromhex(row["source_hash"])
        issue_key = chain.w3.keccak(text=f"carbontrace|mint|{project_key}")
        retire_key = chain.w3.keccak(text=f"carbontrace|retire|{project_key}")
        chain.project(pid, issued, source_hash)
        chain.tx("issueCredits", (pid, token, issued, issue_key), chain.admin)
        if retired:
            chain.tx("retireCredits", (token, retired, retire_key), chain.holder)
        expected[token] = (pid, row, issued, retired, remaining, issue_key, retire_key)

    execution_seconds = time.perf_counter() - started
    index = Index(chain)
    index.sync()
    indexed_counts, _, projects = ledger(chain, index.logs)
    verified = verify(chain, index)
    assert verified["exact_event_match"] and len(verified["missing"]) == len(verified["extra"]) == 0
    per_token = {row["token"]: row for row in verified["supply_checks"]}
    assert expected.keys() == per_token.keys() == indexed_counts.keys() == projects.keys()
    checks = []
    for token, (pid, row, issued, retired, remaining, issue_key, retire_key) in expected.items():
        contract_project = chain.view("readProject", pid)
        indexed = per_token[token]
        observed = {
            "registry": row["registry"], "project_id": row["project_id"], "token_id": token,
            "source_issued": issued, "source_retired": retired, "source_remaining": remaining,
            "event_issued": indexed["event_issued"], "event_retired": indexed["event_retired"],
            "event_remaining": indexed["event_issued"] - indexed["event_retired"],
            "chain_issued": contract_project[4], "chain_retired": contract_project[5],
            "chain_supply": indexed["token_supply"], "chain_holder_sum": indexed["chain_holder_sum"],
            "source_digest_match": contract_project[1].hex() == row["source_hash"],
            "project_id_match": projects[token] == pid == chain.view("batch_project", token),
            "operation_keys_match": chain.view("used_replay_keys", issue_key) is True
            and chain.view("used_replay_keys", retire_key) == bool(retired),
            "owner_quota_match": contract_project[0] == chain.holder
            and contract_project[2] == 2 and contract_project[3] == issued,
            "holder_state_match": indexed["matches"],
        }
        observed["exact"] = (
            all(observed[key] for key in ("source_digest_match", "project_id_match", "operation_keys_match",
                                          "owner_quota_match", "holder_state_match"))
            and issued == observed["event_issued"] == contract_project[4]
            and retired == observed["event_retired"] == contract_project[5]
            and remaining == observed["event_remaining"] == indexed["token_supply"] == indexed["chain_holder_sum"]
        )
        checks.append(observed)
    metrics = {
        "projects": len(checks), "exact_rows": sum(row["exact"] for row in checks),
        "issue_receipts": len(rows), "retire_receipts": sum(int(r["retired"]) > 0 for r in rows),
        "indexed_logs": verified["indexed_logs"], "missing_logs": len(verified["missing"]),
        "supply_mismatches": verified["supply_mismatches"],
        "issued": sum(row["source_issued"] for row in checks), "retired": sum(row["source_retired"] for row in checks),
        "remaining": sum(row["source_remaining"] for row in checks), "execution_seconds": execution_seconds,
        "reconciliation_seconds": time.perf_counter() - started - execution_seconds,
    }
    return metrics, checks, index.snapshot()


def run_replay(run):
    path, rows = replay_input(run)
    repetitions = []
    run.write_json("T1-02_input.json", {"path": path.relative_to(ROOT).as_posix(), "sha256": digest(path),
                                        "scope": "original ACR-only manifest", "projects": len(rows),
                                        "source_hash": rows[0]["source_hash"]})
    for i in range(1, run.config["replay_repetitions"] + 1):
        label = f"T1-02-{i}"
        with run.case(label, repetition=i) as outcome:
            metrics, records, index = execute_replay(Chain(run, label), rows)
            run.write_csv(f"{label}/projects.csv", records)
            run.write_json(f"{label}/canonical_index.json", index)
            run.write_json(f"{label}/totals.json", metrics)
            outcome.update(metrics)
            assert metrics["exact_rows"] == len(rows) and metrics["supply_mismatches"] == 0
            repetitions.append(metrics)
    if repetitions:
        fields = ("exact_rows", "issued", "retired", "remaining", "execution_seconds", "reconciliation_seconds")
        run.write_csv("T1-02_summary.csv", [{"metric": k, **t_summary([r[k] for r in repetitions])} for k in fields])


def schema_cases(run):
    example = {"source_id": "SYNTHETIC-T7", "registry": "DEMO", "project_id": "A-001",
               "vintage": "2021", "unit": "tCO2e", "issued": "100", "retired": "35", "status": "Issued"}
    cases = [
        ("complete", [example], 1, []),
        ("missing-amounts", [{k: v for k, v in example.items() if k not in ("issued", "retired")}], 0, ["E04"]),
        ("duplicate-id", [example, example.copy()], 1, ["E07"]),
    ]
    for name, source, accept_count, reject_codes in cases:
        label = f"T7-01-{name}"
        with run.case(label, source_type="synthetic") as outcome:
            encoded = repr(source).encode("utf-8")
            source_hash = hashlib.sha256(encoded).hexdigest()
            accepted, rejected = normalize(source, source_hash)
            assert (accepted, rejected) == normalize(source, source_hash)
            reasons = sorted({reason for row in rejected for reason in row["reason_codes"].split("|")})
            run.write_json(f"{label}.json", {"input": source, "accepted": accepted, "rejected": rejected})
            outcome.update(accepted=len(accepted), rejected=len(rejected), reasons="|".join(reasons))
            assert len(accepted) == accept_count and reasons == reject_codes


def inspect_zenodo(run):
    from openpyxl import load_workbook

    path = ROOT / "data/raw/zenodo-11175474.xlsx"
    with run.case("T7-01-source-inspection") as outcome:
        if not path.is_file():
            run.write_json("T7-01_zenodo.json", {
                "url": "https://zenodo.org/records/11175474", "available": False,
                "reason": "Verified workbook absent locally. Synthetic schema fallback used.",
            })
            outcome["replay_eligible"] = False
            return
        content = path.read_bytes()
        assert hashlib.md5(content).hexdigest() == "0943f2156a72dd8b90f06146c5d9e727"
        book = load_workbook(path, read_only=True, data_only=True)
        sheets = {}
        try:
            for sheet in book:
                sheets[sheet.title] = {
                    "rows": sheet.max_row, "columns": sheet.max_column,
                    "headers": list(sheet.iter_rows(min_row=1, max_row=5, max_col=min(sheet.max_column, 35),
                                                    values_only=True)),
                }
        finally:
            book.close()
        run.write_json("T7-01_zenodo.json", {
            "url": "https://zenodo.org/records/11175474", "available": True, "sha256": digest(path),
            "sheets": sheets, "replay_eligible": False,
            "reason": "Full Dashboard records 2022/2023 conventional annual flows and separate novel purchases/deliveries. "
                      "The available fields do not supply matching lifetime opening balances and cumulative totals.",
            "note": "The publisher describes overlap with Berkeley v10. Synthetic schema cases remain separate.",
        })
        outcome.update(sheets=len(sheets), replay_eligible=False)


def run_extra(run):
    inspect_zenodo(run)
    schema_cases(run)
    label = "mixed-berkeley-sensitivity"
    with run.case(label, planned=False) as outcome:
        eligible = eligible_workbook_rows(run)
        selected = [r for r in eligible if r["registry"] == "ACR"][:50] + [r for r in eligible if r["registry"] == "CAR"][:50]
        run.write_csv(f"{label}/input.csv", selected)
        metrics, records, index = execute_replay(Chain(run, label), selected)
        run.write_csv(f"{label}/projects.csv", records)
        run.write_json(f"{label}/canonical_index.json", index)
        run.write_json(f"{label}/totals.json", metrics)
        outcome.update(**metrics)
        assert metrics["exact_rows"] == 100 and metrics["supply_mismatches"] == 0
