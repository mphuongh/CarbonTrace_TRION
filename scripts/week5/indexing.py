"""Block-hash-aware index and controlled local reorganization evidence."""

import json
import random
from collections import Counter, defaultdict

from eth_tester.exceptions import TransactionNotFound
from web3.exceptions import TransactionNotFound as Web3TransactionNotFound

from common import ZERO, Chain, serial


def identity(chain, log):
    return (chain.w3.eth.chain_id, serial(log["transactionHash"]), log["logIndex"])


class Index:
    def __init__(self, chain, saved=None):
        self.chain = chain
        self.blocks = saved["blocks"] if saved else []
        self.logs = saved["logs"] if saved else []

    def snapshot(self):
        return {"chain": self.chain.describe(), "blocks": self.blocks, "logs": self.logs}

    def sync(self, incoming=None, replay=False):
        chain = self.chain
        head = chain.w3.eth.block_number
        while self.blocks:
            last = self.blocks[-1]
            if last["number"] <= head and chain.block(last["number"])["hash"] == last["hash"]:
                break
            self.blocks.pop()
        cursor = self.blocks[-1]["number"] if self.blocks else chain.start - 1
        orphans = [log for log in self.logs if log["blockNumber"] > cursor]
        known = {identity(chain, log): log for log in self.logs if log["blockNumber"] <= cursor}
        self.blocks.extend(chain.block(n) for n in range(cursor + 1, head + 1))
        block_hashes = {b["number"]: b["hash"] for b in self.blocks}
        expected_parent = chain.block(chain.start - 1)["hash"]
        for block in self.blocks:
            assert block["parent"] == expected_parent, "canonical index has broken parent linkage"
            expected_parent = block["hash"]
        first = chain.start if replay else cursor + 1
        if incoming is None:
            incoming = chain.logs(first, head) if first <= head else []
        for log in map(serial, incoming):
            if block_hashes.get(log["blockNumber"]) == log["blockHash"]:
                k = identity(chain, log)
                assert k not in known or log == known[k], "conflicting payload under one event identity"
                known[k] = log
        self.logs = sorted(known.values(), key=lambda log: (log["blockNumber"], log["transactionIndex"], log["logIndex"]))
        return cursor, orphans


def ledger(chain, logs):
    amounts = defaultdict(Counter)
    balances = defaultdict(Counter)
    project_ids = {}
    for log in logs:
        event = chain.decode(log)
        args = event.args
        if event.event in ("CreditsIssued", "CreditsRetired"):
            token = args.tokenId
            project_ids[token] = args.projectId
            amounts[token]["issued" if event.event == "CreditsIssued" else "retired"] += args.amount
        if event.event == "TransferSingle":
            movements = [(args.id, args.value)]
        elif event.event == "TransferBatch":
            movements = zip(args.ids, args.values, strict=True)
        else:
            continue
        for token, quantity in movements:
            if args.fromAddress != ZERO:
                balances[token][args.fromAddress] -= quantity
                assert balances[token][args.fromAddress] >= 0, "negative reconstructed balance"
            if args.to != ZERO:
                balances[token][args.to] += quantity
    return amounts, balances, project_ids


def verify(chain, index, extra_logs=()):
    source = {identity(chain, log): serial(log) for log in chain.get_logs_from_receipts()}
    full_query = {identity(chain, log): serial(log) for log in chain.logs()}
    indexed = {identity(chain, log): log for log in index.logs}
    assert source == full_query, "block receipts disagree with full-range log query"

    counts, balances, _ = ledger(chain, index.logs)
    _, all_holders, _ = ledger(chain, list(source.values()))
    for log in extra_logs:
        event = chain.decode(log)
        if event.event == "TransferSingle":
            for holder in (event.args.fromAddress, event.args.to):
                if holder != ZERO:
                    all_holders[event.args.id].setdefault(holder, 0)
        elif event.event == "TransferBatch":
            for token in event.args.ids:
                for holder in (event.args.fromAddress, event.args.to):
                    if holder != ZERO:
                        all_holders[token].setdefault(holder, 0)

    checks = []
    for token in sorted(set(all_holders) | set(counts) | set(balances)):
        expected = counts[token]["issued"] - counts[token]["retired"]
        supply = chain.view("token_supply", token)
        holders = {holder: {"indexed": balances[token][holder], "actual": chain.view("balanceOf", holder, token)}
                   for holder in sorted(set(all_holders[token]) | set(balances[token]))}
        holder_sum = sum(pair["indexed"] for pair in holders.values())
        actual_holder_sum = sum(pair["actual"] for pair in holders.values())
        checks.append({
            "token": token, "event_issued": counts[token]["issued"], "event_retired": counts[token]["retired"],
            "indexed_holder_sum": holder_sum, "chain_holder_sum": actual_holder_sum, "token_supply": supply,
            "holder_checks": holders, "matches": expected == holder_sum == actual_holder_sum == supply
            and all(pair["indexed"] == pair["actual"] for pair in holders.values()),
        })
    return {
        "canonical_logs": len(source), "indexed_logs": len(index.logs),
        "missing": [list(k) for k in sorted(source.keys() - indexed.keys())],
        "extra": [list(k) for k in sorted(indexed.keys() - source.keys())],
        "exact_event_match": source == indexed and len(index.logs) == len(indexed),
        "supply_checks": checks, "supply_mismatches": sum(not c["matches"] for c in checks),
    }


def seed_chain(run, name):
    chain = Chain(run, name)
    chain.project(1, 100)
    chain.issue(1, 101, 40, "shared-1")
    chain.issue(1, 102, 10, "shared-2")
    chain.tx("safeBatchTransferFrom", (chain.holder, chain.receiver, [101, 102], [7, 4], b""), chain.holder)
    return chain


def reorg(run):
    for number in range(1, run.config["reorg_repetitions"] + 1):
        label = f"T2-03-{number}"
        with run.case(label, replacement_depth=2) as outcome:
            chain = seed_chain(run, label)
            ancestor = chain.w3.eth.block_number
            saved = chain.tester.take_snapshot()
            chain.issue(1, 103, 8 + number, f"old-issue-{number}")
            old_retirement = chain.retire(101, 3, f"old-retire-{number}", chain.receiver)
            before = Index(chain)
            before.sync()
            before_check = verify(chain, before)
            run.write_json(f"{label}/original.json", before.snapshot())
            assert before_check["exact_event_match"] and before_check["supply_mismatches"] == 0

            chain.tester.revert_to_snapshot(saved)
            assert chain.w3.eth.block_number == ancestor
            chain.issue(1, 104, 5 + number, f"new-issue-{number}")
            chain.retire(102, 2, f"new-retire-{number}", chain.receiver)
            assert chain.w3.eth.block_number == ancestor + run.config["reorg_depth"]
            old_blocks = before.blocks[-2:]
            replacement = [chain.block(b["number"]) for b in old_blocks]
            assert all(old["hash"] != new["hash"] for old, new in zip(old_blocks, replacement, strict=True))
            try:
                chain.w3.eth.get_transaction_receipt(old_retirement.transactionHash)
            except (TransactionNotFound, Web3TransactionNotFound):
                orphan_receipt_absent = True
            else:
                orphan_receipt_absent = False

            after = Index(chain, json.loads((run.path / label / "original.json").read_text(encoding="utf-8")))
            common_ancestor, orphans = after.sync()
            checked = verify(chain, after, orphans)
            run.write_json(f"{label}/recovered.json", after.snapshot())
            run.write_json(f"{label}/checks.json", {
                "common_ancestor": common_ancestor, "old_blocks": old_blocks, "replacement": replacement,
                "orphan_logs": orphans, "orphan_receipt_absent": orphan_receipt_absent,
                "canonical_checks": checked, "original_checks": before_check,
            })
            kept_orphans = {identity(chain, log) for log in after.logs} & {identity(chain, log) for log in orphans}
            outcome.update(canonical_logs=checked["canonical_logs"], indexed_logs=checked["indexed_logs"],
                           removed_orphan_logs=len(orphans), retained_orphan_logs=len(kept_orphans),
                           supply_mismatches=checked["supply_mismatches"])
            assert common_ancestor == ancestor and len(orphans) == 4 and not kept_orphans
            assert orphan_receipt_absent and checked["exact_event_match"] and checked["supply_mismatches"] == 0


def restart_and_gap(run):
    for number in range(1, run.config["restart_repetitions"] + 1):
        for condition in ("original", "shuffled", "duplicated"):
            label = f"T2-01-{number}-{condition}"
            with run.case(label, condition=condition) as outcome:
                chain = seed_chain(run, label)
                chain.retire(101, 2, f"retire-{number}")
                first = Index(chain)
                first.sync()
                run.write_json(f"{label}/stored.json", first.snapshot())
                last = chain.w3.eth.block_number
                pages = [chain.logs(n, min(n + 1, last)) for n in range(chain.start, last + 1, 2)]
                if condition == "shuffled":
                    random.Random(run.config["seed"] + number).shuffle(pages)
                elif condition == "duplicated":
                    pages += pages
                restarted = Index(chain, json.loads((run.path / label / "stored.json").read_text(encoding="utf-8")))
                restarted.sync((log for page in pages for log in page), replay=True)
                checked = verify(chain, restarted)
                run.write_json(f"{label}/restarted.json", {
                    "page_keys": [[identity(chain, log) for log in page] for page in pages],
                    "index": restarted.snapshot(), "verification": checked,
                })
                outcome.update(canonical_logs=checked["canonical_logs"], indexed_logs=checked["indexed_logs"],
                               input_logs=sum(map(len, pages)), supply_mismatches=checked["supply_mismatches"])
                assert checked["exact_event_match"] and checked["supply_mismatches"] == 0

    label = "T4-06-omitted-page"
    with run.case(label) as outcome:
        chain = seed_chain(run, label)
        before_retire = chain.w3.eth.block_number
        chain.retire(101, 4, "gap-retirement")
        missing = Index(chain)
        missing.sync(chain.logs(chain.start, before_retire))
        before = verify(chain, missing)
        recovered = Index(chain)
        recovered.sync()
        after = verify(chain, recovered)
        outcome.update(missing_before=len(before["missing"]), missing_after=len(after["missing"]),
                       supply_mismatches_after=after["supply_mismatches"])
        run.write_json(f"{label}/checks.json", {"before": before, "after": after, "index": recovered.snapshot()})
        assert len(before["missing"]) == 2 and before["supply_mismatches"] == 1
        assert after["exact_event_match"] and after["supply_mismatches"] == 0
