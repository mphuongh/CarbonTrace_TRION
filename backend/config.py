"""Configuration and deterministic local Anvil demo accounts for CarbonTrace DApp."""

import os
from pathlib import Path
from typing import TypedDict

ROOT_DIR = Path(__file__).resolve().parent.parent
CONTRACTS_DIR = ROOT_DIR / "contracts"
DATA_DIR = ROOT_DIR / "data"
RESULTS_DIR = ROOT_DIR / "results"
BACKEND_DIR = Path(__file__).resolve().parent
DEPLOYMENT_FILE = BACKEND_DIR / "deployment_state.json"
COMPILED_CACHE_FILE = BACKEND_DIR / "compiled_carbontrace.json"

ANVIL_RPC_URL = os.getenv("ANVIL_RPC_URL", "http://127.0.0.1:8545")
CHAIN_ID = int(os.getenv("CARBONTRACE_CHAIN_ID", "31337"))


class DemoAccount(TypedDict):
    id: str
    label: str
    role: str
    description: str
    address: str
    private_key: str  # Never exposed via API responses


# Standard publicly known Anvil/Hardhat deterministic test accounts (mnemonic: test test ... junk)
# These are ONLY for local Anvil development and NEVER for public networks or real funds.
DEMO_ACCOUNTS: list[DemoAccount] = [
    {
        "id": "admin",
        "label": "Account #0 — Registry Admin",
        "role": "Admin / Verifier / Issuer",
        "description": "Contract deployer. Can grant/revoke Issuer and Verifier roles.",
        "address": "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266",
        "private_key": os.getenv(
            "ANVIL_KEY_0",
            "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80",
        ),
    },
    {
        "id": "verifier",
        "label": "Account #1 — Independent Verifier",
        "role": "Verifier",
        "description": "Authorized by Admin to approve pending projects and set issuance quotas.",
        "address": "0x70997970C51812dc3A010C7d01b50e0d17dc79C8",
        "private_key": os.getenv(
            "ANVIL_KEY_1",
            "0x59c6995e998f97a5a0044966f0945389dc9e86dae88c7a8412f4603b6b78690d",
        ),
    },
    {
        "id": "issuer",
        "label": "Account #2 — Registry Issuer",
        "role": "Issuer",
        "description": "Authorized by Admin to mint carbon credits up to a project's approved quota.",
        "address": "0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC",
        "private_key": os.getenv(
            "ANVIL_KEY_2",
            "0x5de4111afa1a4b94908f83103eb1f1706367c2e68ca870fc3fb9a804cdab365a",
        ),
    },
    {
        "id": "owner_a",
        "label": "Account #3 — Project Owner A",
        "role": "Project Developer",
        "description": "Owns Amazon Reforestation (101) and Solar Microgrid (103). Receives issued credits.",
        "address": "0x90F79bf6EB2c4f870365E785982E1f101E93b906",
        "private_key": os.getenv(
            "ANVIL_KEY_3",
            "0x7c852118294e51e653712a81e05800f419141751be58f605c371e15141b007a6",
        ),
    },
    {
        "id": "owner_b",
        "label": "Account #4 — Project Owner B",
        "role": "Project Developer",
        "description": "Owns Mekong Delta Mangrove (102). Receives issued credits.",
        "address": "0x15d34AAf54267DB7D7c367839AAf71A00a2C6A65",
        "private_key": os.getenv(
            "ANVIL_KEY_4",
            "0x47e179ec197488593b187f80a00eb0da91f1b9d0b13f8733639f19c30a34926a",
        ),
    },
    {
        "id": "buyer",
        "label": "Account #5 — Credit Buyer / Holder",
        "role": "Market Participant",
        "description": "Holds transferred carbon credits and can retire them.",
        "address": "0x9965507D1a55bcC2695C58ba16FB37d819B0A4dc",
        "private_key": os.getenv(
            "ANVIL_KEY_5",
            "0x8b3a350cf5c34c9194ca85829a2df0ec3153be0318b5e2d3348e872092edffba",
        ),
    },
    {
        "id": "outsider",
        "label": "Account #6 — Unauthorized Outsider",
        "role": "No Registry Role",
        "description": "Has no Verifier or Issuer role. Used to demonstrate EVM revert protection.",
        "address": "0x976EA74026E726554dB657fA54763abd0C3a0aa9",
        "private_key": os.getenv(
            "ANVIL_KEY_6",
            "0x92db14e403b83dfe3df233f83dfa3a0d7096f21ca9b0d6d6b8d88b2b4ec1564e",
        ),
    },
]

ACCOUNT_BY_ID: dict[str, DemoAccount] = {acc["id"]: acc for acc in DEMO_ACCOUNTS}
ACCOUNT_BY_ADDRESS: dict[str, DemoAccount] = {acc["address"].lower(): acc for acc in DEMO_ACCOUNTS}


def public_accounts() -> list[dict[str, str]]:
    """Return demo account metadata without private keys."""
    return [
        {
            "id": acc["id"],
            "label": acc["label"],
            "role": acc["role"],
            "description": acc["description"],
            "address": acc["address"],
        }
        for acc in DEMO_ACCOUNTS
    ]
