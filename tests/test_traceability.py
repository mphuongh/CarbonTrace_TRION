"""
T4.3 - CarbonTrace Traceability Evaluation

Scenario:
    Issue 100 credits
    Transfer 30 credits from A to B
    Retire 10 credits from B

Expected:
    Holder A = 70
    Holder B = 20
    Retired = 10
    Outstanding = 90

Evaluates:
    - Project provenance
    - Holder accounting
    - Retirement tracking
    - Supply conservation
    - Individual credit identity (ERC-721)

These tests validate each contract's implemented
traceability properties. They do not prove that
external registry records are authentic.
"""

from ape import accounts, project
from eth_utils import keccak


PROJECT_ID = 1
ISSUED = 100
TRANSFERRED = 30
RETIRED = 10

EXPECTED_A = 70
EXPECTED_B = 20
EXPECTED_OUTSTANDING = 90


def digest(name):
    return keccak(text=f"traceability:{name}")


def setup_registry(contract_name):
    admin = accounts.test_accounts[0]
    holder_a = accounts.test_accounts[1]
    holder_b = accounts.test_accounts[2]

    contract_type = getattr(project, contract_name)
    contract = contract_type.deploy(sender=admin)

    contract.registerProject(
        PROJECT_ID,
        digest(f"{contract_name}:source"),
        sender=holder_a,
    )

    contract.approveProject(
        PROJECT_ID,
        ISSUED,
        sender=admin,
    )

    return contract, admin, holder_a, holder_b


def verify_project_counters(contract):
    state = contract.readProject(PROJECT_ID)

    assert int(state[2]) == 2  # Approved
    assert int(state[3]) == ISSUED
    assert int(state[4]) == ISSUED
    assert int(state[5]) == RETIRED

    assert int(state[4]) - int(state[5]) == EXPECTED_OUTSTANDING


def test_erc1155_traceability():
    c, admin, a, b = setup_registry("CarbonTrace")

    token_id = 1001

    # ISSUE
    c.issueCredits(
        PROJECT_ID,
        token_id,
        ISSUED,
        digest("1155:issue"),
        sender=admin,
    )

    assert int(c.balanceOf(a.address, token_id)) == 100
    assert int(c.batch_project(token_id)) == PROJECT_ID
    assert bool(c.batch_assigned(token_id))

    # TRANSFER
    c.safeTransferFrom(
        a.address,
        b.address,
        token_id,
        TRANSFERRED,
        b"",
        sender=a,
    )

    assert int(c.balanceOf(a.address, token_id)) == 70
    assert int(c.balanceOf(b.address, token_id)) == 30

    # RETIRE
    c.retireCredits(
        token_id,
        RETIRED,
        digest("1155:retire"),
        sender=b,
    )

    assert int(c.balanceOf(a.address, token_id)) == EXPECTED_A
    assert int(c.balanceOf(b.address, token_id)) == EXPECTED_B

    # Aggregate amount remains traceable.
    assert int(c.token_supply(token_id)) == EXPECTED_OUTSTANDING
    assert int(c.batch_project(token_id)) == PROJECT_ID

    verify_project_counters(c)

    assert (
        int(c.balanceOf(a.address, token_id))
        + int(c.balanceOf(b.address, token_id))
        + RETIRED
        == ISSUED
    )


def test_erc721_traceability():
    c, admin, a, b = setup_registry("CarbonTrace721")

    token_ids = list(range(1001, 1101))

    # ISSUE: 100 individual NFTs.
    for token_id in token_ids:
        c.issueCredit(
            PROJECT_ID,
            token_id,
            digest(f"721:issue:{token_id}"),
            sender=admin,
        )

        assert c.ownerOf(token_id) == a.address
        assert int(c.projectOf(token_id)) == PROJECT_ID

    # TRANSFER: first 30 NFTs.
    transferred_ids = token_ids[:TRANSFERRED]

    for token_id in transferred_ids:
        c.transferFrom(
            a.address,
            b.address,
            token_id,
            sender=a,
        )

    # RETIRE: first 10 transferred NFTs.
    retired_ids = transferred_ids[:RETIRED]

    for token_id in retired_ids:
        c.retireCredit(
            token_id,
            digest(f"721:retire:{token_id}"),
            sender=b,
        )

    remaining_b_ids = transferred_ids[RETIRED:]
    remaining_a_ids = token_ids[TRANSFERRED:]

    assert len(remaining_a_ids) == EXPECTED_A
    assert len(remaining_b_ids) == EXPECTED_B
    assert len(retired_ids) == RETIRED

    # Individual credit-level verification.
    for token_id in remaining_a_ids:
        assert c.ownerOf(token_id) == a.address

    for token_id in remaining_b_ids:
        assert c.ownerOf(token_id) == b.address

    for token_id in retired_ids:
        assert c.ownerOf(token_id) == "0x0000000000000000000000000000000000000000"

    # Provenance is retained even after burning.
    for token_id in token_ids:
        assert int(c.projectOf(token_id)) == PROJECT_ID

    assert int(c.total_issued()) == ISSUED
    assert int(c.total_retired()) == RETIRED

    verify_project_counters(c)

    assert len(remaining_a_ids) + len(remaining_b_ids) + len(retired_ids) == ISSUED


def test_erc20_range_traceability():
    c, admin, a, b = setup_registry("CarbonTrace20")

    range_id = 101

    # ISSUE: 100 credits in one serial range.
    c.issueRange(
        PROJECT_ID,
        range_id,
        ISSUED,
        digest("20:issue"),
        sender=admin,
    )

    range_info = c.readRange(range_id)

    assert int(range_info[0]) == PROJECT_ID
    assert int(range_info[1]) == 1
    assert int(range_info[2]) == ISSUED

    # TRANSFER
    c.transferRange(
        b.address,
        range_id,
        TRANSFERRED,
        sender=a,
    )

    assert int(c.range_balance(range_id, a.address)) == 70
    assert int(c.range_balance(range_id, b.address)) == 30

    # RETIRE
    c.retireRange(
        range_id,
        RETIRED,
        digest("20:retire"),
        sender=b,
    )

    assert int(c.balanceOf(a.address)) == EXPECTED_A
    assert int(c.balanceOf(b.address)) == EXPECTED_B

    assert int(c.range_balance(range_id, a.address)) == EXPECTED_A
    assert int(c.range_balance(range_id, b.address)) == EXPECTED_B

    assert int(c.range_retired(range_id)) == RETIRED
    assert int(c.range_project(range_id)) == PROJECT_ID

    assert int(c.total_issued()) == ISSUED
    assert int(c.total_retired()) == RETIRED
    assert int(c.totalSupply()) == EXPECTED_OUTSTANDING

    range_info = c.readRange(range_id)
    assert int(range_info[3]) == RETIRED

    verify_project_counters(c)

    assert int(c.range_balance(range_id, a.address)) + int(
        c.range_balance(range_id, b.address)
    ) + int(c.range_retired(range_id)) == int(c.range_length(range_id))
