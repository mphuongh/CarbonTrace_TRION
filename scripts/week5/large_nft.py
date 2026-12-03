"""Measured 10,000-credit lifecycle plus matched local Anvil comparators."""

import os
import socket
import statistics
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

import requests
from web3 import HTTPProvider, Web3

from common import ROOT, ZERO, compiled, digest, serial

DESIGNS = {"ERC1155": "CarbonTrace", "ERC721": "CarbonTrace721", "ERC20_RANGE": "CarbonTrace20"}
OPERATIONS = ("issue", "transfer", "retire")
BLOCK_LIMIT = 30_029_122
WAVE = 100


class RPC:
    def __init__(self, url):
        self.url = url
        self.session = requests.Session()
        self.session.trust_env = False

    def batch(self, method, calls):
        request = [{"jsonrpc": "2.0", "id": i, "method": method, "params": params}
                   for i, params in enumerate(calls)]
        response = self.session.post(self.url, json=request, timeout=45)
        response.raise_for_status()
        body = response.json()
        assert isinstance(body, list), f"Unexpected local RPC response: {body}"
        assert len(body) == len(request)
        entries = {entry["id"]: entry for entry in body}
        return [entries[i] for i in range(len(request))]

    def one(self, method, *params):
        entry, = self.batch(method, [params])
        if "error" in entry:
            raise RuntimeError(f"{method}: {entry['error']}")
        return entry["result"]


@contextmanager
def local_anvil(run):
    executable = Path(os.environ["WEEK5_ANVIL"]).resolve()
    if ROOT not in executable.parents:
        raise RuntimeError("Use the verified workspace-local Anvil executable.")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    process = subprocess.Popen(
        [str(executable), "--host", "127.0.0.1", "--port", str(port), "--hardfork", "prague",
         "--chain-id", "31337", "--gas-limit", str(BLOCK_LIMIT), "--max-transactions", str(WAVE)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags,
    )
    url = f"http://127.0.0.1:{port}"
    rpc = RPC(url)
    try:
        for _ in range(60):
            assert process.poll() is None, "Anvil exited during startup"
            try:
                client_version = rpc.one("web3_clientVersion")
            except requests.ConnectionError:
                time.sleep(.15)
            else:
                break
        else:
            raise RuntimeError("Anvil loopback endpoint did not become ready.")
        assert "anvil" in client_version.lower()
        run.write_json("environment.json", {
            "version": subprocess.check_output([str(executable), "--version"], text=True),
            "binary_sha256": digest(executable), "client_version": client_version, "chain_id": 31337,
            "fork": "prague", "block_gas_limit": BLOCK_LIMIT, "transactions_per_wave": WAVE,
            "network": "isolated untethered loopback, no remote fork",
        })
        yield rpc, Web3(HTTPProvider(url, request_kwargs={"timeout": 30}, session=rpc.session))
    finally:
        rpc.session.close()
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=20)


def deploy(run, w3, design, n, label):
    admin, holder, receiver, *_ = w3.eth.accounts
    artifact = compiled(DESIGNS[design])
    factory = w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])
    tx = factory.constructor().transact({"from": admin, "gas": 4_000_000})
    deployed = w3.eth.wait_for_transaction_receipt(tx)
    run.receipt(label, "deploy", deployed)
    assert deployed.status == 1
    contract = w3.eth.contract(address=deployed.contractAddress, abi=artifact["abi"])
    for method, args, actor in (
        ("registerProject", (1, w3.keccak(text=f"benchmark-project:{design}:{n}")), holder),
        ("approveProject", (1, n), admin),
    ):
        tx = getattr(contract.functions, method)(*args).transact({"from": actor, "gas": 400_000})
        receipt = w3.eth.wait_for_transaction_receipt(tx)
        run.receipt(label, method, receipt)
        assert receipt.status == 1
    return contract, (admin, holder, receiver)


def operation_arguments(w3, design, n, operation, index, actors):
    admin, holder, receiver = actors
    replay = w3.keccak(text=f"carbontrace-benchmark:{design}:{n}:{operation}:{index}")
    if design == "ERC721":
        token = 1001 + index
        return {
            "issue": ("issueCredit", (1, token, replay), admin),
            "transfer": ("transferFrom", (holder, receiver, token), holder),
            "retire": ("retireCredit", (token, replay), receiver),
        }[operation]
    if design == "ERC1155":
        return {
            "issue": ("issueCredits", (1, 1001, n, replay), admin),
            "transfer": ("safeTransferFrom", (holder, receiver, 1001, n, b""), holder),
            "retire": ("retireCredits", (1001, n, replay), receiver),
        }[operation]
    return {
        "issue": ("issueRange", (1, 101, n, replay), admin),
        "transfer": ("transferRange", (receiver, 101, n), holder),
        "retire": ("retireRange", (101, n, replay), receiver),
    }[operation]


def verify_nft_state(rpc, contract, tokens, owner, check_project):
    for method, expectation in [("ownerOf", int(owner, 16)), *([("projectOf", 1)] if check_project else [])]:
        calls = [[{"to": contract.address, "data": contract.encode_abi(method, args=[token])}, "latest"]
                 for token in tokens]
        entries = rpc.batch("eth_call", calls)
        assert all("result" in e and int(e["result"], 16) == expectation for e in entries)


def measure(run, rpc, w3, design, n, operation, contract, actors, label, transactions, blocks):
    count = n if design == "ERC721" else 1
    actor = actors[OPERATIONS.index(operation)]
    next_nonce = w3.eth.get_transaction_count(actor)
    caller_gas_limit = 200_000 if design == "ERC721" else 600_000
    cumulative = []
    for start in range(0, count, WAVE):
        stop = min(start + WAVE, count)
        submissions = []
        for index in range(start, stop):
            method, args, sender = operation_arguments(w3, design, n, operation, index, actors)
            assert sender == actor
            submissions.append([{
                "from": actor, "to": contract.address, "data": contract.encode_abi(method, args=args),
                "gas": hex(caller_gas_limit), "nonce": hex(next_nonce + index),
            }])
        entries = rpc.batch("eth_sendTransaction", submissions)
        for index, entry in enumerate(entries, start):
            if "error" in entry:
                transactions.append({"design": design, "credits": n, "operation": operation,
                                     "operation_index": index, "rpc_error": str(entry["error"])})
        assert all("result" in e for e in entries), "A local transaction submission failed"
        hashes = [entry["result"] for entry in entries]
        rpc.one("evm_mine")
        receipts = rpc.batch("eth_getTransactionReceipt", [[tx] for tx in hashes])
        block = w3.eth.get_block("latest")
        gas_for_block = []
        for index, entry in enumerate(receipts, start):
            receipt = entry.get("result")
            assert receipt is not None, f"transaction {hashes[index-start]} has no mined receipt"
            run.receipt(label, operation, receipt)
            gas_used = int(receipt["gasUsed"], 16)
            row = {
                "design": design, "credits": n, "operation": operation, "operation_index": index,
                "gas_used": gas_used, "transaction_hash": receipt["transactionHash"],
                "block_number": int(receipt["blockNumber"], 16), "block_hash": receipt["blockHash"],
                "receipt_status": int(receipt["status"], 16),
            }
            transactions.append(row)
            assert row["receipt_status"] == 1 and row["block_number"] == block.number
            assert row["block_hash"] == serial(block.hash)
            gas_for_block.append(gas_used)
        assert sum(gas_for_block) == block.gasUsed and block.gasUsed <= block.gasLimit == BLOCK_LIMIT
        blocks.append({"design": design, "credits": n, "operation": operation, "height": block.number,
                       "hash": serial(block.hash), "tx_count": stop-start, "gas_used": block.gasUsed,
                       "gas_limit": block.gasLimit})
        cumulative.extend(gas_for_block)
        if design == "ERC721":
            owner = {"issue": actors[1], "transfer": actors[2], "retire": ZERO}[operation]
            verify_nft_state(rpc, contract, range(1001 + start, 1001 + stop), owner, operation == "retire")
    return cumulative


def run_large_nft(run):
    records, transactions, blocks = [], [], []
    try:
        with local_anvil(run) as (rpc, w3):
            for n in (1, 100, 10000):
                for design in DESIGNS:
                    label = f"T5-lifecycle-{design}-{n}"
                    with run.case(label, design=design, credits=n) as outcome:
                        contract, actors = deploy(run, w3, design, n, label)
                        rpc.one("evm_setAutomine", False)
                        try:
                            for operation in OPERATIONS:
                                gas = measure(run, rpc, w3, design, n, operation, contract, actors, label,
                                              transactions, blocks)
                                records.append({
                                    "design": design, "credits": n, "operation": operation, "lifecycles": 1,
                                    "transactions": len(gas), "total_gas": sum(gas), "per_credit": sum(gas)/n,
                                    "median_per_transaction": statistics.median(gas),
                                    "mean_per_transaction": statistics.mean(gas),
                                    "sample_sd_per_transaction": statistics.stdev(gas) if len(gas) > 1 else "",
                                    "max_transaction_gas": max(gas), "status": "measured",
                                })
                        finally:
                            rpc.one("evm_setAutomine", True)
                        assert tuple(contract.functions.readProject(1).call()[4:]) == (n, n)
                        if design == "ERC1155":
                            assert contract.functions.token_supply(1001).call() == 0
                        elif design == "ERC20_RANGE":
                            assert contract.functions.totalSupply().call() == 0
                        else:
                            assert contract.functions.total_issued().call() == contract.functions.total_retired().call() == n
                        outcome["verified_lifecycle"] = True
                        print(f"{label}: verified", flush=True)
    finally:
        run.write_csv("lifecycle_operations.csv", records)
        run.write_csv("transactions.csv", transactions)
        run.write_csv("blocks.csv", blocks)
