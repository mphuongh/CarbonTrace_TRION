"""
T5.2 - ERC-1155 Batch Size Boundary Test

ST-02:
- 100 token IDs: accepted
- 101 token IDs: rejected
- Rejected call must not change balances

This tests the ABI/contract input boundary,
not the Ethereum block gas limit.
"""

import pytest

from ape import accounts, project
from eth_utils import keccak


def setup_batch_contract():
    admin = accounts.test_accounts[0]
    holder = accounts.test_accounts[1]
    receiver = accounts.test_accounts[2]

    contract = project.CarbonTrace.deploy(sender=admin)

    contract.registerProject(
        1,
        keccak(text="T5-ST02-project"),
        sender=holder,
    )

    contract.approveProject(
        1,
        100,
        sender=admin,
    )

    token_ids = list(range(1001, 1101))
    amounts = [1] * 100

    for i, token_id in enumerate(token_ids):
        contract.issueCredits(
            1,
            token_id,
            1,
            keccak(text=f"T5-ST02-issue-{i}"),
            sender=admin,
        )

    return contract, holder, receiver, token_ids, amounts


def test_st02_batch_100_accepted():
    c, holder, receiver, ids, amounts = setup_batch_contract()

    receipt = c.safeBatchTransferFrom(
        holder.address,
        receiver.address,
        ids,
        amounts,
        b"",
        sender=holder,
    )

    assert receipt.gas_used > 0

    for token_id in ids:
        assert int(c.balanceOf(holder.address, token_id)) == 0
        assert int(c.balanceOf(receiver.address, token_id)) == 1

    print(f"\nST-02 batch=100 gas_used={receipt.gas_used}")


def test_st02_batch_101_rejected():
    c, holder, receiver, ids, amounts = setup_batch_contract()

    invalid_ids = ids + [1101]
    invalid_amounts = amounts + [1]

    with pytest.raises(Exception):
        c.safeBatchTransferFrom(
            holder.address,
            receiver.address,
            invalid_ids,
            invalid_amounts,
            b"",
            sender=holder,
        )

    # An invalid request must not modify balances.
    for token_id in ids:
        assert int(c.balanceOf(holder.address, token_id)) == 1
        assert int(c.balanceOf(receiver.address, token_id)) == 0

    print("\nST-02 batch=101 rejected; state unchanged")


def test_st01_insufficient_gas():
    """
    ST-01: Attempt credit issuance with insufficient gas.

    Expected:
    - Issuance does not complete
    - No credit is minted
    - Project accounting remains unchanged

    Depending on the Ape provider, the transaction
    may be rejected before execution or fail during execution.
    """

    admin = accounts.test_accounts[0]
    holder = accounts.test_accounts[1]

    c = project.CarbonTrace.deploy(sender=admin)

    c.registerProject(
        1,
        keccak(text="T5-ST01-project"),
        sender=holder,
    )

    c.approveProject(
        1,
        100,
        sender=admin,
    )

    token_id = 9001
    replay_key = keccak(text="T5-ST01-low-gas")

    gas_limit = 50000

    # Verify initial state.
    assert int(c.balanceOf(holder.address, token_id)) == 0
    assert int(c.readProject(1)[4]) == 0

    failure = None

    try:
        c.issueCredits(
            1,
            token_id,
            100,
            replay_key,
            sender=admin,
            gas_limit=gas_limit,
        )
    except Exception as exc:
        failure = exc

    assert failure is not None, "Issuance unexpectedly succeeded with 50,000 gas"

    # No credits should exist after the failed attempt.
    assert int(c.balanceOf(holder.address, token_id)) == 0
    assert int(c.token_supply(token_id)) == 0
    assert int(c.readProject(1)[4]) == 0

    assert not bool(c.used_replay_keys(replay_key))

    print("\nST-01 insufficient gas test")
    print(f"Configured gas limit: {gas_limit:,}")
    print("Result: transaction did not complete")
    print("State verification: PASSED")
    print(f"Exception type: {type(failure).__name__}")
    print(f"Exception details: {str(failure)[:300]}")


def test_st03_exceed_block_gas_limit():
    """
    ST-03: Declare a transaction gas limit greater
    than the current local block gas limit.

    Expected:
    - Transaction does not complete successfully.
    - Contract state remains unchanged.

    The provider's exception determines whether this
    is a pre-execution rejection or another failure.
    """

    from ape import chain

    admin = accounts.test_accounts[0]
    holder = accounts.test_accounts[1]

    c = project.CarbonTrace.deploy(sender=admin)

    c.registerProject(
        1,
        keccak(text="T5-ST03-project"),
        sender=holder,
    )

    c.approveProject(
        1,
        100,
        sender=admin,
    )

    block_gas_limit = int(chain.blocks.head.gas_limit)
    declared_gas_limit = block_gas_limit + 1

    token_id = 9003
    replay_key = keccak(text="T5-ST03-issue")

    assert int(c.readProject(1)[4]) == 0
    assert int(c.balanceOf(holder.address, token_id)) == 0

    failure = None

    try:
        c.issueCredits(
            1,
            token_id,
            100,
            replay_key,
            sender=admin,
            gas_limit=declared_gas_limit,
        )
    except Exception as exc:
        failure = exc

    # This test is intended to establish a rejection.
    assert failure is not None, (
        "Transaction unexpectedly succeeded despite "
        "declared gas limit exceeding block gas limit"
    )

    # Verify state was not modified.
    assert int(c.readProject(1)[4]) == 0
    assert int(c.balanceOf(holder.address, token_id)) == 0
    assert int(c.token_supply(token_id)) == 0
    assert not bool(c.used_replay_keys(replay_key))

    print("\nST-03 Block Gas Limit Test")
    print(f"Block gas limit: {block_gas_limit:,}")
    print(f"Declared tx gas limit: {declared_gas_limit:,}")
    print("Result: transaction did not complete")
    print("State verification: PASSED")
    print(f"Exception type: {type(failure).__name__}")
    print(f"Exception details: {str(failure)[:500]}")
