import pytest

from ape import accounts, project
from eth_utils import keccak


def deploy_registry(quota=1000):
    admin = accounts.test_accounts[0]
    holder = accounts.test_accounts[1]
    receiver = accounts.test_accounts[2]

    c = project.CarbonTrace20.deploy(sender=admin)

    c.registerProject(
        1,
        keccak(text="carbon-project-1"),
        sender=holder,
    )

    c.approveProject(
        1,
        quota,
        sender=admin,
    )

    return c, admin, holder, receiver


def test_erc20_lifecycle():
    c, admin, holder, receiver = deploy_registry()

    c.issueRange(
        1,
        101,
        1000,
        keccak(text="issue-range-101"),
        sender=admin,
    )

    assert c.totalSupply() == 1000
    assert c.total_issued() == 1000
    assert c.balanceOf(holder.address) == 1000

    # Transfer 300 credits to another holder.
    c.transferRange(
        receiver.address,
        101,
        300,
        sender=holder,
    )

    assert c.balanceOf(holder.address) == 700
    assert c.balanceOf(receiver.address) == 300

    assert c.range_balance(101, holder.address) == 700
    assert c.range_balance(101, receiver.address) == 300

    # Retire 100 credits.
    c.retireRange(
        101,
        100,
        keccak(text="retire-range-101"),
        sender=receiver,
    )

    assert c.total_retired() == 100
    assert c.totalSupply() == 900

    assert c.balanceOf(holder.address) == 700
    assert c.balanceOf(receiver.address) == 200

    assert c.total_issued() - c.total_retired() == c.totalSupply()

    range_data = c.readRange(101)

    assert int(range_data[0]) == 1
    assert int(range_data[1]) == 1
    assert int(range_data[2]) == 1000
    assert int(range_data[3]) == 100


def test_erc20_duplicate_range_rejected():
    c, admin, holder, _ = deploy_registry()

    c.issueRange(
        1,
        101,
        100,
        keccak(text="first-issuance"),
        sender=admin,
    )

    with pytest.raises(Exception):
        c.issueRange(
            1,
            101,
            100,
            keccak(text="second-issuance"),
            sender=admin,
        )

    assert c.total_issued() == 100
    assert c.totalSupply() == 100


def test_erc20_over_retirement_rejected():
    c, admin, holder, _ = deploy_registry()

    c.issueRange(
        1,
        101,
        100,
        keccak(text="issue-100"),
        sender=admin,
    )

    with pytest.raises(Exception):
        c.retireRange(
            101,
            101,
            keccak(text="retire-too-much"),
            sender=holder,
        )

    assert c.total_retired() == 0
    assert c.totalSupply() == 100


def test_erc20_unauthorized_transfer():
    c, admin, holder, attacker = deploy_registry()

    c.issueRange(
        1,
        101,
        100,
        keccak(text="issue-100"),
        sender=admin,
    )

    with pytest.raises(Exception):
        c.transferRange(
            holder.address,
            101,
            50,
            sender=attacker,
        )

    assert c.balanceOf(holder.address) == 100
    assert c.balanceOf(attacker.address) == 0


def test_erc20_serial_ranges():
    c, admin, holder, _ = deploy_registry()

    c.issueRange(
        1,
        101,
        100,
        keccak(text="issue-first"),
        sender=admin,
    )

    c.issueRange(
        1,
        102,
        200,
        keccak(text="issue-second"),
        sender=admin,
    )

    first = c.readRange(101)
    second = c.readRange(102)

    assert int(first[1]) == 1
    assert int(first[2]) == 100

    assert int(second[1]) == 101
    assert int(second[2]) == 200

    assert c.totalSupply() == 300


def test_erc20_replay_protection():
    c, admin, holder, _ = deploy_registry()

    key = keccak(text="unique-issue-key")

    c.issueRange(
        1,
        101,
        100,
        key,
        sender=admin,
    )

    with pytest.raises(Exception):
        c.issueRange(
            1,
            102,
            100,
            key,
            sender=admin,
        )

    assert c.total_issued() == 100


import pytest

from ape import accounts, project
from eth_utils import keccak


def deploy_registry(quota=1000):
    admin = accounts.test_accounts[0]
    holder = accounts.test_accounts[1]
    receiver = accounts.test_accounts[2]

    c = project.CarbonTrace20.deploy(sender=admin)

    c.registerProject(
        1,
        keccak(text="carbon-project-1"),
        sender=holder,
    )

    c.approveProject(
        1,
        quota,
        sender=admin,
    )

    return c, admin, holder, receiver


def test_erc20_lifecycle():
    c, admin, holder, receiver = deploy_registry()

    c.issueRange(
        1,
        101,
        1000,
        keccak(text="issue-range-101"),
        sender=admin,
    )

    assert c.totalSupply() == 1000
    assert c.total_issued() == 1000
    assert c.balanceOf(holder.address) == 1000

    # Transfer 300 credits to another holder.
    c.transferRange(
        receiver.address,
        101,
        300,
        sender=holder,
    )

    assert c.balanceOf(holder.address) == 700
    assert c.balanceOf(receiver.address) == 300

    assert c.range_balance(101, holder.address) == 700
    assert c.range_balance(101, receiver.address) == 300

    # Retire 100 credits.
    c.retireRange(
        101,
        100,
        keccak(text="retire-range-101"),
        sender=receiver,
    )

    assert c.total_retired() == 100
    assert c.totalSupply() == 900

    assert c.balanceOf(holder.address) == 700
    assert c.balanceOf(receiver.address) == 200

    assert c.total_issued() - c.total_retired() == c.totalSupply()

    range_data = c.readRange(101)

    assert int(range_data[0]) == 1
    assert int(range_data[1]) == 1
    assert int(range_data[2]) == 1000
    assert int(range_data[3]) == 100


def test_erc20_duplicate_range_rejected():
    c, admin, holder, _ = deploy_registry()

    c.issueRange(
        1,
        101,
        100,
        keccak(text="first-issuance"),
        sender=admin,
    )

    with pytest.raises(Exception):
        c.issueRange(
            1,
            101,
            100,
            keccak(text="second-issuance"),
            sender=admin,
        )

    assert c.total_issued() == 100
    assert c.totalSupply() == 100


def test_erc20_over_retirement_rejected():
    c, admin, holder, _ = deploy_registry()

    c.issueRange(
        1,
        101,
        100,
        keccak(text="issue-100"),
        sender=admin,
    )

    with pytest.raises(Exception):
        c.retireRange(
            101,
            101,
            keccak(text="retire-too-much"),
            sender=holder,
        )

    assert c.total_retired() == 0
    assert c.totalSupply() == 100


def test_erc20_unauthorized_transfer():
    c, admin, holder, attacker = deploy_registry()

    c.issueRange(
        1,
        101,
        100,
        keccak(text="issue-100"),
        sender=admin,
    )

    with pytest.raises(Exception):
        c.transferRange(
            holder.address,
            101,
            50,
            sender=attacker,
        )

    assert c.balanceOf(holder.address) == 100
    assert c.balanceOf(attacker.address) == 0


def test_erc20_serial_ranges():
    c, admin, holder, _ = deploy_registry()

    c.issueRange(
        1,
        101,
        100,
        keccak(text="issue-first"),
        sender=admin,
    )

    c.issueRange(
        1,
        102,
        200,
        keccak(text="issue-second"),
        sender=admin,
    )

    first = c.readRange(101)
    second = c.readRange(102)

    assert int(first[1]) == 1
    assert int(first[2]) == 100

    assert int(second[1]) == 101
    assert int(second[2]) == 200

    assert c.totalSupply() == 300


def test_erc20_replay_protection():
    c, admin, holder, _ = deploy_registry()

    key = keccak(text="unique-issue-key")

    c.issueRange(
        1,
        101,
        100,
        key,
        sender=admin,
    )

    with pytest.raises(Exception):
        c.issueRange(
            1,
            102,
            100,
            key,
            sender=admin,
        )

    assert c.total_issued() == 100
