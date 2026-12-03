"""Supplemental receiver-hook and operator coverage for the local Vyper spike."""

import vyper

from common import ROOT, Chain
from indexing import Index, verify


def run_boundaries(run):
    fixture = ROOT / "tests/fixtures/Week5Receiver.vy"
    artifact = vyper.compile_code(fixture.read_text(encoding="utf-8"), contract_path=fixture.name,
                                  output_formats=["abi", "bytecode"])
    chain = Chain(run, "T3-receiver-fixture")
    factory = chain.w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])
    chain.project(1, 100)
    chain.issue(1, 10, 20, "receiver-1")
    chain.issue(1, 11, 20, "receiver-2")
    for supports in (True, False):
        receiver = chain.send(factory.constructor(supports), chain.admin, "deploy-receiver", gas=1_000_000).contractAddress
        for method, ids, quantities in (
            ("safeTransferFrom", 10, 1), ("safeBatchTransferFrom", [10, 11], [2, 3]),
        ):
            label = f"T3-receiver-{method}-{'accept' if supports else 'reject'}"
            with run.case(label, receiver_accepts=supports) as outcome:
                before = [chain.view("balanceOf", receiver, t) for t in (10, 11)]
                holder_before = [chain.view("balanceOf", chain.holder, t) for t in (10, 11)]
                tx = chain.tx(method, (chain.holder, receiver, ids, quantities, b""), chain.holder, expected=supports)
                after = [chain.view("balanceOf", receiver, t) for t in (10, 11)]
                holder_after = [chain.view("balanceOf", chain.holder, t) for t in (10, 11)]
                moved = ([1, 0] if method == "safeTransferFrom" else [2, 3]) if supports else [0, 0]
                outcome.update(receipt_status=tx.status, log_count=len(tx.logs))
                assert len(tx.logs) == int(supports)
                assert after == [x + y for x, y in zip(before, moved, strict=True)]
                assert holder_after == [x - y for x, y in zip(holder_before, moved, strict=True)]
    with run.case("T3-operator-self-approval") as outcome:
        tx = chain.tx("setApprovalForAll", (chain.holder, True), chain.holder, expected=False)
        assert not chain.view("isApprovedForAll", chain.holder, chain.holder)
        outcome.update(receipt_status=tx.status, log_count=len(tx.logs))
    with run.case("T3-batch-shape") as outcome:
        tx = chain.tx("safeBatchTransferFrom", (chain.holder, chain.receiver, [10, 11], [1], b""),
                      chain.holder, expected=False)
        outcome.update(receipt_status=tx.status, log_count=len(tx.logs))
    index = Index(chain)
    index.sync()
    proof = verify(chain, index)
    run.write_json("canonical.json", {"checks": proof, "index": index.snapshot()})
    assert proof["exact_event_match"] and proof["supply_mismatches"] == 0
