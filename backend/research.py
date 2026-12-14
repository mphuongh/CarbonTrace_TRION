"""Read-only loader for archived Berkeley reconciliation and gas benchmark research evidence."""

import csv
import json
from pathlib import Path
from typing import Any

from backend.config import DATA_DIR, RESULTS_DIR


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def get_berkeley_data() -> dict[str, Any]:
    """Return archived 100-project Berkeley manifest + PostgreSQL/ERC-1155 reconciliation evidence."""
    summary = _read_json(RESULTS_DIR / "baseline/berkeley_summary.json")
    manifest_rows = _read_csv(DATA_DIR / "processed/berkeley_replay_manifest.csv")
    reconcile_rows = _read_csv(RESULTS_DIR / "baseline/berkeley_reconciliation.csv")
    consistency_rows = _read_csv(RESULTS_DIR / "tables/T6_postgres_blockchain_consistency.csv")
    eligibility = _read_json(DATA_DIR / "processed/berkeley_eligibility_summary.json")

    reconcile_by_key = {row["project_id"]: row for row in reconcile_rows}

    records = []
    for row in manifest_rows:
        ckey = row["canonical_key"]
        rec = reconcile_by_key.get(ckey, {})
        records.append(
            {
                "source_id": row["source_id"],
                "registry": row["registry"],
                "project_id": row["project_id"],
                "canonical_key": ckey,
                "token_id": row["token_id"],
                "vintage": int(row["vintage"]) if row["vintage"].isdigit() else row["vintage"],
                "source_status": row["status"],
                "issued": int(row["issued"]),
                "retired": int(row["retired"]),
                "remaining": int(row["remaining"]),
                "unit": row["unit"],
                "source_hash": row["source_hash"],
                "issued_match": rec.get("issued_match") == "True",
                "retired_match": rec.get("retired_match") == "True",
                "remaining_match": rec.get("remaining_match") == "True",
                "reconciliation_status": rec.get("status", "unknown"),
            }
        )

    consistency = [
        {
            "metric": r["metric"],
            "postgresql": int(r["postgresql"]),
            "blockchain_erc1155": int(r["blockchain_erc1155"]),
            "matches": r["matches"] == "True",
        }
        for r in consistency_rows
    ]

    return {
        "data_origin": "archived_research_evidence",
        "disclaimer": (
            "Archived Week 4/5 Berkeley Voluntary Registry Offsets Database (v2026-08) "
            "100-project aggregate reconstruction. These are read-only research measurements, "
            "not live local Anvil blockchain totals."
        ),
        "summary": summary,
        "eligibility": eligibility,
        "consistency_checks": consistency,
        "records": records,
    }


def get_benchmark_data() -> dict[str, Any]:
    """Return archived cross-design gas benchmarks, projections, traceability, and findings."""
    week5_totals_raw = _read_csv(RESULTS_DIR / "completion/analysis-002/T5_lifecycle_totals.csv")
    t4_lifecycle_raw = _read_csv(RESULTS_DIR / "tables/T4_lifecycle_gas.csv")
    t4_ops_raw = _read_csv(RESULTS_DIR / "tables/T4_operation_statistics.csv")
    t4_trace_raw = _read_csv(RESULTS_DIR / "tables/T4_traceability_capabilities.csv")
    t5_feasibility_raw = _read_csv(RESULTS_DIR / "tables/T5_block_gas_feasibility.csv")
    t7_ablation_raw = _read_csv(RESULTS_DIR / "tables/T7_ablation_results.csv")
    t7_findings_raw = _read_csv(RESULTS_DIR / "tables/T7_research_findings.csv")
    verdicts = _read_json(RESULTS_DIR / "completion/analysis-002/verdicts.json")

    week5_lifecycle = [
        {
            "design": r["design"],
            "credits": int(r["credits"]),
            "n_lifecycles": int(r["n_lifecycles"]),
            "issue_gas": int(r["issue_gas"]),
            "transfer_gas": int(r["transfer_gas"]),
            "retire_gas": int(r["retire_gas"]),
            "lifecycle_gas": int(r["lifecycle_gas"]),
            "gas_per_credit": float(r["gas_per_credit"]),
            "transactions": int(r["transactions"]),
            "evidence_type": (
                "measured_300_blocks"
                if r["design"] == "ERC721" and int(r["credits"]) == 10000
                else "measured"
            ),
        }
        for r in week5_totals_raw
    ]

    t4_lifecycle = [
        {
            "design": r["design"],
            "credits": int(r["credits"]),
            "n_runs": int(r["n_runs"]),
            "mean_issue_gas": float(r["mean_issue_gas"]),
            "mean_transfer_gas": float(r["mean_transfer_gas"]),
            "mean_retire_gas": float(r["mean_retire_gas"]),
            "mean_lifecycle_gas": float(r["mean_lifecycle_gas"]),
            "mean_lifecycle_gas_per_credit": float(r["mean_lifecycle_gas_per_credit"]),
        }
        for r in t4_lifecycle_raw
    ]

    feasibility = [
        {
            "design": r["design"],
            "credits": int(r["credits"]),
            "operation": r["operation"],
            "evidence_status": r["evidence_status"],
            "transaction_count": int(r["transaction_count"]),
            "total_gas": int(r["total_gas"]),
            "gas_per_transaction": float(r["gas_per_transaction"]),
            "local_block_gas_limit": int(r["local_block_gas_limit"]),
            "total_gas_over_block_limit_ratio": float(r["total_gas_over_block_limit_ratio"]),
            "single_tx_assessment": r["single_tx_assessment"],
        }
        for r in t5_feasibility_raw
    ]

    return {
        "data_origin": "archived_research_evidence",
        "disclaimer": (
            "Archived local EVM benchmark measurements from v1.0-report & Week 5 completion archive. "
            "Distinguishes measured values (including Week 5 300-block N=10,000 ERC-721 run) from "
            "T5 N=100 linear projections."
        ),
        "week5_lifecycle_totals": week5_lifecycle,
        "t4_repeated_lifecycle": t4_lifecycle,
        "t4_operation_statistics": t4_ops_raw,
        "traceability_capabilities": t4_trace_raw,
        "block_gas_feasibility": feasibility,
        "ablation_results": t7_ablation_raw,
        "research_findings": t7_findings_raw,
        "large_workload_verdict": verdicts.get("large_workload", {}),
    }
