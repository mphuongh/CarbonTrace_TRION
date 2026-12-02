"""
CarbonTrace cross-design gas benchmark.

Compares:
- ERC-1155-style
- ERC-721-style
- ERC-20 serial-range

Operations:
- Issue
- Transfer
- Retire

The benchmark measures transaction receipt gas_used.
Deployment and project setup are excluded from operation totals.

Run:
    CARBONTRACE_SIZES=1 ape run benchmark_designs
    CARBONTRACE_SIZES=1,100 ape run benchmark_designs
    CARBONTRACE_SIZES=1,100,10000 ape run benchmark_designs

ERC-721 at 10,000 credits is intentionally skipped.
"""

import csv
import os
from collections import defaultdict
from pathlib import Path

from ape import accounts, project
from eth_utils import keccak


OUTPUT_DIR = Path("results/evaluation/cross_design")

DETAIL_PATH = OUTPUT_DIR / "gas_details.csv"
SUMMARY_PATH = OUTPUT_DIR / "gas_summary.csv"

DESIGNS = ("ERC1155", "ERC721", "ERC20_RANGE")
OPERATIONS = ("issue", "transfer", "retire")

ERC721_MAX_CREDITS = 100


def replay_key(design, size, operation, index):
    return keccak(text=f"carbontrace-benchmark:{design}:{size}:{operation}:{index}")


def source_digest(design, size):
    return keccak(text=f"benchmark-project:{design}:{size}")


def record_transaction(rows, design, size, operation, receipt):
    gas_used = int(receipt.gas_used)

    assert gas_used > 0, "transaction reported zero gas"

    rows.append(
        {
            "design": design,
            "credits": size,
            "operation": operation,
            "gas_used": gas_used,
            "tx_hash": str(receipt.txn_hash),
            "status": "success",
        }
    )


def setup_contract(design, size):
    admin = accounts.test_accounts[0]
    holder = accounts.test_accounts[1]
    receiver = accounts.test_accounts[2]

    if design == "ERC1155":
        contract = project.CarbonTrace.deploy(sender=admin)
    elif design == "ERC721":
        contract = project.CarbonTrace721.deploy(sender=admin)
    elif design == "ERC20_RANGE":
        contract = project.CarbonTrace20.deploy(sender=admin)
    else:
        raise ValueError(f"Unknown design: {design}")

    project_id = 1

    contract.registerProject(
        project_id,
        source_digest(design, size),
        sender=holder,
    )

    contract.approveProject(
        project_id,
        size,
        sender=admin,
    )

    return contract, admin, holder, receiver


def benchmark_erc1155(size):
    design = "ERC1155"
    rows = []

    c, admin, holder, receiver = setup_contract(design, size)

    token_id = 1001

    # ISSUE
    tx = c.issueCredits(
        1,
        token_id,
        size,
        replay_key(design, size, "issue", 0),
        sender=admin,
    )
    record_transaction(rows, design, size, "issue", tx)

    assert int(c.balanceOf(holder.address, token_id)) == size

    # TRANSFER
    tx = c.safeTransferFrom(
        holder.address,
        receiver.address,
        token_id,
        size,
        b"",
        sender=holder,
    )
    record_transaction(rows, design, size, "transfer", tx)

    assert int(c.balanceOf(holder.address, token_id)) == 0
    assert int(c.balanceOf(receiver.address, token_id)) == size

    # RETIRE
    tx = c.retireCredits(
        token_id,
        size,
        replay_key(design, size, "retire", 0),
        sender=receiver,
    )
    record_transaction(rows, design, size, "retire", tx)

    assert int(c.balanceOf(receiver.address, token_id)) == 0

    state = c.readProject(1)

    assert int(state[4]) == size
    assert int(state[5]) == size

    return rows


def benchmark_erc721(size):
    design = "ERC721"
    rows = []

    c, admin, holder, receiver = setup_contract(design, size)

    token_start = 1001

    # ISSUE: One NFT per credit.
    for i in range(size):
        token_id = token_start + i

        tx = c.issueCredit(
            1,
            token_id,
            replay_key(design, size, "issue", i),
            sender=admin,
        )
        record_transaction(rows, design, size, "issue", tx)

        assert c.ownerOf(token_id) == holder.address

    # TRANSFER
    for i in range(size):
        token_id = token_start + i

        tx = c.transferFrom(
            holder.address,
            receiver.address,
            token_id,
            sender=holder,
        )
        record_transaction(rows, design, size, "transfer", tx)

        assert c.ownerOf(token_id) == receiver.address

    # RETIRE
    for i in range(size):
        token_id = token_start + i

        tx = c.retireCredit(
            token_id,
            replay_key(design, size, "retire", i),
            sender=receiver,
        )
        record_transaction(rows, design, size, "retire", tx)

    state = c.readProject(1)

    assert int(state[4]) == size
    assert int(state[5]) == size

    assert int(c.total_issued()) == size
    assert int(c.total_retired()) == size

    return rows


def benchmark_erc20(size):
    design = "ERC20_RANGE"
    rows = []

    c, admin, holder, receiver = setup_contract(design, size)

    range_id = 101

    # ISSUE
    tx = c.issueRange(
        1,
        range_id,
        size,
        replay_key(design, size, "issue", 0),
        sender=admin,
    )
    record_transaction(rows, design, size, "issue", tx)

    assert int(c.balanceOf(holder.address)) == size

    # TRANSFER
    tx = c.transferRange(
        receiver.address,
        range_id,
        size,
        sender=holder,
    )
    record_transaction(rows, design, size, "transfer", tx)

    assert int(c.balanceOf(holder.address)) == 0
    assert int(c.balanceOf(receiver.address)) == size

    # RETIRE
    tx = c.retireRange(
        range_id,
        size,
        replay_key(design, size, "retire", 0),
        sender=receiver,
    )
    record_transaction(rows, design, size, "retire", tx)

    assert int(c.balanceOf(receiver.address)) == 0
    assert int(c.totalSupply()) == 0

    assert int(c.total_issued()) == size
    assert int(c.total_retired()) == size

    state = c.readProject(1)

    assert int(state[4]) == size
    assert int(state[5]) == size

    return rows


def write_csv(path, rows, fieldnames):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def summarize(detail_rows, sizes):
    grouped = defaultdict(list)

    for row in detail_rows:
        key = (
            row["design"],
            row["credits"],
            row["operation"],
        )
        grouped[key].append(row["gas_used"])

    summary = []

    for size in sizes:
        for design in DESIGNS:
            for operation in OPERATIONS:
                key = (design, size, operation)
                values = grouped.get(key, [])

                if not values:
                    summary.append(
                        {
                            "design": design,
                            "credits": size,
                            "operation": operation,
                            "status": "not_measured",
                            "tx_count": 0,
                            "total_gas": "",
                            "mean_gas_per_tx": "",
                            "gas_per_credit": "",
                        }
                    )
                    continue

                total_gas = sum(values)

                summary.append(
                    {
                        "design": design,
                        "credits": size,
                        "operation": operation,
                        "status": "measured",
                        "tx_count": len(values),
                        "total_gas": total_gas,
                        "mean_gas_per_tx": round(total_gas / len(values), 2),
                        "gas_per_credit": round(total_gas / size, 4),
                    }
                )

    return summary


def main():
    raw_sizes = os.getenv("CARBONTRACE_SIZES", "1,100")

    sizes = sorted({int(item.strip()) for item in raw_sizes.split(",")})

    if not sizes or any(size <= 0 for size in sizes):
        raise ValueError("All workload sizes must be positive")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    detail_rows = []

    print("=" * 65)
    print("CARBONTRACE CROSS-DESIGN GAS BENCHMARK")
    print(f"Workload sizes: {sizes}")
    print("=" * 65)

    for size in sizes:
        for design in DESIGNS:
            print(f"\n[RUN] {design} | {size} credits")

            if design == "ERC721" and size > ERC721_MAX_CREDITS:
                print(f"[SKIP] ERC-721 workload exceeds {ERC721_MAX_CREDITS} credits")
                continue

            if design == "ERC1155":
                rows = benchmark_erc1155(size)

            elif design == "ERC721":
                rows = benchmark_erc721(size)

            else:
                rows = benchmark_erc20(size)

            detail_rows.extend(rows)

            print("[PASS] State verification")

            for operation in OPERATIONS:
                values = [
                    row["gas_used"] for row in rows if row["operation"] == operation
                ]

                print(f"  {operation:8s} tx={len(values):4d} total_gas={sum(values):,}")

    summary = summarize(detail_rows, sizes)

    write_csv(
        DETAIL_PATH,
        detail_rows,
        [
            "design",
            "credits",
            "operation",
            "gas_used",
            "tx_hash",
            "status",
        ],
    )

    write_csv(
        SUMMARY_PATH,
        summary,
        [
            "design",
            "credits",
            "operation",
            "status",
            "tx_count",
            "total_gas",
            "mean_gas_per_tx",
            "gas_per_credit",
        ],
    )

    print("\n" + "=" * 65)
    print("BENCHMARK FINISHED")
    print(f"Transactions measured: {len(detail_rows)}")
    print(f"Details: {DETAIL_PATH}")
    print(f"Summary: {SUMMARY_PATH}")
    print("=" * 65)


if __name__ == "__main__":
    main()
