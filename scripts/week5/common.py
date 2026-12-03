"""Local Vyper execution and append-only run capture for Week 5."""

import csv
import gzip
import hashlib
import json
import platform
import subprocess
import time
import warnings
from contextlib import contextmanager
from datetime import date, datetime, timezone
from functools import cache
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import vyper
from eth_tester import EthereumTester, PyEVMBackend
from eth_utils import event_abi_to_log_topic
from hexbytes import HexBytes
from web3 import EthereumTesterProvider, Web3
from web3.datastructures import AttributeDict

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "configs/week5_completion.json"
RESULTS = ROOT / "results/completion"
ZERO = "0x" + "0" * 40
MAX_UINT = 2**256 - 1


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def serial(value):
    if isinstance(value, bytes):
        return "0x" + bytes(value).hex()
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if hasattr(value, "items"):
        return {str(k): serial(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [serial(i) for i in value]
    return value


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def key(*parts):
    return Web3.keccak(text="/".join(map(str, parts)))


@cache
def compiled(name="CarbonTrace"):
    source = ROOT / "contracts" / f"{name}.vy"
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Instantiating events with positional arguments")
        return vyper.compile_code(source.read_text(encoding="utf-8"), contract_path=source.name,
                                  output_formats=["abi", "bytecode", "layout"])


class Run:
    def __init__(self, name, stage):
        self.path = RESULTS / name
        self.path.mkdir(parents=True, exist_ok=False)
        self.config = json.loads(CONFIG.read_text(encoding="utf-8"))
        self.label = stage
        self.cases = []
        self.receipts = (
            gzip.open(self.path / "receipts.jsonl.gz", "xt", encoding="utf-8")
            if stage == "nft10000" else (self.path / "receipts.jsonl").open("x", encoding="utf-8", buffering=1)
        )
        packages = {}
        for package in ("vyper", "web3", "eth-tester", "py-evm", "psycopg", "hypothesis"):
            try:
                packages[package] = version(package)
            except PackageNotFoundError:
                packages[package] = None
        paths = [CONFIG, ROOT / "baseline/schema.sql", *sorted((ROOT / "contracts").glob("*.vy")),
                 *sorted((ROOT / "tests/fixtures").glob("*.vy")),
                 *sorted(p for p in Path(__file__).parent.iterdir() if p.is_file())]
        self.write_json("configuration.json", {
            "started_utc": utc(), "scenario_group": stage, "configuration": self.config,
            "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "platform": platform.platform(), "processor": platform.processor(), "python": platform.python_version(),
            "packages": packages, "source_sha256": {p.relative_to(ROOT).as_posix(): digest(p) for p in paths},
        })

    def write_json(self, name, content):
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as stream:
            json.dump(serial(content), stream, indent=2, sort_keys=True)
            stream.write("\n")

    def write_csv(self, name, rows):
        if not rows:
            return
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        columns = list(dict.fromkeys(k for row in rows for k in row))
        with path.open("x", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, columns)
            writer.writeheader()
            writer.writerows(rows)

    def receipt(self, chain, operation, receipt):
        self.receipts.write(json.dumps({
            "case": self.label, "chain": chain, "operation": operation, "receipt": serial(receipt),
        }) + "\n")

    @contextmanager
    def case(self, identifier, **parameters):
        self.label = identifier
        started = time.perf_counter()
        row = {"case": identifier, **parameters}
        try:
            yield row
        except Exception as exc:
            row.update(status="failed", error=f"{type(exc).__name__}: {exc}")
            print(f"FAILED {identifier}: {exc}", flush=True)
        else:
            row["status"] = "passed"
        finally:
            row["elapsed_seconds"] = round(time.perf_counter() - started, 6)
            self.cases.append(row)

    def finish(self):
        self.receipts.close()
        self.write_csv("cases.csv", self.cases)
        files = sorted(p for p in self.path.rglob("*") if p.is_file())
        self.write_json("manifest.json", {
            "finished_utc": utc(),
            "passed": sum(c["status"] == "passed" for c in self.cases),
            "failed": sum(c["status"] != "passed" for c in self.cases),
            "files": {p.relative_to(self.path).as_posix(): {"sha256": digest(p), "bytes": p.stat().st_size}
                      for p in files},
        })


class Chain:
    def __init__(self, run, identity, name="CarbonTrace"):
        self.run = run
        self.identity = identity
        self.backend = PyEVMBackend()
        self.tester = EthereumTester(backend=self.backend)
        self.w3 = Web3(EthereumTesterProvider(self.tester))
        self.admin, self.holder, self.receiver, self.outsider, self.operator, *_ = self.w3.eth.accounts
        artifact = compiled(name)
        factory = self.w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])
        receipt = self.send(factory.constructor(), self.admin, "deploy", gas=4_000_000)
        self.contract = self.w3.eth.contract(address=receipt.contractAddress, abi=artifact["abi"])
        self.start = receipt.blockNumber
        self.layout = artifact["layout"]["storage_layout"]
        self.events = {event_abi_to_log_topic(abi): getattr(self.contract.events, abi["name"])()
                       for abi in artifact["abi"] if abi["type"] == "event"}

    def describe(self):
        return {
            "backend": type(self.backend).__name__, "fork": self.backend.chain.get_vm().fork,
            "chain_id": self.w3.eth.chain_id, "genesis": self.w3.eth.get_block(0).hash,
            "contract": self.contract.address, "deployment_block": self.start,
            "runtime_sha256": hashlib.sha256(self.w3.eth.get_code(self.contract.address)).hexdigest(),
            "block_gas_limit": self.w3.eth.get_block("latest").gasLimit,
        }

    def send(self, function, actor, operation, expected=True, **kwargs):
        tx = function.transact({"from": actor, "gas": 1_000_000, **kwargs})
        receipt = self.w3.eth.wait_for_transaction_receipt(tx)
        self.run.receipt(self.identity, operation, receipt)
        assert bool(receipt.status) == expected, f"{operation}: receipt status {receipt.status}, expected {expected}"
        if not expected:
            assert not receipt.logs, f"{operation}: rejected call emitted a log"
        return receipt

    def tx(self, method, args, actor, expected=True, **kwargs):
        return self.send(getattr(self.contract.functions, method)(*args), actor, method, expected, **kwargs)

    def view(self, method, *args):
        return getattr(self.contract.functions, method)(*args).call()

    def project(self, pid, quota, source=None):
        self.tx("registerProject", (pid, source if source is not None else key("source", pid)), self.holder)
        self.tx("approveProject", (pid, quota), self.admin)

    def issue(self, pid, token, amount, nonce):
        return self.tx("issueCredits", (pid, token, amount, key(nonce)), self.admin)

    def transfer(self, token, amount, receiver=None, sender=None):
        sender = sender or self.holder
        return self.tx("safeTransferFrom", (sender, receiver or self.receiver, token, amount, b""), sender)

    def retire(self, token, amount, nonce, holder=None):
        return self.tx("retireCredits", (token, amount, key(nonce)), holder or self.holder)

    def block(self, height):
        block = self.w3.eth.get_block(height)
        return {"number": block.number, "hash": serial(block.hash), "parent": serial(block.parentHash),
                "transactions": serial(block.transactions)}

    def logs(self, first=None, last="latest"):
        return list(self.w3.eth.get_logs({"address": self.contract.address,
                                        "fromBlock": self.start if first is None else first, "toBlock": last}))

    def get_logs_from_receipts(self):
        output = []
        for number in range(self.start, self.w3.eth.block_number + 1):
            for tx in self.w3.eth.get_block(number).transactions:
                receipt = self.w3.eth.get_transaction_receipt(tx)
                output.extend(log for log in receipt.logs if log.address == self.contract.address)
        return output

    def decode(self, log):
        return AttributeDict.recursive(self.events[HexBytes(log["topics"][0])].process_log(log))


def t_summary(values):
    import statistics

    n = len(values)
    mean = statistics.mean(values)
    sd = statistics.stdev(values) if n > 1 else None
    critical = {3: 4.3026527297, 10: 2.2621571628}.get(n)
    margin = critical * sd / n**0.5 if critical and sd is not None else None
    ranked = sorted(values)
    index = (n - 1) * .95
    lo = int(index)
    p95 = ranked[lo] + (ranked[min(lo + 1, n - 1)] - ranked[lo]) * (index - lo)
    return {"n": n, "mean": mean, "sample_sd": sd, "median": statistics.median(values),
            "min": ranked[0], "p95": p95, "max": ranked[-1],
            "ci95_low": mean - margin if margin is not None else None,
            "ci95_high": mean + margin if margin is not None else None}
