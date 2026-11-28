
#pragma version ^0.4.3

"""
CarbonTrace ERC-20-style serial-range baseline.

Experimental carbon-credit registry:
- Fungible aggregate balances (0 decimals)
- Each nominal credit represents 1 tCO2e
- Immutable issuance ranges
- Per-range holder accounting
- Issue, transfer and retire
- Project quota and replay protection

This contract is NOT fully ERC-20 compliant.
Range-aware transfers are required to preserve provenance.

Not audited or production-ready.
"""

struct Project:
    owner: address
    source_digest: bytes32
    status: uint8
    quota: uint256
    issued: uint256
    retired: uint256


admin: public(address)

projects: HashMap[uint256, Project]

# Aggregate fungible balances.
balanceOf: public(HashMap[address, uint256])
totalSupply: public(uint256)

total_issued: public(uint256)
total_retired: public(uint256)

# Range provenance.
range_exists: public(HashMap[uint256, bool])
range_project: public(HashMap[uint256, uint256])

range_start: public(HashMap[uint256, uint256])
range_length: public(HashMap[uint256, uint256])
range_retired: public(HashMap[uint256, uint256])

# Per-holder quantity belonging to each range.
range_balance: public(HashMap[uint256, HashMap[address, uint256]])

used_replay_keys: public(HashMap[bytes32, bool])

next_serial: public(uint256)


event Transfer:
    sender: indexed(address)
    receiver: indexed(address)
    value: uint256


event RangeTransfer:
    rangeId: indexed(uint256)
    sender: indexed(address)
    receiver: indexed(address)
    amount: uint256


event ProjectRegistered:
    projectId: indexed(uint256)
    owner: indexed(address)
    sourceDigest: bytes32


event ProjectApproved:
    projectId: indexed(uint256)
    quota: uint256


event CreditsIssued:
    projectId: indexed(uint256)
    rangeId: indexed(uint256)
    serialStart: uint256
    amount: uint256
    replayKey: bytes32


event CreditsRetired:
    projectId: indexed(uint256)
    rangeId: indexed(uint256)
    amount: uint256
    replayKey: bytes32


@deploy
def __init__():
    self.admin = msg.sender

    # Serial numbers begin at 1.
    self.next_serial = 1


@external
@view
def decimals() -> uint8:
    return 0


@external
def registerProject(id: uint256, digest: bytes32):
    assert id > 0, "invalid project"
    assert self.projects[id].status == 0, "duplicate project"
    assert digest != empty(bytes32), "empty digest"

    self.projects[id].owner = msg.sender
    self.projects[id].source_digest = digest
    self.projects[id].status = 1

    log ProjectRegistered(
        projectId=id,
        owner=msg.sender,
        sourceDigest=digest
    )


@external
def approveProject(id: uint256, quota: uint256):
    assert msg.sender == self.admin, "not admin"
    assert self.projects[id].status == 1, "not pending"
    assert quota > 0, "zero quota"

    self.projects[id].quota = quota
    self.projects[id].status = 2

    log ProjectApproved(
        projectId=id,
        quota=quota
    )


@external
def issueRange(
    projectId: uint256,
    rangeId: uint256,
    amount: uint256,
    replayKey: bytes32
):
    assert msg.sender == self.admin, "not issuer"

    assert self.projects[projectId].status == 2, "not approved"
    assert amount > 0, "zero amount"

    assert not self.range_exists[rangeId], "range exists"

    assert replayKey != empty(bytes32), "empty key"
    assert not self.used_replay_keys[replayKey], "replay"

    assert (
        self.projects[projectId].issued + amount
        <= self.projects[projectId].quota
    ), "over quota"

    owner: address = self.projects[projectId].owner

    assert not owner.is_contract, "owner contract unsupported"

    serial_start: uint256 = self.next_serial

    self.range_exists[rangeId] = True
    self.range_project[rangeId] = projectId

    self.range_start[rangeId] = serial_start
    self.range_length[rangeId] = amount

    self.next_serial += amount

    self.used_replay_keys[replayKey] = True

    self.range_balance[rangeId][owner] += amount
    self.balanceOf[owner] += amount

    self.projects[projectId].issued += amount
    self.total_issued += amount
    self.totalSupply += amount

    log Transfer(
        sender=empty(address),
        receiver=owner,
        value=amount
    )

    log CreditsIssued(
        projectId=projectId,
        rangeId=rangeId,
        serialStart=serial_start,
        amount=amount,
        replayKey=replayKey
    )


@external
@nonreentrant
def transferRange(
    receiver: address,
    rangeId: uint256,
    amount: uint256
):
    assert receiver != empty(address), "zero recipient"
    assert amount > 0, "zero amount"

    assert self.range_exists[rangeId], "unknown range"

    assert (
        self.range_balance[rangeId][msg.sender] >= amount
    ), "insufficient range balance"

    self.range_balance[rangeId][msg.sender] -= amount
    self.range_balance[rangeId][receiver] += amount

    self.balanceOf[msg.sender] -= amount
    self.balanceOf[receiver] += amount

    log Transfer(
        sender=msg.sender,
        receiver=receiver,
        value=amount
    )

    log RangeTransfer(
        rangeId=rangeId,
        sender=msg.sender,
        receiver=receiver,
        amount=amount
    )


@external
@nonreentrant
def retireRange(
    rangeId: uint256,
    amount: uint256,
    replayKey: bytes32
):
    assert self.range_exists[rangeId], "unknown range"
    assert amount > 0, "zero amount"

    assert replayKey != empty(bytes32), "empty key"
    assert not self.used_replay_keys[replayKey], "replay"

    assert (
        self.range_balance[rangeId][msg.sender] >= amount
    ), "insufficient range balance"

    projectId: uint256 = self.range_project[rangeId]

    self.used_replay_keys[replayKey] = True

    self.range_balance[rangeId][msg.sender] -= amount
    self.balanceOf[msg.sender] -= amount

    self.range_retired[rangeId] += amount

    self.projects[projectId].retired += amount
    self.total_retired += amount
    self.totalSupply -= amount

    log Transfer(
        sender=msg.sender,
        receiver=empty(address),
        value=amount
    )

    log CreditsRetired(
        projectId=projectId,
        rangeId=rangeId,
        amount=amount,
        replayKey=replayKey
    )


@external
@view
def readProject(id: uint256) -> (
    address,
    bytes32,
    uint8,
    uint256,
    uint256,
    uint256
):
    p: Project = self.projects[id]

    return (
        p.owner,
        p.source_digest,
        p.status,
        p.quota,
        p.issued,
        p.retired
    )


@external
@view
def readRange(rangeId: uint256) -> (
    uint256,
    uint256,
    uint256,
    uint256
):
    assert self.range_exists[rangeId], "unknown range"

    return (
        self.range_project[rangeId],
        self.range_start[rangeId],
        self.range_length[rangeId],
        self.range_retired[rangeId]
    )
