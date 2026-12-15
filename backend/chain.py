"""Local Anvil EVM integration, Vyper compilation, deployment, demo seeding, and event indexing."""

import json
import time
import warnings
from typing import Any

import vyper
from eth_utils import to_checksum_address
from web3 import Web3
from web3.exceptions import ContractLogicError, Web3Exception
from web3.logs import DISCARD

from backend.config import (
    ACCOUNT_BY_ADDRESS,
    ACCOUNT_BY_ID,
    ANVIL_RPC_URL,
    CHAIN_ID,
    COMPILED_CACHE_FILE,
    CONTRACTS_DIR,
    DEPLOYMENT_FILE,
    public_accounts,
)

ZERO_ADDRESS = "0x" + "0" * 40

PROJECT_METADATA: dict[int, dict[str, str]] = {
    101: {
        "name": "Amazon Basin Reforestation",
        "registry": "ACR",
        "country": "Brazil",
        "methodology": "ARR-VM0047",
    },
    102: {
        "name": "Mekong Delta Mangrove Restoration",
        "registry": "VCS",
        "country": "Vietnam",
        "methodology": "AR-AM0014",
    },
    103: {
        "name": "Central Highlands Solar Microgrid",
        "registry": "GS",
        "country": "Vietnam",
        "methodology": "AMS-I.D",
    },
}

EVENT_NAMES = [
    "ProjectRegistered",
    "ProjectApproved",
    "CreditsIssued",
    "TransferSingle",
    "TransferBatch",
    "CreditsRetired",
    "ApprovalForAll",
    "RoleUpdated",
]


def compile_carbontrace() -> dict[str, Any]:
    """Compile contracts/CarbonTrace.vy with Vyper 0.4.3, caching ABI and bytecode."""
    source_path = CONTRACTS_DIR / "CarbonTrace.vy"
    source_code = source_path.read_text(encoding="utf-8")

    if COMPILED_CACHE_FILE.exists():
        cached = json.loads(COMPILED_CACHE_FILE.read_text(encoding="utf-8"))
        if cached.get("source_len") == len(source_code):
            return cached

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Instantiating events with positional arguments")
        compiled = vyper.compile_code(
            source_code,
            contract_path=source_path.name,
            output_formats=["abi", "bytecode"],
        )

    payload = {
        "contract_name": "CarbonTrace",
        "vyper_version": "0.4.3",
        "source_len": len(source_code),
        "abi": compiled["abi"],
        "bytecode": compiled["bytecode"],
    }
    COMPILED_CACHE_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def _to_json_safe(val: Any) -> Any:
    if isinstance(val, bytes):
        return "0x" + val.hex()
    if isinstance(val, dict):
        return {str(k): _to_json_safe(v) for k, v in val.items()}
    if isinstance(val, (list, tuple)):
        return [_to_json_safe(x) for x in val]
    return val


def _extract_revert_reason(exc: Exception) -> str:
    msg = str(exc)
    if "execution reverted:" in msg:
        reason = msg.split("execution reverted:", 1)[1].strip()
        if reason.startswith("(") or "'" in reason:
            # Strip trailing raw ABI hex tuple if present, e.g. "('execution reverted: not issuer', '0x08c379a0...')"
            reason = reason.split("', '0x", 1)[0].strip("() '\"")
        return reason
    if "revert" in msg.lower():
        return msg
    return msg


class ChainService:
    """Manages connection and transactions with the CarbonTrace Vyper contract on Anvil."""

    def __init__(self, rpc_url: str = ANVIL_RPC_URL) -> None:
        self.rpc_url = rpc_url
        self.w3 = Web3(Web3.HTTPProvider(rpc_url, request_kwargs={"timeout": 10}))
        self.compiled = compile_carbontrace()

    def is_connected(self) -> bool:
        try:
            return self.w3.is_connected()
        except Exception:
            return False

    def _load_deployment(self) -> dict[str, Any] | None:
        if not DEPLOYMENT_FILE.exists():
            return None
        data = json.loads(DEPLOYMENT_FILE.read_text(encoding="utf-8"))
        addr = data.get("contract_address")
        if not addr or not self.is_connected():
            return data
        code = self.w3.eth.get_code(to_checksum_address(addr))
        if len(code) == 0:
            return None
        return data

    def ensure_deployed(self) -> dict[str, Any]:
        """Return active deployment state, or deploy & seed if Anvil is fresh."""
        existing = self._load_deployment()
        if existing is not None:
            return existing
        return self.deploy_and_seed(reset_anvil=False)

    def _contract(self, address: str):
        return self.w3.eth.contract(
            address=to_checksum_address(address),
            abi=self.compiled["abi"],
        )

    def _send_tx(
        self,
        contract_fn: Any,
        actor_id: str,
        allow_revert: bool = False,
    ) -> dict[str, Any]:
        account = ACCOUNT_BY_ID.get(actor_id)
        if not account:
            raise ValueError(f"Unknown demo account id: {actor_id}")

        sender = to_checksum_address(account["address"])
        revert_reason: str | None = None

        try:
            estimated_gas = contract_fn.estimate_gas({"from": sender})
            gas_limit = int(estimated_gas * 1.25) + 25_000
        except ContractLogicError as exc:
            revert_reason = _extract_revert_reason(exc)
            if not allow_revert:
                raise ValueError(revert_reason) from exc
            gas_limit = 300_000
        except Web3Exception as exc:
            revert_reason = _extract_revert_reason(exc)
            if not allow_revert:
                raise ValueError(revert_reason) from exc
            gas_limit = 300_000

        nonce = self.w3.eth.get_transaction_count(sender, "pending")
        tx = contract_fn.build_transaction(
            {
                "from": sender,
                "nonce": nonce,
                "gas": gas_limit,
                "gasPrice": self.w3.eth.gas_price,
                "chainId": self.w3.eth.chain_id,
            }
        )
        signed = self.w3.eth.account.sign_transaction(tx, account["private_key"])
        tx_hash = self.w3.eth.send_raw_transaction(signed.raw_transaction)
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)

        contract = self._contract(receipt["to"])
        decoded_events = []
        for ev_name in EVENT_NAMES:
            ev_cls = getattr(contract.events, ev_name)
            logs = ev_cls().process_receipt(receipt, errors=DISCARD)
            for log in logs:
                decoded_events.append(
                    {
                        "event": log["event"],
                        "log_index": log["logIndex"],
                        "args": _to_json_safe(dict(log["args"])),
                    }
                )

        success = receipt["status"] == 1
        return {
            "success": success,
            "tx_hash": receipt["transactionHash"].hex()
            if hasattr(receipt["transactionHash"], "hex")
            else str(receipt["transactionHash"]),
            "block_number": receipt["blockNumber"],
            "gas_used": receipt["gasUsed"],
            "actor_id": actor_id,
            "actor_address": sender,
            "actor_label": account["label"],
            "events": decoded_events,
            "error": revert_reason if not success else None,
        }

    def deploy_and_seed(self, reset_anvil: bool = True) -> dict[str, Any]:
        """Optionally reset Anvil, deploy CarbonTrace.vy, set roles, and seed demo projects."""
        if not self.is_connected():
            raise RuntimeError(f"Cannot connect to Anvil RPC at {self.rpc_url}")

        if reset_anvil:
            try:
                self.w3.provider.make_request("anvil_reset", [])
            except Exception:
                pass

        admin = ACCOUNT_BY_ID["admin"]
        admin_addr = to_checksum_address(admin["address"])

        factory = self.w3.eth.contract(
            abi=self.compiled["abi"],
            bytecode=self.compiled["bytecode"],
        )
        nonce = self.w3.eth.get_transaction_count(admin_addr)
        deploy_tx = factory.constructor().build_transaction(
            {
                "from": admin_addr,
                "nonce": nonce,
                "gas": 3_000_000,
                "gasPrice": self.w3.eth.gas_price,
                "chainId": self.w3.eth.chain_id,
            }
        )
        signed_deploy = self.w3.eth.account.sign_transaction(deploy_tx, admin["private_key"])
        deploy_hash = self.w3.eth.send_raw_transaction(signed_deploy.raw_transaction)
        deploy_receipt = self.w3.eth.wait_for_transaction_receipt(deploy_hash)
        contract_address = to_checksum_address(deploy_receipt["contractAddress"])
        deploy_block = deploy_receipt["blockNumber"]

        contract = self._contract(contract_address)

        # Configure roles: Account #1 = Verifier, Account #2 = Issuer
        self._send_tx(
            contract.functions.setVerifier(to_checksum_address(ACCOUNT_BY_ID["verifier"]["address"]), True),
            "admin",
        )
        self._send_tx(
            contract.functions.setIssuer(to_checksum_address(ACCOUNT_BY_ID["issuer"]["address"]), True),
            "admin",
        )

        # Project 101: Approved, Issued 25,000, Transferred 5,000 to Buyer, Retired 3,000 by Buyer
        digest_101 = self.w3.keccak(text="demo|ACR|101|Amazon-Basin-Reforestation")
        self._send_tx(contract.functions.registerProject(101, digest_101), "owner_a")
        self._send_tx(contract.functions.approveProject(101, 50_000), "verifier")
        self._send_tx(
            contract.functions.issueCredits(101, 10101, 25_000, self.w3.keccak(text="seed-issue-101-1")),
            "issuer",
        )
        self._send_tx(
            contract.functions.safeTransferFrom(
                to_checksum_address(ACCOUNT_BY_ID["owner_a"]["address"]),
                to_checksum_address(ACCOUNT_BY_ID["buyer"]["address"]),
                10101,
                5_000,
                b"",
            ),
            "owner_a",
        )
        self._send_tx(
            contract.functions.retireCredits(10101, 3_000, self.w3.keccak(text="seed-retire-101-1")),
            "buyer",
        )

        # Project 102: Approved, Issued 8,000, Retired 2,000 by Owner B
        digest_102 = self.w3.keccak(text="demo|VCS|102|Mekong-Delta-Mangrove")
        self._send_tx(contract.functions.registerProject(102, digest_102), "owner_b")
        self._send_tx(contract.functions.approveProject(102, 10_000), "verifier")
        self._send_tx(
            contract.functions.issueCredits(102, 10201, 8_000, self.w3.keccak(text="seed-issue-102-1")),
            "issuer",
        )
        self._send_tx(
            contract.functions.retireCredits(10201, 2_000, self.w3.keccak(text="seed-retire-102-1")),
            "owner_b",
        )

        # Project 103: Pending (awaiting Verifier approval in live demo)
        digest_103 = self.w3.keccak(text="demo|GS|103|Central-Highlands-Solar")
        self._send_tx(contract.functions.registerProject(103, digest_103), "owner_a")

        state = {
            "contract_address": contract_address,
            "deploy_block": deploy_block,
            "deploy_tx_hash": deploy_hash.hex() if hasattr(deploy_hash, "hex") else str(deploy_hash),
            "chain_id": self.w3.eth.chain_id,
            "seeded_at": int(time.time()),
            "project_metadata": {str(k): v for k, v in PROJECT_METADATA.items()},
        }
        DEPLOYMENT_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
        return state

    def get_contract_info(self) -> dict[str, Any]:
        deployment = self.ensure_deployed()
        return {
            "contract_name": "CarbonTrace",
            "contract_address": deployment["contract_address"],
            "deploy_block": deployment["deploy_block"],
            "chain_id": deployment["chain_id"],
            "rpc_url": self.rpc_url,
            "abi": self.compiled["abi"],
            "demo_accounts": public_accounts(),
        }

    def get_events(
        self,
        project_id: int | None = None,
        tx_hash: str | None = None,
        token_id: str | None = None,
        event_type: str | None = None,
    ) -> list[dict[str, Any]]:
        deployment = self.ensure_deployed()
        contract = self._contract(deployment["contract_address"])
        from_block = deployment["deploy_block"]

        raw_events: list[dict[str, Any]] = []
        block_cache: dict[int, int] = {}
        tx_cache: dict[str, dict[str, Any]] = {}

        for ev_name in EVENT_NAMES:
            if event_type and event_type != "ALL" and ev_name != event_type:
                continue
            ev_cls = getattr(contract.events, ev_name)
            logs = ev_cls().get_logs(from_block=from_block, to_block="latest")
            for log in logs:
                bnum = log["blockNumber"]
                if bnum not in block_cache:
                    blk = self.w3.eth.get_block(bnum)
                    block_cache[bnum] = blk["timestamp"]

                t_hash = (
                    log["transactionHash"].hex()
                    if hasattr(log["transactionHash"], "hex")
                    else str(log["transactionHash"])
                )
                if not t_hash.startswith("0x"):
                    t_hash = "0x" + t_hash

                if t_hash not in tx_cache:
                    tx_obj = self.w3.eth.get_transaction(t_hash)
                    rcpt = self.w3.eth.get_transaction_receipt(t_hash)
                    tx_cache[t_hash] = {
                        "from": to_checksum_address(tx_obj["from"]),
                        "gas_used": rcpt["gasUsed"],
                    }

                args = _to_json_safe(dict(log["args"]))
                # Normalize common fields for filtering & display
                ev_project_id = args.get("projectId")
                ev_token_id = (
                    str(args["tokenId"])
                    if "tokenId" in args
                    else (str(args["id"]) if "id" in args else None)
                )
                ev_amount = args.get("amount") or args.get("value") or args.get("approvedQuota")

                if project_id is not None and ev_project_id != project_id:
                    continue
                if tx_hash and tx_hash.lower() not in t_hash.lower():
                    continue
                if token_id and (ev_token_id is None or token_id != ev_token_id):
                    continue

                actor_addr = tx_cache[t_hash]["from"]
                actor_meta = ACCOUNT_BY_ADDRESS.get(actor_addr.lower())

                raw_events.append(
                    {
                        "event": ev_name,
                        "tx_hash": t_hash,
                        "block_number": bnum,
                        "log_index": log["logIndex"],
                        "timestamp": block_cache[bnum],
                        "actor": actor_addr,
                        "actor_label": actor_meta["label"] if actor_meta else actor_addr[:10] + "...",
                        "project_id": ev_project_id,
                        "token_id": ev_token_id,
                        "amount": ev_amount,
                        "gas_used": tx_cache[t_hash]["gas_used"],
                        "args": args,
                    }
                )

        raw_events.sort(key=lambda e: (e["block_number"], e["log_index"]), reverse=True)
        return raw_events

    def get_projects(self) -> list[dict[str, Any]]:
        deployment = self.ensure_deployed()
        contract = self._contract(deployment["contract_address"])
        events = self.get_events()

        project_ids: set[int] = set()
        tokens_by_project: dict[int, set[int]] = {}
        for ev in events:
            if ev["event"] == "ProjectRegistered" and ev["project_id"] is not None:
                project_ids.add(int(ev["project_id"]))
            if ev["event"] == "CreditsIssued" and ev["project_id"] is not None and ev["token_id"]:
                pid = int(ev["project_id"])
                tokens_by_project.setdefault(pid, set()).add(int(ev["token_id"]))

        meta_map = deployment.get("project_metadata", {})
        projects = []
        for pid in sorted(project_ids):
            owner, digest, status_code, quota, issued, retired = contract.functions.readProject(pid).call()
            remaining = issued - retired
            status_label = {0: "Absent", 1: "Pending", 2: "Approved"}.get(status_code, "Unknown")
            meta = meta_map.get(str(pid), {})
            owner_acc = ACCOUNT_BY_ADDRESS.get(owner.lower())

            token_summaries = []
            for tid in sorted(tokens_by_project.get(pid, set())):
                supply = contract.functions.token_supply(tid).call()
                holder_balances = []
                for acc in ACCOUNT_BY_ID.values():
                    bal = contract.functions.balanceOf(to_checksum_address(acc["address"]), tid).call()
                    if bal > 0:
                        holder_balances.append(
                            {
                                "address": acc["address"],
                                "label": acc["label"],
                                "balance": bal,
                            }
                        )
                token_summaries.append(
                    {
                        "token_id": str(tid),
                        "token_supply": supply,
                        "holders": holder_balances,
                    }
                )

            projects.append(
                {
                    "project_id": pid,
                    "name": meta.get("name", f"Carbon Project #{pid}"),
                    "registry": meta.get("registry", "LOCAL"),
                    "country": meta.get("country", "Local EVM"),
                    "methodology": meta.get("methodology", "Custom"),
                    "owner": owner,
                    "owner_label": owner_acc["label"] if owner_acc else owner[:10] + "...",
                    "source_digest": "0x" + digest.hex() if isinstance(digest, bytes) else str(digest),
                    "status_code": status_code,
                    "status": status_label,
                    "quota": quota,
                    "issued": issued,
                    "retired": retired,
                    "remaining": remaining,
                    "available_quota": max(0, quota - issued),
                    "tokens": token_summaries,
                }
            )
        return projects

    def get_dashboard_summary(self) -> dict[str, Any]:
        connected = self.is_connected()
        if not connected:
            return {
                "chain_status": {
                    "connected": False,
                    "rpc_url": self.rpc_url,
                    "chain_id": CHAIN_ID,
                    "block_number": None,
                    "contract_address": None,
                },
                "totals": {
                    "total_projects": 0,
                    "pending_projects": 0,
                    "approved_projects": 0,
                    "total_issued": 0,
                    "total_retired": 0,
                    "total_remaining": 0,
                },
                "projects": [],
                "recent_transactions": [],
            }

        deployment = self.ensure_deployed()
        projects = self.get_projects()
        events = self.get_events()

        # Group events by tx_hash for recent transactions table
        tx_seen: dict[str, dict[str, Any]] = {}
        for ev in events:
            h = ev["tx_hash"]
            if h not in tx_seen:
                tx_seen[h] = {
                    "tx_hash": h,
                    "block_number": ev["block_number"],
                    "timestamp": ev["timestamp"],
                    "actor": ev["actor"],
                    "actor_label": ev["actor_label"],
                    "gas_used": ev["gas_used"],
                    "primary_event": ev["event"],
                    "events": [ev["event"]],
                    "project_id": ev["project_id"],
                    "amount": ev["amount"],
                }
            else:
                tx_seen[h]["events"].append(ev["event"])

        recent_txs = list(tx_seen.values())[:10]

        return {
            "data_origin": "live_local_anvil_contract",
            "chain_status": {
                "connected": True,
                "rpc_url": self.rpc_url,
                "chain_id": self.w3.eth.chain_id,
                "block_number": self.w3.eth.block_number,
                "contract_address": deployment["contract_address"],
            },
            "totals": {
                "total_projects": len(projects),
                "pending_projects": sum(1 for p in projects if p["status"] == "Pending"),
                "approved_projects": sum(1 for p in projects if p["status"] == "Approved"),
                "total_issued": sum(p["issued"] for p in projects),
                "total_retired": sum(p["retired"] for p in projects),
                "total_remaining": sum(p["remaining"] for p in projects),
            },
            "projects": projects,
            "recent_transactions": recent_txs,
        }

    def execute_register(
        self, actor_id: str, project_id: int, source_label: str, name: str | None = None
    ) -> dict[str, Any]:
        deployment = self.ensure_deployed()
        contract = self._contract(deployment["contract_address"])
        digest = self.w3.keccak(text=source_label)
        res = self._send_tx(contract.functions.registerProject(project_id, digest), actor_id, allow_revert=True)
        if res["success"] and name:
            meta = deployment.setdefault("project_metadata", {})
            meta[str(project_id)] = {
                "name": name,
                "registry": "LOCAL",
                "country": "Demo",
                "methodology": "CarbonTrace-1155",
            }
            DEPLOYMENT_FILE.write_text(json.dumps(deployment, indent=2), encoding="utf-8")
        return res

    def execute_approve(self, actor_id: str, project_id: int, quota: int) -> dict[str, Any]:
        deployment = self.ensure_deployed()
        contract = self._contract(deployment["contract_address"])
        return self._send_tx(contract.functions.approveProject(project_id, quota), actor_id, allow_revert=True)

    def execute_issue(
        self, actor_id: str, project_id: int, token_id: int, amount: int, replay_label: str
    ) -> dict[str, Any]:
        deployment = self.ensure_deployed()
        contract = self._contract(deployment["contract_address"])
        replay_key = self.w3.keccak(text=replay_label)
        return self._send_tx(
            contract.functions.issueCredits(project_id, token_id, amount, replay_key),
            actor_id,
            allow_revert=True,
        )

    def execute_transfer(
        self, actor_id: str, from_address: str, to_address: str, token_id: int, amount: int
    ) -> dict[str, Any]:
        deployment = self.ensure_deployed()
        contract = self._contract(deployment["contract_address"])
        return self._send_tx(
            contract.functions.safeTransferFrom(
                to_checksum_address(from_address),
                to_checksum_address(to_address),
                token_id,
                amount,
                b"",
            ),
            actor_id,
            allow_revert=True,
        )

    def execute_retire(
        self, actor_id: str, token_id: int, amount: int, replay_label: str
    ) -> dict[str, Any]:
        deployment = self.ensure_deployed()
        contract = self._contract(deployment["contract_address"])
        replay_key = self.w3.keccak(text=replay_label)
        return self._send_tx(
            contract.functions.retireCredits(token_id, amount, replay_key),
            actor_id,
            allow_revert=True,
        )

    def get_balance(self, address: str, token_id: int) -> int:
        deployment = self.ensure_deployed()
        contract = self._contract(deployment["contract_address"])
        return int(contract.functions.balanceOf(to_checksum_address(address), token_id).call())
