"""Regenerate the manuscript exhibits from existing evidence, without replaying it."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import statistics
import tempfile
from collections import defaultdict
from pathlib import Path
from runpy import run_path
from unittest.mock import patch
from xml.etree import ElementTree

PAPER = Path(__file__).resolve().parent
ROOT = PAPER.parents[1]
RESULTS = ROOT / "results"
TABLES = PAPER / "tables"
FIGURES = PAPER / "figures"
DESIGNS = {
    "ERC1155": "ERC-1155-style",
    "ERC721": "ERC-721-style",
    "ERC20_RANGE": "ERC-20 serial-range",
}
OPERATIONS = ("issue", "transfer", "retire")


def read_csv(path):
    with (RESULTS / path).open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def write_rows(filename, source, rows):
    contents = [f"% Generated from {source} by build_assets.py."]
    contents.extend(" & ".join(cells) + r" \\" for cells in rows)
    contents.append(r"\bottomrule")
    (TABLES / filename).write_text("\n".join(contents) + "\n", encoding="ascii")


def number(value):
    return rf"\num{{{int(float(value))}}}"


def build_gas_rows():
    lifecycle = read_csv("tables/T4_lifecycle_gas.csv")
    runs = read_csv("evaluation/cross_design/repeated/run_totals.csv")
    single = read_csv("evaluation/cross_design/gas_summary.csv")
    counts = {}
    run_gas = defaultdict(int)
    for run in runs:
        key = (run["design"], run["credits"], run["repetition"])
        run_gas[key] += int(run["total_gas"])
        counts[key] = counts.get(key, 0) + int(run["tx_count"])

    gas_table = []
    for row in lifecycle:
        design, size = row["design"], row["credits"]
        group = [key for key in run_gas if key[:2] == (design, size)]
        gas_values = [run_gas[key] for key in group]
        assert len(group) == int(row["n_runs"])
        assert len({counts[key] for key in group}) == 1
        assert statistics.mean(gas_values) == float(row["mean_lifecycle_gas"])
        assert statistics.stdev(gas_values) == 0
        gas = [row[f"mean_{operation}_gas"] for operation in OPERATIONS]
        gas_table.append([DESIGNS[design], size, row["n_runs"],
                          *map(number, gas), number(gas_values[0]), number(counts[group[0]])])

    for design in DESIGNS:
        group = {row["operation"]: row for row in single
                 if row["design"] == design and row["credits"] == "10000"}
        assert set(group) == set(OPERATIONS)
        if all(row["status"] == "not_measured" for row in group.values()):
            gas_table.append([DESIGNS[design], number(10000), "0", "--", "--", "--", "--", "--"])
            continue
        assert all(group[operation]["status"] == "measured" for operation in OPERATIONS)
        gas = [int(group[operation]["total_gas"]) for operation in OPERATIONS]
        tx_count = sum(int(group[operation]["tx_count"]) for operation in OPERATIONS)
        gas_table.append([DESIGNS[design], number(10000), "1", *map(number, gas),
                          number(sum(gas)), number(tx_count)])
    write_rows("gas_rows.tex", "T4_lifecycle_gas.csv, repeated/run_totals.csv and gas_summary.csv",
               gas_table)


def build_consistency_rows():
    operations = read_csv("baseline/berkeley_operations.csv")
    states = read_csv("onchain_berkeley/contract_state_verification.csv")
    events = read_csv("onchain_berkeley/reconciliation.csv")
    summary = json.loads((RESULTS / "baseline/berkeley_summary.json").read_text(encoding="utf-8"))
    metrics = read_csv("tables/T6_postgres_blockchain_consistency.csv")
    names = {"projects": "Projects reconciled", "total_issued": "Issued",
             "total_retired": "Retired", "total_remaining": "Remaining"}
    chain_totals = {
        "projects": len(states),
        "total_issued": sum(int(row["event_issued"]) for row in events),
        "total_retired": sum(int(row["event_retired"]) for row in events),
        "total_remaining": sum(int(row["actual_balance"]) for row in states),
    }
    assert all(row["passed"] == "1" for row in states + events)
    assert len(operations) == len(states) == len(events) == summary["projects_verified"]
    for row in metrics:
        key = row["metric"]
        assert chain_totals[key] == int(row["blockchain_erc1155"]) == int(row["postgresql"]) == summary[key]
    write_rows("consistency_rows.tex", "T6_postgres_blockchain_consistency.csv",
               ([names[row["metric"]], number(row["postgresql"]), number(row["blockchain_erc1155"])]
                for row in metrics))


def build_other_tables():
    build_consistency_rows()
    scopes = {"issue_sql": "Issue step", "retire_sql": "Retirement step",
              "project_transaction": "Project transaction"}
    write_rows("sql_rows.tex", "T6_postgres_latency_statistics.csv",
               ([scopes[row["metric"]], row["count"],
                 *(rf"\num{{{float(row[field]):.3f}}}" for field in
                   ("mean_ms", "sd_ms", "median_ms", "p95_ms"))]
                for row in read_csv("tables/T6_postgres_latency_statistics.csv")))

    ablations = read_csv("tables/T7_ablation_results.csv")
    cases = list(ElementTree.parse(RESULTS / "raw/T7_ablation_tests.xml").iter("testcase"))
    assert len(ablations) == len(cases) and all(len(case) == 0 for case in cases)
    controls = {"replay_protection": "Replay-key uniqueness",
                "quota_validation": "Issuance quota",
                "project_batch_binding": "Project--batch binding"}
    write_rows("ablation_rows.tex", "T7_ablation_results.csv and T7_ablation_tests.xml",
               ([controls[row["removed_control"]], row["baseline_behavior"].replace("_", " ").capitalize(),
                 row["ablation_behavior"].replace("_", " ").capitalize()]
                for row in ablations))


def build_workflow():
    from reportlab.lib import colors
    from reportlab.pdfgen import canvas

    width, height = 490, 182
    figure = canvas.Canvas(str(FIGURES / "Fig_method_workflow.pdf"),
                           pagesize=(width, height), invariant=1)
    ink = colors.HexColor("#20364D")
    figure.setStrokeColor(ink)
    figure.setFillColor(ink)
    figure.setFont("Helvetica-Bold", 10)
    figure.drawCentredString(117, 167, "OFF-CHAIN PIPELINE")
    figure.drawCentredString(372, 167, "LOCAL EVM")
    figure.setDash(3, 3)
    figure.line(245, 11, 245, 174)
    figure.setDash()

    def arrow(x1, y1, x2, y2):
        figure.setStrokeColor(ink)
        figure.line(x1, y1, x2, y2)
        if x1 == x2:
            figure.line(x2, y2, x2 - 3, y2 + 4)
            figure.line(x2, y2, x2 + 3, y2 + 4)
        else:
            direction = 1 if x2 > x1 else -1
            figure.line(x2, y2, x2 - 4 * direction, y2 - 3)
            figure.line(x2, y2, x2 - 4 * direction, y2 + 3)

    def box(x, y, title, detail, onchain=False):
        fill = "#EEEAF8" if onchain else "#E7EFF6"
        figure.setFillColor(colors.HexColor(fill))
        figure.roundRect(x, y, 218, 40, 4, stroke=1, fill=1)
        figure.setFillColor(ink)
        figure.setFont("Helvetica-Bold", 10)
        figure.drawCentredString(x + 109, y + 24, title)
        figure.setFont("Helvetica", 9.25)
        figure.drawCentredString(x + 109, y + 11, detail)

    box(8, 113, "1. Acquire source (I2)", "Berkeley v2026-08 and source SHA-256")
    box(8, 61, "2. Prepare replay manifest (I2)", "Map fields, validate, sort and select")
    box(8, 9, "6. Reconcile and compare (I2, I3)", "Match manifest, receipts, state and PostgreSQL")
    box(264, 113, "3. Register and approve (I1)", "Link source digest and set project quota", True)
    box(264, 61, "4. Issue (I1, I2)", "Apply the approved aggregate issuance", True)
    box(264, 9, "5. Retire (I1, I2)", "Apply positive retirement; read holder balance", True)
    arrow(117, 113, 117, 101)
    figure.line(226, 86, 237, 86)
    figure.line(237, 86, 237, 137)
    arrow(237, 137, 264, 137)
    arrow(373, 113, 373, 101)
    arrow(373, 61, 373, 49)
    arrow(264, 29, 226, 29)
    arrow(117, 61, 117, 49)
    figure.showPage()
    figure.save()


def build_gas_figure():
    from matplotlib.figure import Figure

    # Reuse the recorded T4 chart recipe, changing only the output format and destination.
    original_save = Figure.savefig

    def export_pdf(figure, target, *args, **kwargs):
        if Path(target).name == "T4_gas_per_credit.png":
            original_save(figure, FIGURES / "T4_gas_per_credit.pdf",
                          metadata={"CreationDate": None, "ModDate": None})

    build_t4 = run_path(str(ROOT / "scripts" / "build_t4_results.py"))["main"]
    with tempfile.TemporaryDirectory() as scratch, patch.object(Figure, "savefig", export_pdf):
        scratch_root = Path(scratch)
        build_t4.__globals__.update(ROOT=scratch_root, OUT_TABLES=scratch_root, OUT_FIGURES=scratch_root)
        build_t4()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report-only", metavar="ANALYSIS_ID",
                        help="build only the active paper exhibits from this analysis")
    args = parser.parse_args()
    if args.report_only:
        if Path(args.report_only).name != args.report_only or args.report_only in {".", ".."}:
            parser.error("ANALYSIS_ID must be a completion run directory name")
        analysis = RESULTS / "completion" / args.report_only
        figure = "Fig_T5-01_lifecycle_gas.pdf"
        build_consistency_rows()
        build_workflow()
        shutil.copyfile(analysis / figure, FIGURES / figure)
        return
    build_gas_rows()
    build_other_tables()
    build_workflow()
    build_gas_figure()


if __name__ == "__main__":
    main()
