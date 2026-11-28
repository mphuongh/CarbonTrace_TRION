"""Repeated CarbonTrace cross-design benchmark for Ape/Vyper.

Place this file in scripts/ alongside benchmark_designs.py.

Example:
    CARBONTRACE_SIZES=1,100 CARBONTRACE_REPEATS=5 \
      ape run benchmark_designs_repeated

Every repetition deploys a fresh contract and sets up a fresh project.
Deployment/project setup gas is excluded from operation measurements.
ERC-721 workloads >100 credits are marked not_measured, not out_of_gas.
"""

import csv
import math
import os
import platform
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


# Ensure Ape can import the neighbouring benchmark module.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from benchmark_designs import (
    DESIGNS,
    OPERATIONS,
    benchmark_erc1155,
    benchmark_erc721,
    benchmark_erc20,
)


ROOT = Path("results/evaluation/cross_design/repeated")
DETAIL_FILE = ROOT / "transaction_gas.csv"
RUN_FILE = ROOT / "run_totals.csv"
SUMMARY_FILE = ROOT / "summary_statistics.csv"
CONFIG_FILE = ROOT / "run_config.csv"

# Student t critical value, two-sided 95% interval for 1-30 degrees of freedom.
# For df >30, use normal approximation; adequate for a descriptive initial analysis.
T95 = (
    None, 12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306,
    2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110,
    2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056,
    2.052, 2.048, 2.045, 2.042,
)


def t95(n):
    df = n - 1
    return T95[df] if 1 <= df <= 30 else 1.96


def parse_positive_int(name, default):
    raw = os.getenv(name, str(default)).strip()
    value = int(raw)
    if value < 1:
        raise ValueError(f"{name} must be >= 1")
    return value


def parse_sizes():
    sizes = sorted({int(x.strip()) for x in os.getenv(
        "CARBONTRACE_SIZES", "1,100"
    ).split(",") if x.strip()})
    if not sizes or any(size < 1 for size in sizes):
        raise ValueError("CARBONTRACE_SIZES must contain positive integers")
    return sizes


def write_csv(path, rows, columns):
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def run():
    sizes = parse_sizes()
    repeats = parse_positive_int("CARBONTRACE_REPEATS", 5)
    if repeats < 2:
        print("WARNING: repeats < 2; SD and confidence intervals unavailable.")
    if any(x > 100 for x in sizes):
        print("NOTE: ERC-721 >100 credits will be skipped (not_measured).")
    ROOT.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).isoformat()

    config = [
        {"key": "timestamp_utc", "value": timestamp},
        {"key": "sizes", "value": ",".join(map(str, sizes))},
        {"key": "repeats", "value": repeats},
        {"key": "python_version", "value": platform.python_version()},
        {"key": "platform", "value": sys.platform},
        {"key": "erc721_max_workload", "value": 100},
        {"key": "operation_definition", "value": "issue+transfer+retire all credits"},
        {"key": "deployment_included", "value": "false"},
        {"key": "setup_included", "value": "false"},
        {"key": "confidence_interval", "value": "two-sided 95% t interval across independent fresh-contract runs"},
        {"key": "experimental_note", "value": "local EVM; new deployment per repetition; same code/workload"},
    ]

    runners = {
        "ERC1155": benchmark_erc1155,
        "ERC721": benchmark_erc721,
        "ERC20_RANGE": benchmark_erc20,
    }
    details = []
    run_totals = []

    print("=" * 72)
    print("CARBONTRACE REPEATED CROSS-DESIGN BENCHMARK")
    print(f"Workload sizes: {sizes}; independent repetitions: {repeats}")
    print("=" * 72, flush=True)

    # Each function performs a NEW deployment and lifecycle.
    for size in sizes:
        for design in DESIGNS:
            if design == "ERC721" and size > 100:
                print(f"[SKIP] {design} N={size}: not_measured (configured cap)", flush=True)
                continue
            for repetition in range(1, repeats + 1):
                print(
                    f"[RUN] {design:<11} N={size:<6} repeat={repetition}/{repeats}",
                    flush=True,
                )
                rows = runners[design](size)
                for row in rows:
                    details.append({
                        "design": design,
                        "credits": size,
                        "repetition": repetition,
                        "operation": row["operation"],
                        "gas_used": row["gas_used"],
                        "tx_hash": row["tx_hash"],
                        "status": row["status"],
                    })
                for operation in OPERATIONS:
                    txs = [r for r in rows if r["operation"] == operation]
                    if not txs:
                        raise AssertionError(f"Missing operation {operation}")
                    expected_tx_count = size if design == "ERC721" else 1
                    if len(txs) != expected_tx_count:
                        raise AssertionError(
                            f"Unexpected tx count for {design}/{operation}: "
                            f"{len(txs)} != {expected_tx_count}"
                        )
                    total_gas = sum(int(r["gas_used"]) for r in txs)
                    run_totals.append({
                        "design": design,
                        "credits": size,
                        "repetition": repetition,
                        "operation": operation,
                        "status": "measured",
                        "tx_count": len(txs),
                        "total_gas": total_gas,
                        "gas_per_credit": round(total_gas / size, 6),
                    })
                print("       PASS: issued, transferred and retired; state checked", flush=True)

    # Aggregate the total gas of each repeated workload; DO NOT treat
    # individual ERC-721 transactions as independent experiment repeats.
    lookup = defaultdict(list)
    for row in run_totals:
        lookup[(row["design"], row["credits"], row["operation"])].append(
            int(row["total_gas"])
        )

    summary = []
    for size in sizes:
        for design in DESIGNS:
            for operation in OPERATIONS:
                values = lookup.get((design, size, operation), [])
                if not values:
                    summary.append({
                        "design": design, "credits": size, "operation": operation,
                        "status": "not_measured", "n_runs": 0,
                        "mean_total_gas": "", "sd_total_gas": "",
                        "ci95_low": "", "ci95_high": "", "min_total_gas": "",
                        "max_total_gas": "", "mean_gas_per_credit": "",
                        "tx_per_run": "",
                    })
                    continue
                n = len(values)
                mean = statistics.mean(values)
                sd = statistics.stdev(values) if n > 1 else None
                half_width = t95(n) * sd / math.sqrt(n) if n > 1 else None
                summary.append({
                    "design": design, "credits": size, "operation": operation,
                    "status": "measured", "n_runs": n,
                    "mean_total_gas": round(mean, 4),
                    "sd_total_gas": round(sd, 4) if sd is not None else "",
                    "ci95_low": round(mean - half_width, 4) if half_width is not None else "",
                    "ci95_high": round(mean + half_width, 4) if half_width is not None else "",
                    "min_total_gas": min(values), "max_total_gas": max(values),
                    "mean_gas_per_credit": round(mean / size, 6),
                    "tx_per_run": size if design == "ERC721" else 1,
                })

    write_csv(CONFIG_FILE, config, ["key", "value"])
    write_csv(DETAIL_FILE, details, [
        "design", "credits", "repetition", "operation", "gas_used",
        "tx_hash", "status",
    ])
    write_csv(RUN_FILE, run_totals, [
        "design", "credits", "repetition", "operation", "status",
        "tx_count", "total_gas", "gas_per_credit",
    ])
    write_csv(SUMMARY_FILE, summary, [
        "design", "credits", "operation", "status", "n_runs",
        "mean_total_gas", "sd_total_gas", "ci95_low", "ci95_high",
        "min_total_gas", "max_total_gas", "mean_gas_per_credit", "tx_per_run",
    ])

    print("\nRESULTS")
    for row in summary:
        if row["status"] == "measured":
            print(
                f"{row['design']:11s} N={row['credits']:<6} "
                f"{row['operation']:8s} "
                f"mean={row['mean_total_gas']:>13} "
                f"sd={row['sd_total_gas']:>10} "
                f"95%CI=[{row['ci95_low']},{row['ci95_high']}]"
            )
        else:
            print(f"{row['design']:11s} N={row['credits']:<6} "
                  f"{row['operation']:8s} NOT_MEASURED")
    print("\nFILES")
    for item in (CONFIG_FILE, DETAIL_FILE, RUN_FILE, SUMMARY_FILE):
        print(item)
    print(f"\nSUCCESS: {len(run_totals)} operation-level repetitions; "
          f"{len(details)} measured transactions")


def main():
    run()


if __name__ == "__main__":
    main()
