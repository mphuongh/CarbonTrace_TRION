"""
CarbonTrace T5: Single vs Batch Transfer Gas Benchmark.

Run:
    CARBONTRACE_BENCH_SIZES=1,10 ape run benchmark_gas
    ape run benchmark_gas

Only transfer gas is included in the comparison.
Setup transactions (deploy, register, approve, issue)
are excluded.
"""

import csv
import os
from pathlib import Path
from statistics import mean

from ape import accounts, project
from eth_utils import keccak

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "results" / "evaluation"

TRANSFER_AMOUNT = 1
INITIAL_AMOUNT = 2


def prepare_contract(count, scenario):
    """
    Deploy an independent contract and initialize
    exactly `count` distinct token IDs.
    """
    admin = accounts.test_accounts[0]
    holder = accounts.test_accounts[1]
    receiver = accounts.test_accounts[2]

    contract = project.CarbonTrace.deploy(sender=admin)

    token_ids = []

    for i in range(count):
        project_id = i + 1

        canonical_key = f"gas-benchmark|{scenario}|{i}"

        token_id = int.from_bytes(keccak(text=canonical_key), "big")

        digest = keccak(text=f"source|{canonical_key}")

        mint_key = keccak(text=f"mint|{canonical_key}")

        contract.registerProject(project_id, digest, sender=holder)

        contract.approveProject(project_id, INITIAL_AMOUNT, sender=admin)

        contract.issueCredits(
            project_id, token_id, INITIAL_AMOUNT, mint_key, sender=admin
        )

        token_ids.append(token_id)

    # Verify initialization.
    before = contract.balanceOfBatch([holder.address] * count, token_ids)

    assert all(int(balance) == INITIAL_AMOUNT for balance in before), (
        "Incorrect initial holder balance"
    )

    return contract, holder, receiver, token_ids


def verify_transfer(contract, holder, receiver, token_ids):
    """Verify both sender and receiver balances."""
    count = len(token_ids)

    sender_balances = contract.balanceOfBatch([holder.address] * count, token_ids)

    receiver_balances = contract.balanceOfBatch([receiver.address] * count, token_ids)

    for sender_balance, receiver_balance in zip(sender_balances, receiver_balances):
        sender_balance = int(sender_balance)
        receiver_balance = int(receiver_balance)

        assert sender_balance == (INITIAL_AMOUNT - TRANSFER_AMOUNT)

        assert receiver_balance == TRANSFER_AMOUNT

        # Transfer must preserve total circulating balance.
        assert sender_balance + receiver_balance == INITIAL_AMOUNT


def benchmark_single(count):
    """
    Transfer N distinct token IDs using
    N separate transactions.
    """
    contract, holder, receiver, ids = prepare_contract(count, f"single-{count}")

    gas_values = []

    for token_id in ids:
        receipt = contract.safeTransferFrom(
            holder.address,
            receiver.address,
            token_id,
            TRANSFER_AMOUNT,
            b"",
            sender=holder,
        )

        gas_values.append(int(receipt.gas_used))

    verify_transfer(contract, holder, receiver, ids)

    return {
        "batch_size": count,
        "method": "single",
        "tx_count": len(gas_values),
        "total_gas": sum(gas_values),
        "mean_gas_per_tx": mean(gas_values),
        "gas_per_token": sum(gas_values) / count,
        "state_verified": 1,
    }


def benchmark_batch(count):
    """
    Transfer N distinct token IDs using
    one batch transaction.
    """
    contract, holder, receiver, ids = prepare_contract(count, f"batch-{count}")

    amounts = [TRANSFER_AMOUNT] * count

    receipt = contract.safeBatchTransferFrom(
        holder.address, receiver.address, ids, amounts, b"", sender=holder
    )

    gas_used = int(receipt.gas_used)

    verify_transfer(contract, holder, receiver, ids)

    return {
        "batch_size": count,
        "method": "batch",
        "tx_count": 1,
        "total_gas": gas_used,
        "mean_gas_per_tx": gas_used,
        "gas_per_token": gas_used / count,
        "state_verified": 1,
    }


def main():
    raw_sizes = os.environ.get("CARBONTRACE_BENCH_SIZES", "1,10,100")

    sizes = [int(value.strip()) for value in raw_sizes.split(",")]

    if not sizes or any(size < 1 or size > 100 for size in sizes):
        raise ValueError("Batch sizes must be within 1..100")

    if len(set(sizes)) != len(sizes):
        raise ValueError("Duplicate batch size")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    results = []
    comparisons = []

    print("=" * 60)
    print("CARBONTRACE GAS BENCHMARK")
    print("Single vs Batch Transfer")
    print("Batch sizes:", sizes)
    print("=" * 60)

    for size in sizes:
        print(f"\nBenchmarking N = {size}")

        single = benchmark_single(size)
        batch = benchmark_batch(size)

        results.extend([single, batch])

        single_gas = single["total_gas"]
        batch_gas = batch["total_gas"]

        saving = (single_gas - batch_gas) / single_gas * 100

        comparisons.append(
            {
                "batch_size": size,
                "single_total_gas": single_gas,
                "batch_total_gas": batch_gas,
                "gas_saved": single_gas - batch_gas,
                "saving_percent": round(saving, 2),
                "single_tx_count": single["tx_count"],
                "batch_tx_count": batch["tx_count"],
                "state_verified": 1,
            }
        )

        print(f"Single gas: {single_gas:,}")
        print(f"Batch gas:  {batch_gas:,}")
        print(f"Gas saving: {saving:.2f}%")
        print("Balance verification: PASSED")

    suffix = "_".join(str(n) for n in sizes)

    detailed_path = OUTPUT_DIR / f"gas_benchmark_details_{suffix}.csv"

    comparison_path = OUTPUT_DIR / f"gas_benchmark_comparison_{suffix}.csv"

    with detailed_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    with comparison_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(comparisons[0].keys()))
        writer.writeheader()
        writer.writerows(comparisons)

    print("\n" + "=" * 60)
    print("BENCHMARK COMPLETE")
    print("=" * 60)

    for item in comparisons:
        print(
            f"N={item['batch_size']}: "
            f"single={item['single_total_gas']:,}, "
            f"batch={item['batch_total_gas']:,}, "
            f"saving={item['saving_percent']:.2f}%"
        )

    print("\nDetailed results:", detailed_path)
    print("Comparison:", comparison_path)
    print("ALL BALANCE CHECKS PASSED")
