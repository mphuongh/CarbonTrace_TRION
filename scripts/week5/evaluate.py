"""Validate archived Week 5 experiments and regenerate analysis without transactions."""

import argparse
import csv
import gzip
import hashlib
import json
import math
import re
import statistics as stats
from tempfile import TemporaryDirectory
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "results/completion"
DEFAULTS = {
    "h3": "h3-004", "h4": "h4-001", "h1": "h1-001", "paired": "paired-001",
    "h2": "h2-001", "ui": "ui-002", "extra": "extra-001", "lifecycle": "lifecycle-001",
    "boundaries": "boundaries-001",
}
CRITICAL_T = {3: 4.3026527297, 10: 2.2621571628}
LABELS = {"ERC1155": "ERC-1155-style", "ERC721": "ERC-721-style", "ERC20_RANGE": "ERC-20 serial-range"}


def read_rows(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def write_rows(path, rows):
    names = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, names)
        writer.writeheader()
        writer.writerows(rows)


def check_unit(run):
    manifest = read_json(run / "manifest.json")
    indexed = manifest["files"]
    current = {p.relative_to(run).as_posix() for p in run.rglob("*")
               if p.is_file() and p != run / "manifest.json"}
    assert indexed.keys() == current, f"Missing or unindexed evidence in {run.name}"
    for name, proof in indexed.items():
        path = run / name
        assert path.stat().st_size == proof["bytes"] and sha(path) == proof["sha256"], f"Hash mismatch for {path}"
    if (run / "cases.csv").is_file():
        rows = read_rows(run / "cases.csv")
        actual = Counter(r["status"] for r in rows)
        assert actual["passed"] == manifest["passed"] and actual["failed"] == manifest["failed"]
        assert len(rows) == actual["passed"] + actual["failed"]
    return manifest


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def summary(samples):
    count = len(samples)
    mean = stats.mean(samples)
    spread = stats.stdev(samples) if count > 1 else None
    width = CRITICAL_T[count] * spread / math.sqrt(count) if count in CRITICAL_T else None
    return {"n": count, "mean": mean, "sample_sd": spread, "median": stats.median(samples),
            "95_ci_low": mean-width if width is not None else None,
            "95_ci_high": mean+width if width is not None else None}


def passed_cases(run, prefix):
    return [r for r in read_rows(run / "cases.csv") if r["case"].startswith(prefix) and r["status"] == "passed"]


def evaluate_h3(run, ui):
    replacements = passed_cases(run, "T2-03-")
    for case in replacements:
        root = run / case["case"]
        old = read_json(root / "original.json")
        new = read_json(root / "recovered.json")
        checks = read_json(root / "checks.json")
        assert old["blocks"][:-2] == new["blocks"][:-2]
        assert len(new["blocks"]) == len(old["blocks"])
        assert all(a["hash"] != b["hash"] for a, b in zip(old["blocks"][-2:], new["blocks"][-2:], strict=True))
        orphan_heights = {b["hash"] for b in old["blocks"][-2:]}
        discarded = [r for r in old["logs"] if r["blockHash"] in orphan_heights]
        assert discarded == checks["orphan_logs"] and len(discarded) == 4
        assert not any(r["blockHash"] in orphan_heights for r in new["logs"])
        assert checks["orphan_receipt_absent"] and checks["canonical_checks"]["exact_event_match"]
        assert all(check["matches"] for check in checks["canonical_checks"]["supply_checks"])
    restart = passed_cases(run, "T2-01-")
    assert Counter(r["condition"] for r in restart) == {"original": 3, "shuffled": 3, "duplicated": 3}
    assert all(r["canonical_logs"] == r["indexed_logs"] and r["supply_mismatches"] == "0" for r in restart)
    denial = passed_cases(ui, "T6-02-")
    for r in denial:
        phase = read_json(ui / r["case"] / "after.json")
        assert phase["receipt"]["status"] == 0 and not phase["receipt"]["logs"]
        assert phase["verification"]["canonical"]["exact_event_match"]
        assert phase["verification"]["canonical"]["supply_mismatches"] == 0
    return {"replacements": len(replacements), "restart": len(restart), "dashboard_denials": len(denial),
            "canonical_log_count": summary([int(r["canonical_logs"]) for r in replacements]),
            "orphans_removed": summary([int(r["removed_orphan_logs"]) for r in replacements]),
            "retained_orphans": sum(int(r["retained_orphan_logs"]) for r in replacements),
            "supply_mismatches": sum(int(r["supply_mismatches"]) for r in replacements),
            "supported": len(replacements) == len(denial) == 3 and len(restart) == 9}


def evaluate_h4(run):
    gas = defaultdict(list)
    raw = read_rows(run / "T5-01_calls.csv")
    for row in raw:
        assert row["verified"] == "True" and row["receipt_status"] == "1" and int(row["credits"]) == 3
        gas[row["context"], int(row["prepared_ids"]), row["operation"]].append(int(row["gas_per_call"]))
    assert len(gas) == 27 and all(len(v) == 10 for v in gas.values())
    summaries = []
    for (context, load, operation), values in gas.items():
        shape = summary(values)
        baseline = stats.median(gas[context, 1, operation])
        relative = 100 * (shape["median"] - baseline) / baseline
        summaries.append({"context": context, "prepared_ids": load, "operation": operation, **shape,
                          "median_per_credit": shape["median"]/3, "relative_change_pct": relative})
    largest = max(abs(x["relative_change_pct"]) for x in summaries if x["operation"] != "transfer")
    return {"calls": len(raw), "max_mint_retire_change_pct": largest, "supported": largest <= 25}, summaries


def evaluate_h1(run, paired):
    all_rows = read_rows(run / "cases.csv")
    t3 = [r for r in all_rows if r["case"].startswith("T3-")]
    t4 = [r for r in all_rows if r["case"].startswith("T4-") and "-generated-" not in r["case"]]
    duplicate = [r for r in all_rows if r["case"].startswith("T4-02-generated-")]
    generated = [r for r in all_rows if r["rule"]]
    counts = Counter(r["rule"] for r in generated)
    assert counts == {"authorization": 200, "quota": 200, "retirement": 200}
    assert all(r["receipt_status"] == str(int(r["expected_accept"] == "True")) for r in generated)
    assert all(r["unchanged"] == "True" and r["event_count"] == "0"
               for r in generated if r["expected_accept"] == "False")
    pairs = read_rows(paired / "T1-01_pairs.csv")
    paired_counts = Counter(r["sql_accepted"] for r in pairs)
    assert paired_counts == {"True": 9, "False": 27}
    assert all(r["sql_accepted"] == r["evm_accepted"] and r["sql_state"] == r["evm_state"] for r in pairs)
    return {
        "t3_cases": len(t3), "t4_deterministic_without_gap": len(t4), "generated_cases": len(generated),
        "generated_expected_accept": sum(r["expected_accept"] == "True" for r in generated),
        "generated_expected_reject": sum(r["expected_accept"] == "False" for r in generated),
        "duplicate_key_cases": len(duplicate), "paired_cases": len(pairs), "paired_reject": paired_counts["False"],
        "paired_accept": paired_counts["True"],
        "supported": len(t3) >= 14 and len(t4) == 5 and len(duplicate) == 20
        and all(r["status"] == "passed" for r in t3 + t4 + duplicate + generated)
        and all(r["correct"] == "True" for r in pairs),
    }


def evaluate_h2(run, ui, extra):
    replays = passed_cases(run, "T1-02-")
    for case in replays:
        rows = read_rows(run / case["case"] / "projects.csv")
        assert len(rows) == 100 and all(r["exact"] == "True" for r in rows)
        for row in rows:
            assert row["source_issued"] == row["event_issued"] == row["chain_issued"]
            assert row["source_retired"] == row["event_retired"] == row["chain_retired"]
            assert row["source_remaining"] == row["event_remaining"] == row["chain_supply"] == row["chain_holder_sum"]
    seeds = {read_json(run / r["case"] / "canonical_index.json")["chain"]["genesis"] for r in replays}
    assert len(seeds) == len(replays)
    ui_cases = passed_cases(ui, "T6-01-")
    mixed = read_rows(extra / "mixed-berkeley-sensitivity/projects.csv")
    assert Counter(r["registry"] for r in mixed) == {"ACR": 50, "CAR": 50}
    assert all(r["exact"] == "True" for r in mixed)
    schema_count = len([r for r in passed_cases(extra, "T7-01-") if r["source_type"] == "synthetic"])
    return {
        "independent_replays": len(replays), "project_observations": sum(int(r["projects"]) for r in replays),
        "exact_project_observations": sum(int(r["exact_rows"]) for r in replays),
        "exact_rows_per_run": summary([int(r["exact_rows"]) for r in replays]),
        "issued": summary([int(r["issued"]) for r in replays]), "retired": summary([int(r["retired"]) for r in replays]),
        "remaining": summary([int(r["remaining"]) for r in replays]), "dashboard_replays": len(ui_cases),
        "mixed_exact": len(mixed), "synthetic_schema_conditions": schema_count,
        "supported": len(replays) == len(ui_cases) == 3 and all(r["exact_rows"] == "100" for r in replays),
    }


def evaluate_lifecycle(run):
    measured = defaultdict(list)
    receipt_gas = {}
    with gzip.open(run / "receipts.jsonl.gz", "rt", encoding="utf-8") as stream:
        for record in map(json.loads, stream):
            if record["operation"] in {"issue", "transfer", "retire"}:
                receipt = record["receipt"]
                receipt_gas[receipt["transactionHash"]] = int(receipt["gasUsed"], 16)
    block_totals = Counter()
    for row in read_rows(run / "transactions.csv"):
        used = int(row["gas_used"])
        assert used == receipt_gas[row["transaction_hash"]] and row["receipt_status"] == "1"
        measured[row["design"], row["credits"], row["operation"]].append(used)
        block_totals[row["block_hash"]] += used
    for block in read_rows(run / "blocks.csv"):
        assert block_totals[block["hash"]] == int(block["gas_used"]) <= int(block["gas_limit"])
    outcomes = defaultdict(dict)
    for row in read_rows(run / "lifecycle_operations.csv"):
        gas = measured[row["design"], row["credits"], row["operation"]]
        assert sum(gas) == int(row["total_gas"]) and len(gas) == int(row["transactions"])
        outcomes[row["design"], int(row["credits"])][row["operation"]] = row
    rows = []
    for (design, size), operations in outcomes.items():
        assert sorted(operations) == ["issue", "retire", "transfer"]
        total = sum(int(row["total_gas"]) for row in operations.values())
        rows.append({
            "design": design, "credits": size, "n_lifecycles": 1,
            **{f"{op}_gas": int(row["total_gas"]) for op, row in operations.items()},
            "lifecycle_gas": total, "gas_per_credit": total/size,
            "transactions": sum(int(row["transactions"]) for row in operations.values()),
        })
    nft = next(r for r in rows if r["design"] == "ERC721" and r["credits"] == 10000)
    blocks = [b for b in read_rows(run / "blocks.csv") if b["design"] == "ERC721" and b["credits"] == "10000"]
    projected = sum(int(r["total_gas"]) for r in read_rows(ROOT / "results/tables/T5_block_gas_feasibility.csv")
                    if r["evidence_status"] == "projected_from_N100")
    return {
        "measured_erc721_10000": nft, "block_count": len(blocks),
        "max_block_gas": max(int(b["gas_used"]) for b in blocks), "block_gas_limit": int(blocks[0]["gas_limit"]),
        "historical_projection": projected, "difference_pct": 100 * (nft["lifecycle_gas"] - projected) / projected,
    }, rows


def plot_lifecycle(rows, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figure, axis = plt.subplots(figsize=(7.0, 3.45), layout="constrained")
    for (design, label), (style, color) in zip(LABELS.items(),
                                              [("s-", "#0067a2"), ("o--", "#9a4511"), ("^:", "#087f60")], strict=True):
        subset = sorted((r for r in rows if r["design"] == design), key=lambda r: r["credits"])
        axis.plot([r["credits"] for r in subset], [r["gas_per_credit"] for r in subset], style,
                  color=color, label=label, linewidth=1.6, markersize=5)
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.set_xticks([1, 100, 10000], ["1", "100", "10,000"])
    axis.set_xlabel("Credits issued, transferred and retired")
    axis.set_ylabel("Lifecycle gas per credit")
    axis.grid(True, axis="y", which="major", alpha=.23)
    axis.legend(frameon=False)
    figure.savefig(output / "Fig_T5-01_lifecycle_gas.pdf", metadata={"CreationDate": None, "ModDate": None})
    figure.savefig(output / "Fig_T5-01_lifecycle_gas.png", dpi=300)
    plt.close(figure)


def timings(runs, output):
    pairs = read_rows(runs["paired"] / "T1-01_pairs.csv")
    write_rows(output / "T1-01_sql_timings.csv", [
        {"operation": operation, "unit": "ms, accepted operation plus transaction",
         **summary([float(r["sql_ms"]) for r in pairs if r["operation"] == operation and r["sql_accepted"] == "True"])}
        for operation in ("issue", "retire", "transfer")
    ])
    groups = {kind: passed_cases(runs["ui"], kind) for kind in ("T6-01-", "T6-02-")}
    fields = ("source_seconds", "evm_seconds", "sql_seconds", "reconcile_seconds", "browser_seconds", "elapsed_seconds")
    if all(group and fields[0] in group[0] for group in groups.values()):
        write_rows(output / "T6_timing_statistics.csv", [
            {"scenario": kind.rstrip("-"), "metric": field, **summary([float(r[field]) for r in group])}
            for kind, group in groups.items() for field in fields
        ])
    reorg = passed_cases(runs["h3"], "T2-03-")
    write_rows(output / "T2-03_fixture_timings.csv", [
        {"metric": "combined local fixture runtime, seconds", **summary([float(r["elapsed_seconds"]) for r in reorg])},
    ])


def manuscript_rows(output, gas, totals):
    def num(value):
        return rf"\num{{{value}}}"

    def table(name, rows):
        path = output / name
        with path.open("x", encoding="ascii") as stream:
            stream.write("% Generated from validated Week 5 completion evidence\n")
            stream.writelines(" & ".join(row) + r" \\" + "\n" for row in rows)
            stream.write("\\bottomrule\n")

    table("Tab_T5-01_lifecycle_rows.tex", [
        [LABELS[r["design"]], num(r["credits"]), num(r["issue_gas"]), num(r["transfer_gas"]),
         num(r["retire_gas"]), num(r["lifecycle_gas"]), num(r["transactions"])]
        for r in totals if r["credits"] == 10000
    ])
    names = {"fresh_target_cold": "First-write / cold",
             "populated_target_cold": "Populated / cold",
             "populated_target_prewarmed": "Populated / prewarmed"}
    table("Tab_T2-02_storage_rows.tex", [
        [label, *(num(int(next(r["median"] for r in gas if r["context"] == context
                             and r["prepared_ids"] == 1 and r["operation"] == op)))
                  for op in ("issue", "retire", "transfer"))]
        for context, label in names.items()
    ])


def results_manifest(path, verify=False):
    existing = read_rows(path) if verify else []
    names = {r["run"] for r in existing} if verify else {p.name for p in EVIDENCE.iterdir() if p.is_dir()}
    rows = []
    for name in sorted(names):
        unit = EVIDENCE / safe_name(name)
        manifest = check_unit(unit)
        rows.extend({"run": unit.name, "path": (unit / name).relative_to(ROOT).as_posix(),
                     "sha256": proof["sha256"], "bytes": proof["bytes"]}
                    for name, proof in manifest["files"].items())
        unit_manifest = unit / "manifest.json"
        rows.append({"run": unit.name, "path": unit_manifest.relative_to(ROOT).as_posix(),
                     "sha256": sha(unit_manifest), "bytes": unit_manifest.stat().st_size})
    if verify:
        assert all({k: str(v) for k, v in a.items()} == b for a, b in zip(rows, existing, strict=True))
    else:
        write_rows(path, rows)
    return len(rows)


def evaluate(runs, output):
    for run in runs.values():
        manifest = check_unit(run)
        assert manifest["failed"] == 0, f"Selected run {run.name} contains failures"
    h1 = evaluate_h1(runs["h1"], runs["paired"])
    boundaries = passed_cases(runs["boundaries"], "T3-")
    h1["additional_boundary_cases"] = len(boundaries)
    assert len(boundaries) == 6
    h2 = evaluate_h2(runs["h2"], runs["ui"], runs["extra"])
    h3 = evaluate_h3(runs["h3"], runs["ui"])
    h4, gas = evaluate_h4(runs["h4"])
    lifecycle, totals = evaluate_lifecycle(runs["lifecycle"])
    output.mkdir(exist_ok=False)
    write_rows(output / "H4_gas_statistics.csv", gas)
    write_rows(output / "T5_lifecycle_totals.csv", totals)
    plot_lifecycle(totals, output)
    timings(runs, output)
    manuscript_rows(output, gas, totals)
    verdicts = {"H1": h1, "H2": h2, "H3": h3, "H4": h4}
    write_json(output / "verdicts.json", {
        "runs": {k: v.name for k, v in runs.items()},
        "hypotheses": {k: {**v, "verdict": "Supported" if v["supported"] else
                            ("Not Supported" if k == "H4" else "Inconclusive")} for k, v in verdicts.items()},
        "large_workload": lifecycle,
        "T5-02_Sepolia": {"executed": 0, "planned": 60, "status": "blocked by local-only scope"},
    })
    write_json(output / "manifest.json", {"files": {p.name: {"sha256": sha(p), "bytes": p.stat().st_size}
                                                   for p in sorted(output.iterdir())}})
    return verdicts


def safe_name(value):
    if re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", value) is None:
        raise argparse.ArgumentTypeError("Expected a simple run directory name")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis_id", nargs="?", type=safe_name)
    parser.add_argument("--verify", action="store_true", help="Verify the frozen completion catalog and exit")
    for name, default in DEFAULTS.items():
        parser.add_argument(f"--{name}", type=safe_name, default=default)
    args = parser.parse_args()
    if args.verify:
        archive = args.analysis_id or "analysis-002"
        print(f"Verified {results_manifest(EVIDENCE / f'RESULTS_MANIFEST_{archive}.csv', verify=True)} completion artifacts")
        return
    if not args.analysis_id:
        parser.error("Provide a new analysis_id")
    runs = {key: EVIDENCE / getattr(args, key) for key in DEFAULTS}
    output = EVIDENCE / args.analysis_id
    if output.exists():
        parser.error(f"Analysis {args.analysis_id} already exists")
    # Publish the analysis only after all exhibits and their manifest exist.
    with TemporaryDirectory(prefix=".week5-analysis-", dir=EVIDENCE.parent) as scratch:
        staged_output = Path(scratch) / args.analysis_id
        verdicts = evaluate(runs, staged_output)
        staged_output.rename(output)
    catalog = EVIDENCE / f"RESULTS_MANIFEST_{args.analysis_id}.csv"
    print(f"Verified and indexed {results_manifest(catalog)} artifacts")
    print({name: v["supported"] for name, v in verdicts.items()})


if __name__ == "__main__":
    main()
