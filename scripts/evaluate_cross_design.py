"""CarbonTrace Week 5: prepare cross-design evaluation from existing receipts summary.

Run from project root:
    python scripts/evaluate_cross_design.py

Uses measured gas summary; does not run blockchain or create benchmark observations.
"""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results/evaluation/cross_design/gas_summary.csv"
OUT = ROOT / "results/evaluation/cross_design"
DESIGNS = ("ERC1155", "ERC721", "ERC20_RANGE")
OPS = ("issue", "transfer", "retire")


def load_rows(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def as_int(value, what):
    try:
        return int(value)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"Invalid {what}: {value!r}") from exc


def write_rows(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    if not SOURCE.exists():
        raise SystemExit(f"Missing {SOURCE}. No benchmark will be re-run.")
    raw = load_rows(SOURCE)
    if not raw:
        raise SystemExit("Empty summary")
    seen = set()
    by_key = {}
    sizes = set()
    for r in raw:
        key = (r["design"], as_int(r["credits"], "credits"), r["operation"])
        if key in seen:
            raise ValueError(f"Duplicate summary row: {key}")
        seen.add(key)
        if key[0] not in DESIGNS or key[2] not in OPS:
            raise ValueError(f"Unknown design or operation: {key}")
        sizes.add(key[1])
        if r["status"] == "measured":
            gas = as_int(r["total_gas"], "total_gas")
            tx = as_int(r["tx_count"], "tx_count")
            if gas <= 0 or tx <= 0:
                raise ValueError(f"Nonpositive measured gas or tx count: {key}")
            by_key[key] = {"gas": gas, "tx": tx, "status": "measured"}
        else:
            by_key[key] = {"gas": None, "tx": 0, "status": r["status"]}

    lifecycle = []
    for n in sorted(sizes):
        for design in DESIGNS:
            parts = [by_key.get((design, n, op)) for op in OPS]
            valid = all(p is not None and p["status"] == "measured" for p in parts)
            lifecycle.append({
                "design": design, "credits": n,
                "issue_gas": parts[0]["gas"] if valid else "",
                "transfer_gas": parts[1]["gas"] if valid else "",
                "retire_gas": parts[2]["gas"] if valid else "",
                "lifecycle_total_gas": sum(p["gas"] for p in parts) if valid else "",
                "lifecycle_tx_count": sum(p["tx"] for p in parts) if valid else "",
                "gas_per_credit": round(sum(p["gas"] for p in parts) / n, 4) if valid else "",
                "status": "measured" if valid else "not_measured",
                "independent_runs": "unknown; one recorded configuration",
            })

    comparisons = []
    for n in sorted(sizes):
        values = {r["design"]: r for r in lifecycle if r["credits"] == n}
        base = values["ERC1155"]
        for design in ("ERC721", "ERC20_RANGE"):
            comp = values[design]
            if base["status"] != "measured" or comp["status"] != "measured":
                comparisons.append({"credits": n, "reference": "ERC1155", "comparator": design,
                                    "reference_gas": "", "comparator_gas": "", "gas_difference": "",
                                    "reference_saving_percent": "", "status": "not_measured"})
                continue
            b, c = int(base["lifecycle_total_gas"]), int(comp["lifecycle_total_gas"])
            comparisons.append({
                "credits": n, "reference": "ERC1155", "comparator": design,
                "reference_gas": b, "comparator_gas": c, "gas_difference": c - b,
                "reference_saving_percent": round(100 * (c - b) / c, 2),
                "status": "observed_single_configuration",
            })

    traceability = [
        {
            "design": "ERC721", "tracking_granularity": "individual token ID (one credit/NFT)",
            "observed_capability": "projectOf(tokenId), ownerOf(tokenId), CreditIssued/CreditRetired events",
            "limitation": "educational ERC-721-style contract; full token-level history requires complete event indexing; no full ERC-721 conformance",
            "evaluation_status": "design inspection; no independent per-tonne traceability benchmark",
        },
        {
            "design": "ERC1155", "tracking_granularity": "token ID + aggregate credit amount",
            "observed_capability": "batch_project, balanceOf, TransferSingle/TransferBatch, CreditsIssued/CreditsRetired",
            "limitation": "units inside one token ID are fungible; cannot identify unique individual tonne serials",
            "evaluation_status": "design inspection; no independent per-tonne traceability benchmark",
        },
        {
            "design": "ERC20_RANGE", "tracking_granularity": "issuance range + quantity per holder",
            "observed_capability": "range_start, range_length, range_balance, RangeTransfer, CreditsRetired",
            "limitation": "partial transfers preserve source range attribution, but not exact sub-serial allocation; not fully ERC-20 compliant",
            "evaluation_status": "design inspection; no independent per-tonne traceability benchmark",
        },
    ]

    OUT.mkdir(parents=True, exist_ok=True)
    write_rows(OUT / "lifecycle_comparison.csv", lifecycle, list(lifecycle[0]))
    write_rows(OUT / "gas_savings_vs_erc1155.csv", comparisons, list(comparisons[0]))
    write_rows(OUT / "traceability_assessment.csv", traceability, list(traceability[0]))

    lines = [
        "# CarbonTrace Cross-Design Evaluation — Preliminary", "",
        "Source: `results/evaluation/cross_design/gas_summary.csv` (existing measurements).", "",
        "## Lifecycle gas by workload", "",
        "| Credits | Design | Issue | Transfer | Retire | Total gas | Transactions | Status |",
        "|---:|---|---:|---:|---:|---:|---:|---|",
    ]
    for r in lifecycle:
        lines.append("| {credits} | {design} | {issue_gas} | {transfer_gas} | {retire_gas} | {lifecycle_total_gas} | {lifecycle_tx_count} | {status} |".format(**r))
    lines.extend(["", "## Gas savings for ERC-1155 relative to comparator", "",
                  "| Credits | Comparator | Saving (%) | Status |", "|---:|---|---:|---|"])
    for r in comparisons:
        lines.append(f"| {r['credits']} | {r['comparator']} | {r['reference_saving_percent']} | {r['status']} |")
    lines.extend([
        "", "## Interpretation / limitations", "",
        "- These are gas measurements on the educational implementations, not standard-compliant implementation benchmarks.",
        "- The same total quantity of credits is processed, but transaction granularity and traceability differ substantially.",
        "- A row of 100 ERC-721 credits requires 100 NFTs for each operation; ERC-1155 and ERC-20 range use one aggregate transaction per operation.",
        "- ERC-721 at 10,000 is `not_measured`, NOT a measured out-of-gas or block-gas-limit result. Do not extrapolate without labeling projection.",
        "- The source summary does not establish independent repeats or gas variance; n=1 configuration per size/design unless separate run logs prove otherwise. No CI or statistical significance is claimed.",
        "- Setup/deploy/register/approve gas is excluded from operation totals; compare this separately if relevant.",
        "- Traceability notes are architectural inspection, not an executed per-tonne tracing accuracy test.",
        "- Per the Week 4 test plan, PostgreSQL baseline is still a separate comparator and cannot be replaced by cross-token comparisons.",
        "", "## Traceability inspection", "",
    ])
    for r in traceability:
        lines.append(f"- **{r['design']}** — {r['tracking_granularity']}. {r['limitation']}")
    lines.append("")
    (OUT / "evaluation_preliminary.md").write_text("\n".join(lines), encoding="utf-8")
    (OUT / "evaluation_metadata.json").write_text(json.dumps({
        "source": str(SOURCE.relative_to(ROOT)),
        "workloads": sorted(sizes),
        "designs": list(DESIGNS),
        "method": "arithmetic aggregation of existing measured gas; no blockchain executions",
        "statistical_status": "preliminary; independent repetitions not proven",
        "not_measured_is_not_out_of_gas": True,
    }, indent=2), encoding="utf-8")
    print("Evaluation completed from existing CSV. No benchmark rerun.")
    print("Lifecycle summary:")
    for r in lifecycle:
        print(f"  N={r['credits']:5} {r['design']:11} total={str(r['lifecycle_total_gas']):>10} status={r['status']}")
    print("Files:")
    for name in ("lifecycle_comparison.csv", "gas_savings_vs_erc1155.csv", "traceability_assessment.csv", "evaluation_preliminary.md", "evaluation_metadata.json"):
        print(" ", OUT / name)


if __name__ == "__main__":
    main()
