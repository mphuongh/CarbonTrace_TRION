#pragma version ^0.4.3
# ABLATION RESEARCH ONLY. DO NOT DEPLOY TO PUBLIC NETWORKS.
"""Educational ERC-1155-style lifecycle; NOT an audited production registry.
Full EIP-1155 conformance and snekmate replacement require feasibility review.
"""

interface IERC1155Receiver:
    def onERC1155Received(operator: address, sender: address, id: uint256, amount: uint256, data: Bytes[1024]) -> bytes4: nonpayable
    def onERC1155BatchReceived(operator: address, sender: address, ids: DynArray[uint256, 100], values: DynArray[uint256, 100], data: Bytes[1024]) -> bytes4: nonpayable

struct Project:
    owner: address
    source_digest: bytes32
    status: uint8  # 0 absent, 1 pending, 2 approved/active
    quota: uint256
    issued: uint256
    retired: uint256

admin: public(address)
is_verifier: public(HashMap[address, bool])
is_issuer: public(HashMap[address, bool])
projects: HashMap[uint256, Project]
batch_project: public(HashMap[uint256, uint256])
batch_assigned: public(HashMap[uint256, bool])
token_supply: public(HashMap[uint256, uint256])
balanceOf: public(HashMap[address, HashMap[uint256, uint256]])
isApprovedForAll: public(HashMap[address, HashMap[address, bool]])
used_replay_keys: public(HashMap[bytes32, bool])

ERC1155_SINGLE_ACCEPT: constant(bytes4) = 0xf23a6e61
ERC1155_BATCH_ACCEPT: constant(bytes4) = 0xbc197c81


event ProjectRegistered:
    projectId: indexed(uint256)
    owner: indexed(address)
    sourceDigest: bytes32

event ProjectApproved:
    projectId: indexed(uint256)
    verifier: indexed(address)
    approvedQuota: uint256

event CreditsIssued:
    projectId: indexed(uint256)
    tokenId: indexed(uint256)
    amount: uint256
    replayKey: bytes32

event CreditsRetired:
    projectId: indexed(uint256)
    tokenId: indexed(uint256)
    amount: uint256
    replayKey: bytes32

event TransferSingle:
    operator: indexed(address)
    fromAddress: indexed(address)
    to: indexed(address)
    id: uint256
    value: uint256

event TransferBatch:
    operator: indexed(address)
    fromAddress: indexed(address)
    to: indexed(address)
    ids: DynArray[uint256, 100]
    values: DynArray[uint256, 100]

event ApprovalForAll:
    account: indexed(address)
    operator: indexed(address)
    approved: bool

event RoleUpdated:
    account: indexed(address)
    role: uint8  # 1 issuer, 2 verifier
    enabled: bool

@deploy
def __init__():
    self.admin = msg.sender
    self.is_verifier[msg.sender] = True
    self.is_issuer[msg.sender] = True

@external
def setIssuer(who: address, enabled: bool):
    assert msg.sender == self.admin, "not admin"
    assert who != empty(address), "zero account"
    self.is_issuer[who] = enabled
    log RoleUpdated(who, 1, enabled)

@external
def setVerifier(who: address, enabled: bool):
    assert msg.sender == self.admin, "not admin"
    assert who != empty(address), "zero account"
    self.is_verifier[who] = enabled
    log RoleUpdated(who, 2, enabled)

@external
def registerProject(id: uint256, digest: bytes32):
    assert id > 0, "invalid id"
    assert self.projects[id].status == 0, "duplicate project"
    assert digest != empty(bytes32), "empty digest"
    self.projects[id].owner = msg.sender
    self.projects[id].source_digest = digest
    self.projects[id].status = 1
    log ProjectRegistered(id, msg.sender, digest)

@external
def approveProject(id: uint256, quota: uint256):
    assert self.is_verifier[msg.sender], "not verifier"
    assert self.projects[id].status == 1, "not pending"
    assert quota > 0, "zero quota"
    self.projects[id].quota = quota
    self.projects[id].status = 2
    log ProjectApproved(id, msg.sender, quota)

@external
def issueCredits(id: uint256, tokenId: uint256, amount: uint256, replayKey: bytes32):
    assert self.is_issuer[msg.sender], "not issuer"
    assert self.projects[id].status == 2, "not approved"
    assert amount > 0, "zero amount"
    assert replayKey != empty(bytes32) and not self.used_replay_keys[replayKey], "replay"
    assert self.projects[id].issued + amount <= self.projects[id].quota, "over quota"
    if self.batch_assigned[tokenId]:
        pass  # ABLATION ONLY: project binding check disabled
    else:
        self.batch_project[tokenId] = id
        self.batch_assigned[tokenId] = True
    # The assigned source replay account is the project owner (EOA in the demo).
    owner: address = self.projects[id].owner
    assert not owner.is_contract, "owner receiver unsupported in demo"
    self.used_replay_keys[replayKey] = True
    self.projects[id].issued += amount
    self.balanceOf[owner][tokenId] += amount
    self.token_supply[tokenId] += amount
    log TransferSingle(msg.sender, empty(address), owner, tokenId, amount)
    log CreditsIssued(id, tokenId, amount, replayKey)

@external
def retireCredits(tokenId: uint256, amount: uint256, replayKey: bytes32):
    assert self.batch_assigned[tokenId], "unknown batch"
    assert amount > 0, "zero amount"
    assert replayKey != empty(bytes32) and not self.used_replay_keys[replayKey], "replay"
    assert self.balanceOf[msg.sender][tokenId] >= amount, "insufficient balance"
    id: uint256 = self.batch_project[tokenId]
    self.used_replay_keys[replayKey] = True
    self.balanceOf[msg.sender][tokenId] -= amount
    self.token_supply[tokenId] -= amount
    self.projects[id].retired += amount
    log TransferSingle(msg.sender, msg.sender, empty(address), tokenId, amount)
    log CreditsRetired(id, tokenId, amount, replayKey)

@external
def setApprovalForAll(operator: address, approved: bool):
    assert operator != msg.sender, "self approval"
    self.isApprovedForAll[msg.sender][operator] = approved
    log ApprovalForAll(msg.sender, operator, approved)

@external
@nonreentrant
def safeTransferFrom(sender: address, receiver: address, tokenId: uint256, amount: uint256, data: Bytes[1024]):
    assert sender == msg.sender or self.isApprovedForAll[sender][msg.sender], "not approved operator"
    assert receiver != empty(address), "zero recipient"
    assert self.balanceOf[sender][tokenId] >= amount, "insufficient balance"
    self.balanceOf[sender][tokenId] -= amount
    self.balanceOf[receiver][tokenId] += amount
    log TransferSingle(msg.sender, sender, receiver, tokenId, amount)
    if receiver.is_contract:
        result: bytes4 = extcall IERC1155Receiver(receiver).onERC1155Received(msg.sender, sender, tokenId, amount, data)
        assert result == ERC1155_SINGLE_ACCEPT, "receiver rejected"

@external
@nonreentrant
def safeBatchTransferFrom(sender: address, receiver: address, ids: DynArray[uint256, 100], amounts: DynArray[uint256, 100], data: Bytes[1024]):
    assert sender == msg.sender or self.isApprovedForAll[sender][msg.sender], "not approved operator"
    assert receiver != empty(address), "zero recipient"
    assert len(ids) == len(amounts) and len(ids) > 0, "bad array lengths"
    for i: uint256 in range(len(ids), bound=100):
        assert self.balanceOf[sender][ids[i]] >= amounts[i], "insufficient balance"
        self.balanceOf[sender][ids[i]] -= amounts[i]
        self.balanceOf[receiver][ids[i]] += amounts[i]
    log TransferBatch(msg.sender, sender, receiver, ids, amounts)
    if receiver.is_contract:
        result: bytes4 = extcall IERC1155Receiver(receiver).onERC1155BatchReceived(msg.sender, sender, ids, amounts, data)
        assert result == ERC1155_BATCH_ACCEPT, "receiver rejected"

@external
@view
def balanceOfBatch(owners: DynArray[address, 100], ids: DynArray[uint256, 100]) -> DynArray[uint256, 100]:
    assert len(owners) == len(ids), "batch length mismatch"
    out: DynArray[uint256, 100] = []
    for i: uint256 in range(len(owners), bound=100):
        out.append(self.balanceOf[owners[i]][ids[i]])
    return out

@external
@view
def readProject(id: uint256) -> (address, bytes32, uint8, uint256, uint256, uint256):
    p: Project = self.projects[id]
    return p.owner, p.source_digest, p.status, p.quota, p.issued, p.retired

@external
@view
def supportsInterface(interfaceId: bytes4) -> bool:
    return interfaceId == 0x01ffc9a7 or interfaceId == 0xd9b67a26
