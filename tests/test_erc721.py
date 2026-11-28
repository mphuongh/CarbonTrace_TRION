import pytest

from ape import accounts, project
from eth_utils import keccak


def test_erc721_lifecycle():
    admin = accounts.test_accounts[0]
    holder = accounts.test_accounts[1]
    receiver = accounts.test_accounts[2]

    c = project.CarbonTrace721.deploy(sender=admin)

    # Register and approve a project.
    c.registerProject(
        1,
        keccak(text="project-1"),
        sender=holder,
    )

    c.approveProject(
        1,
        2,
        sender=admin,
    )

    # Each NFT represents one credit.
    c.issueCredit(
        1,
        1001,
        keccak(text="mint-1001"),
        sender=admin,
    )

    c.issueCredit(
        1,
        1002,
        keccak(text="mint-1002"),
        sender=admin,
    )

    assert c.ownerOf(1001) == holder.address
    assert c.ownerOf(1002) == holder.address
    assert c.total_issued() == 2

    # Transfer one credit.
    c.transferFrom(
        holder.address,
        receiver.address,
        1001,
        sender=holder,
    )

    assert c.ownerOf(1001) == receiver.address

    # Retire the transferred credit.
    c.retireCredit(
        1001,
        keccak(text="retire-1001"),
        sender=receiver,
    )

    assert c.ownerOf(1001) == "0x0000000000000000000000000000000000000000"
    assert c.total_retired() == 1

    p = c.readProject(1)

    assert int(p[4]) == 2
    assert int(p[5]) == 1
    assert c.total_issued() - c.total_retired() == 1


def test_erc721_duplicate_token_rejected():
    admin = accounts.test_accounts[0]
    holder = accounts.test_accounts[1]

    c = project.CarbonTrace721.deploy(sender=admin)

    c.registerProject(
        1,
        keccak(text="project-1"),
        sender=holder,
    )

    c.approveProject(1, 2, sender=admin)

    c.issueCredit(
        1,
        1001,
        keccak(text="mint-first"),
        sender=admin,
    )

    with pytest.raises(Exception):
        c.issueCredit(
            1,
            1001,
            keccak(text="mint-duplicate"),
            sender=admin,
        )

    assert c.total_issued() == 1
    assert c.ownerOf(1001) == holder.address


def test_erc721_unauthorized_retirement():
    admin = accounts.test_accounts[0]
    holder = accounts.test_accounts[1]
    attacker = accounts.test_accounts[2]

    c = project.CarbonTrace721.deploy(sender=admin)

    c.registerProject(
        1,
        keccak(text="project-1"),
        sender=holder,
    )

    c.approveProject(1, 1, sender=admin)

    c.issueCredit(
        1,
        1001,
        keccak(text="mint-1001"),
        sender=admin,
    )

    with pytest.raises(Exception):
        c.retireCredit(
            1001,
            keccak(text="unauthorized-retire"),
            sender=attacker,
        )

    assert c.ownerOf(1001) == holder.address
    assert c.total_retired() == 0
