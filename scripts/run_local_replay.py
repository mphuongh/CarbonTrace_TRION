"""
Run CarbonTrace local on-chain replay using Ape.

Synthetic dataset:
    ape run run_local_replay

Berkeley dataset (pilot):
    CARBONTRACE_DATASET=berkeley CARBONTRACE_LIMIT=3 ape run run_local_replay

Berkeley dataset (full):
    CARBONTRACE_DATASET=berkeley ape run run_local_replay
"""

import csv
import json
import os
import sys
from pathlib import Path

from ape import accounts, chain, project
from eth_utils import keccak

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "src"))

from carbontrace.data import write_csv
from carbontrace.reconcile import reconcile


def get_token_id(row):
    """Generate deterministic ERC-1155 token ID."""
    return int.from_bytes(
        keccak(text=row["canonical_key"]),
        "big",
    )


def get_source_digest(row):
    """Support both synthetic and Berkeley manifest schemas."""
    source_hash = row.get("source_sha256") or row.get("source_hash")

    if not source_hash:
        raise ValueError(f"Missing source hash for project {row['project_id']}")

    digest = bytes.fromhex(source_hash)

    if len(digest) != 32:
        raise ValueError(f"Invalid source SHA-256 for {row['project_id']}")

    return digest


def get_operation_key(row, operation):
    """Generate or load a deterministic 32-byte replay key."""
    field = "mint_key" if operation == "mint" else "retire_key"

    if row.get(field):
        key = bytes.fromhex(row[field])
    else:
        key = keccak(text=(f"carbontrace|{operation}|{row['canonical_key']}"))

    if len(key) != 32:
        raise ValueError(f"Invalid {field} for {row['project_id']}")

    return key


def load_manifest():
    """Load the selected dataset and optional project limit."""
    dataset = os.environ.get(
        "CARBONTRACE_DATASET",
        "synthetic",
    ).lower()

    if dataset not in ("synthetic", "berkeley"):
        raise ValueError("CARBONTRACE_DATASET must be synthetic or berkeley")

    filename = (
        "berkeley_replay_manifest.csv"
        if dataset == "berkeley"
        else "replay_manifest.csv"
    )

    manifest_path = ROOT / "data" / "processed" / filename

    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")

    with manifest_path.open(
        encoding="utf-8",
        newline="",
    ) as f:
        rows = list(csv.DictReader(f))

    if not rows:
        raise ValueError("Replay manifest contains no rows")

    limit = os.environ.get("CARBONTRACE_LIMIT")

    if limit is not None:
        limit = int(limit)

        if limit < 1:
            raise ValueError("CARBONTRACE_LIMIT must be positive")

        rows = rows[:limit]

    seen_tokens = set()

    for row in rows:
        if not row.get("project_id"):
            raise ValueError("Missing project_id")

        token_id = get_token_id(row)

        if token_id in seen_tokens:
            raise ValueError(f"Duplicate token ID: {row['project_id']}")

        seen_tokens.add(token_id)

        # Validate numeric quantities before deployment.
        issued = int(row["issued"])
        retired = int(row["retired"])

        if issued <= 0 or retired < 0 or retired > issued:
            raise ValueError(f"Invalid credit amounts for {row['project_id']}")

        if row.get("remaining") not in (None, ""):
            remaining = int(row["remaining"])

            if remaining != issued - retired:
                raise ValueError(f"Remaining mismatch for {row['project_id']}")

        get_source_digest(row)
        get_operation_key(row, "mint")
        get_operation_key(row, "retire")

    return dataset, rows


def verify_contract_state(contract, holder, rows):
    """
    Read actual balances directly from contract storage.

    balanceOfBatch supports up to 100 owner/token pairs.
    The replay currently uses one holder account per project.

    This check does not assume a totalSupply getter exists.
    """
    state_checks = []

    batch_size = 100

    for start in range(0, len(rows), batch_size):
        batch = rows[start : start + batch_size]

        owners = [holder.address] * len(batch)
        token_ids = [get_token_id(row) for row in batch]

        # Actual on-chain contract calls.
        balances = contract.balanceOfBatch(
            owners,
            token_ids,
        )

        if len(balances) != len(batch):
            raise AssertionError("balanceOfBatch returned unexpected result count")

        for row, token_id, balance in zip(
            batch,
            token_ids,
            balances,
        ):
            expected = int(row["issued"]) - int(row["retired"])

            actual = int(balance)

            state_checks.append(
                {
                    "project_id": row["project_id"],
                    "token_id": str(token_id),
                    "source_issued": int(row["issued"]),
                    "source_retired": int(row["retired"]),
                    "expected_balance": expected,
                    "actual_balance": actual,
                    "delta_balance": actual - expected,
                    "passed": int(actual == expected),
                }
            )

    return state_checks


def main():
    dataset, rows = load_manifest()

    print("=" * 60)
    print("CARBONTRACE LOCAL ON-CHAIN REPLAY")
    print("=" * 60)
    print(f"Dataset: {dataset}")
    print(f"Selected projects: {len(rows)}")

    admin = accounts.test_accounts[0]
    holder = accounts.test_accounts[1]

    # Deploy a fresh contract on the local test chain.
    contract = project.CarbonTrace.deploy(
        sender=admin,
    )

    receipts = []
    indexed_events = []
    source_rows = []

    # --------------------------------------------------
    # 1. Register, approve, issue, and retire credits.
    # --------------------------------------------------

    for i, row in enumerate(rows):
        project_id = row["project_id"]

        # Internal numeric identifier used by the contract.
        pid = i + 1

        token_id = get_token_id(row)

        issued = int(row["issued"])
        retired = int(row["retired"])

        source_rows.append(
            {
                "token_id": str(token_id),
                "project_id": project_id,
                "issued": issued,
                "retired": retired,
            }
        )

        digest = get_source_digest(row)

        # Register project.
        contract.registerProject(
            pid,
            digest,
            sender=holder,
        )

        # Approve project and set quota.
        contract.approveProject(
            pid,
            issued,
            sender=admin,
        )

        # Issue credits.
        mint_key = get_operation_key(row, "mint")

        minted = contract.issueCredits(
            pid,
            token_id,
            issued,
            mint_key,
            sender=admin,
        )

        receipts.append(
            {
                "project_id": project_id,
                "token_id": str(token_id),
                "kind": "issue",
                "amount": issued,
                "gas_used": int(minted.gas_used),
                "tx_hash": str(minted.txn_hash),
            }
        )

        for log_idx, log in enumerate(minted.decode_logs(contract.CreditsIssued.abi)):
            indexed_events.append(
                {
                    "chain_id": chain.provider.chain_id,
                    "tx_hash": str(minted.txn_hash),
                    "log_index": log_idx,
                    "token_id": str(log.tokenId),
                    "kind": "issue",
                    "amount": int(log.amount),
                    "from": "0x0",
                    "to": str(holder.address),
                }
            )

        # Retire credits if the source reports retirements.
        if retired > 0:
            retire_key = get_operation_key(
                row,
                "retire",
            )

            burned = contract.retireCredits(
                token_id,
                retired,
                retire_key,
                sender=holder,
            )

            receipts.append(
                {
                    "project_id": project_id,
                    "token_id": str(token_id),
                    "kind": "retire",
                    "amount": retired,
                    "gas_used": int(burned.gas_used),
                    "tx_hash": str(burned.txn_hash),
                }
            )

            for log_idx, log in enumerate(
                burned.decode_logs(contract.CreditsRetired.abi)
            ):
                indexed_events.append(
                    {
                        "chain_id": chain.provider.chain_id,
                        "tx_hash": str(burned.txn_hash),
                        "log_index": log_idx,
                        "token_id": str(log.tokenId),
                        "kind": "retire",
                        "amount": int(log.amount),
                        "from": str(holder.address),
                        "to": "0x0",
                    }
                )

    # --------------------------------------------------
    # 2. Reconcile Berkeley/source data against events.
    # --------------------------------------------------

    comparisons = reconcile(
        source_rows,
        indexed_events,
    )

    events_passed = all(bool(result["passed"]) for result in comparisons)

    # --------------------------------------------------
    # 3. Verify actual on-chain contract balances.
    # --------------------------------------------------

    state_checks = verify_contract_state(
        contract,
        holder,
        rows,
    )

    state_passed = all(bool(result["passed"]) for result in state_checks)

    # --------------------------------------------------
    # 4. Save evidence and evaluation files.
    # --------------------------------------------------

    result_dir = ROOT / (
        "results/onchain_berkeley" if dataset == "berkeley" else "results/onchain"
    )

    result_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    write_csv(
        result_dir / "receipts.csv",
        receipts,
        (
            "project_id",
            "token_id",
            "kind",
            "amount",
            "gas_used",
            "tx_hash",
        ),
    )

    write_csv(
        result_dir / "decoded_onchain_events.csv",
        indexed_events,
        (
            "chain_id",
            "tx_hash",
            "log_index",
            "token_id",
            "kind",
            "amount",
            "from",
            "to",
        ),
    )

    write_csv(
        result_dir / "reconciliation.csv",
        comparisons,
        (
            "token_id",
            "project_id",
            "source_issued",
            "event_issued",
            "source_retired",
            "event_retired",
            "delta_issued",
            "delta_retired",
            "event_outstanding",
            "holder_balance_sum",
            "passed",
        ),
    )

    write_csv(
        result_dir / "contract_state_verification.csv",
        state_checks,
        (
            "project_id",
            "token_id",
            "source_issued",
            "source_retired",
            "expected_balance",
            "actual_balance",
            "delta_balance",
            "passed",
        ),
    )

    deployment_info = {
        "address": str(contract.address),
        "chain_id": chain.provider.chain_id,
        "type": "local educational deployment",
        "dataset": dataset,
        "selected_rows": len(rows),
        "event_reconciliation_passed": events_passed,
        "contract_state_passed": state_passed,
        "credits_issued": sum(int(row["issued"]) for row in rows),
        "credits_retired": sum(int(row["retired"]) for row in rows),
    }

    (result_dir / "deployment.json").write_text(
        json.dumps(
            deployment_info,
            indent=2,
        ),
        encoding="utf-8",
    )

    # --------------------------------------------------
    # 5. Final assertions and summary.
    # --------------------------------------------------

    print("\n" + "=" * 60)
    print("CARBONTRACE REPLAY RESULTS")
    print("=" * 60)

    print(f"Dataset: {dataset}")
    print(f"Projects replayed: {len(rows)}")
    print(f"Transaction receipts (issue/retire): {len(receipts)}")

    print(
        f"Event reconciliation: "
        f"{sum(bool(r['passed']) for r in comparisons)}"
        f"/{len(comparisons)}"
    )

    print(
        f"Contract state verification: "
        f"{sum(bool(r['passed']) for r in state_checks)}"
        f"/{len(state_checks)}"
    )

    print(
        "Total issued:",
        deployment_info["credits_issued"],
    )

    print(
        "Total retired:",
        deployment_info["credits_retired"],
    )

    print(
        "Expected outstanding:",
        deployment_info["credits_issued"] - deployment_info["credits_retired"],
    )

    print("Results directory:", result_dir)

    if not events_passed:
        raise AssertionError("Event reconciliation failed. Inspect reconciliation.csv")

    if not state_passed:
        raise AssertionError(
            "On-chain contract state verification failed. "
            "Inspect contract_state_verification.csv"
        )

    print("\nSUCCESS: ALL EVENT AND CONTRACT STATE CHECKS PASSED")
