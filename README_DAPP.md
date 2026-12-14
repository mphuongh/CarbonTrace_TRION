# CarbonTrace_TRION — Web DApp & Research Dashboard

> **Educational Research Prototype (IS355 Blockchain Technology).**  
> Tokens represent simulated carbon credits on a local Anvil EVM. They are **not** legally certified carbon offsets, and the system does not independently verify external environmental claims.  
> All frozen `v1.0-report` contracts (`contracts/`), datasets (`data/`), and benchmark results (`results/`) remain unmodified.

---

## Architecture Overview

- **Blockchain (`contracts/CarbonTrace.vy` on Anvil):** Vyper 0.4.3 ERC-1155-style carbon-credit registry deployed to local Anvil (`http://127.0.0.1:8545`, Chain ID `31337`).
- **Backend (`backend/`):** FastAPI + Web3.py + Vyper compiler + read-only archived research loader (`data/processed/` and `results/`).
- **Frontend (`frontend/`):** React 18 + TypeScript + Vite + Tailwind CSS v4 + Recharts + Lucide Icons + `viem` (with optional MetaMask connectivity).
- **Demo Scripts (`demo/`):** Single-command startup (`demo/start_demo.sh`) and deterministic reset (`demo/reset_demo.sh`).

---

## Prerequisites

- **Python 3.10–3.13** with `.venv-dapp` (`vyper==0.4.3`, `web3`, `fastapi`, `uvicorn`, `pydantic`, `pytest`, `httpx`)
- **Node.js 20+** and **npm**
- **Foundry (`anvil`)** (`brew install foundry` on macOS, or `curl -L https://foundry.paradigm.xyz | bash`)

---

## Quick Start (Single Command)

From the repository root:

```bash
./demo/start_demo.sh
```

This starts:
1. Local **Anvil EVM** on `http://127.0.0.1:8545` (Chain ID `31337`)
2. Compiles `contracts/CarbonTrace.vy`, deploys it, configures roles, and seeds Projects `#101`, `#102`, and `#103`
3. **FastAPI Backend** on `http://127.0.0.1:8000` (`http://127.0.0.1:8000/docs`)
4. **Vite React Frontend** on `http://127.0.0.1:5173`

Open **`http://127.0.0.1:5173`** in your browser.

---

## Manual Startup (Step-by-Step)

### 1. Environment Variables (Optional)

Copy or export these defaults if needed:

```bash
export ANVIL_RPC_URL="http://127.0.0.1:8545"
export CARBONTRACE_CHAIN_ID="31337"
```

### 2. Start Local Anvil Node

```bash
anvil --host 127.0.0.1 --port 8545 --chain-id 31337
```

### 3. Start FastAPI Backend

```bash
.venv-dapp/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

### 4. Start React Frontend

```bash
cd frontend
npm install   # first time only
npm run dev -- --host 127.0.0.1 --port 5173
```

---

## Demo Reset Procedure

- **From the UI:** Click **Reset Demo** in the top navigation bar and confirm.
- **From the CLI:**
  ```bash
  ./demo/reset_demo.sh
  ```

This resets Anvil, deploys a fresh `CarbonTrace.vy` instance, assigns Verifier/Issuer roles, and seeds:
- **Project #101 (Amazon Basin Reforestation):** Approved (`50,000` quota), `25,000` issued to Token `10101`, `5,000` transferred to Buyer, `3,000` retired (`22,000` remaining).
- **Project #102 (Mekong Delta Mangrove Restoration):** Approved (`10,000` quota), `8,000` issued to Token `10201`, `2,000` retired (`6,000` remaining).
- **Project #103 (Central Highlands Solar Microgrid):** **Pending** Verifier approval.

---

## Demo Accounts & Roles (Local Anvil Only)

All accounts use Anvil's publicly known local test mnemonic (`test test ... junk`). Never use these accounts on public networks.

| Account | Role | Address | Capabilities |
| :--- | :--- | :--- | :--- |
| **Account #0** | Registry Admin | `0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266` | Deployer; grants/revokes Issuer & Verifier roles |
| **Account #1** | Independent Verifier | `0x70997970C51812dc3A010C7d01b50e0d17dc79C8` | Approves pending projects & sets issuance quotas |
| **Account #2** | Registry Issuer | `0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC` | Mints credits up to approved project quota |
| **Account #3** | Project Owner A | `0x90F79bf6EB2c4f870365E785982E1f101E93b906` | Owns Projects #101 & #103; receives issued credits |
| **Account #4** | Project Owner B | `0x15d34AAf54267DB7D7c367839AAf71A00a2C6A65` | Owns Project #102; receives issued credits |
| **Account #5** | Credit Buyer / Holder | `0x9965507D1a55bcC2695C58ba16FB37d819B0A4dc` | Receives transferred credits and retires them |
| **Account #6** | Unauthorized Outsider | `0x976EA74026E726554dB657fA54763abd0C3a0aa9` | No roles; demonstrates EVM revert protection |

---

## Running Automated Tests

With Anvil running on `127.0.0.1:8545`:

```bash
.venv-dapp/bin/python -m pytest backend/tests/test_dapp_integration.py -v
```

Frontend type-check & production build:

```bash
cd frontend && npm run build
```

---

## Troubleshooting

- **"Anvil Disconnected" in UI:** Ensure `anvil --host 127.0.0.1 --port 8545 --chain-id 31337` is running and port `8545` is free.
- **MetaMask Wrong Network:** Add a custom RPC in MetaMask with URL `http://127.0.0.1:8545` and Chain ID `31337`.
- **Nonce mismatch in MetaMask after Reset Demo:** In MetaMask, go to *Settings → Advanced → Clear activity tab data* after resetting Anvil.
