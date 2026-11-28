
#pragma version ^0.4.3

"""
CarbonTrace ERC-721-style experimental baseline.

Each token represents one nominal carbon credit (1 tCO2e).

Purpose:
- Compare individual NFT issuance, transfer and retirement
- Preserve project association and token-level traceability
- Support controlled experiments with Ape

NOT a production-ready or fully ERC-721 compliant contract.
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

ownerOf: public(HashMap[uint256, address])
projectOf: public(HashMap[uint256, uint256])

used_replay_keys: public(HashMap[bytes32, bool])

total_issued: public(uint256)
total_retired: public(uint256)


event Transfer:
    sender: indexed(address)
    receiver: indexed(address)
    tokenId: indexed(uint256)


event ProjectRegistered:
    projectId: indexed(uint256)
    owner: indexed(address)
    sourceDigest: bytes32


event ProjectApproved:
    projectId: indexed(uint256)
    quota: uint256


event CreditIssued:
    projectId: indexed(uint256)
    tokenId: indexed(uint256)
    replayKey: bytes32


event CreditRetired:
    projectId: indexed(uint256)
    tokenId: indexed(uint256)
    replayKey: bytes32


@deploy
def __init__():
    self.admin = msg.sender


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
def issueCredit(
    projectId: uint256,
    tokenId: uint256,
    replayKey: bytes32
):
    assert msg.sender == self.admin, "not issuer"
    assert self.projects[projectId].status == 2, "not approved"

    assert self.ownerOf[tokenId] == empty(address), "token exists"
    assert self.projectOf[tokenId] == 0, "token used"

    assert replayKey != empty(bytes32), "empty key"
    assert not self.used_replay_keys[replayKey], "replay"

    assert (
        self.projects[projectId].issued
        < self.projects[projectId].quota
    ), "over quota"

    owner: address = self.projects[projectId].owner

    self.ownerOf[tokenId] = owner
    self.projectOf[tokenId] = projectId
    self.used_replay_keys[replayKey] = True

    self.projects[projectId].issued += 1
    self.total_issued += 1

    log Transfer(
        sender=empty(address),
        receiver=owner,
        tokenId=tokenId
    )

    log CreditIssued(
        projectId=projectId,
        tokenId=tokenId,
        replayKey=replayKey
    )


@external
def transferFrom(
    sender: address,
    receiver: address,
    tokenId: uint256
):
    assert sender == msg.sender, "not token owner"
    assert receiver != empty(address), "zero recipient"
    assert self.ownerOf[tokenId] == sender, "wrong owner"

    self.ownerOf[tokenId] = receiver

    log Transfer(
        sender=sender,
        receiver=receiver,
        tokenId=tokenId
    )


@external
def retireCredit(
    tokenId: uint256,
    replayKey: bytes32
):
    owner: address = self.ownerOf[tokenId]

    assert owner != empty(address), "unknown or retired"
    assert owner == msg.sender, "not token owner"

    assert replayKey != empty(bytes32), "empty key"
    assert not self.used_replay_keys[replayKey], "replay"

    projectId: uint256 = self.projectOf[tokenId]

    self.used_replay_keys[replayKey] = True
    self.ownerOf[tokenId] = empty(address)

    self.projects[projectId].retired += 1
    self.total_retired += 1

    log Transfer(
        sender=owner,
        receiver=empty(address),
        tokenId=tokenId
    )

    log CreditRetired(
        projectId=projectId,
        tokenId=tokenId,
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
