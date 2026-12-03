#pragma version ^0.4.3
"""Only used as a receiver fixture in the local Week 5 workflow."""

accepts: immutable(bool)

@deploy
def __init__(should_accept: bool):
    accepts = should_accept

@external
def onERC1155Received(operator: address, sender: address, token: uint256, amount: uint256, data: Bytes[1024]) -> bytes4:
    return 0xf23a6e61 if accepts else 0x00000000

@external
def onERC1155BatchReceived(operator: address, sender: address, tokens: DynArray[uint256, 100], amounts: DynArray[uint256, 100], data: Bytes[1024]) -> bytes4:
    return 0xbc197c81 if accepts else 0x00000000
