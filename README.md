# CarbonTrace_TRION

A local Web DApp for demonstrating carbon-credit issuance, transfer, retirement, and audit. The registry uses an ERC-1155-style prototype for simulated credits. The Week 5 study separately evaluates gas, provenance, and accounting across three token designs and a PostgreSQL baseline.

## Quick Start (Windows PowerShell)

Use Windows 11 with Python 3.13, Node 22.13 or newer within the 22.x line, npm, and Foundry's `anvil` on PATH. The setup checks used Python 3.13.5, Node 22.20.0, npm 10.9.3, and Anvil 1.7.1. Start in the repository root. Use a dedicated local Anvil instance because demo reset and integration tests reseed it.

**1. Install dependencies once**

```powershell
python --version
node --version
npm.cmd --version
anvil --version
python -m venv .venv-dapp
& .\.venv-dapp\Scripts\python.exe -m pip install "vyper==0.4.3" web3 fastapi uvicorn pydantic pytest httpx
npm.cmd --prefix frontend ci
```

**2. Start Anvil in terminal 1**

```powershell
anvil --host 127.0.0.1 --port 8545 --chain-id 31337
```

**3. Deploy, seed and start FastAPI in terminal 2**

```powershell
$env:ANVIL_RPC_URL = "http://127.0.0.1:8545"
$env:CARBONTRACE_CHAIN_ID = "31337"
& .\.venv-dapp\Scripts\python.exe -c "from backend.chain import ChainService; state = ChainService().deploy_and_seed(reset_anvil=False); print(state['contract_address'])"
& .\.venv-dapp\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Run the deploy command once on a fresh node. `ChainService` compiles `contracts/CarbonTrace.vy` with Vyper 0.4.3 when the compilation cache is absent, then deploys the contract, assigns roles, and seeds projects. For subsequent clean demos, use **Reset Demo → Confirm Reset** in the UI. PowerShell reset, configuration, and WSL2 instructions are in the [DApp developer guide](README_DAPP.md).

**4. Start React/Vite in terminal 3**

```powershell
npm.cmd --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

Open the [DApp](http://127.0.0.1:5173). For API checks, use [health](http://127.0.0.1:8000/api/health) or [FastAPI docs](http://127.0.0.1:8000/docs). Local Demo signing works without MetaMask.

## DApp architecture and features

React and TypeScript in `frontend/` call FastAPI in `backend/` through Vite's `/api` proxy. Web3.py reads the Anvil contract and sends transactions for the selected demo account. Credit Lifecycle also supports optional MetaMask signing on local Anvil. The research endpoints load archived CSV and JSON evidence from `data/processed/` and `results/`.

| Tab | What it shows or does | Data |
| --- | --- | --- |
| Overview Dashboard | Anvil connection, deployment, project statuses, issued/retired/remaining totals, and recent activity | Live |
| Project Registry | Search projects, inspect source digests and balances, register projects, and approve pending projects | Live |
| Credit Lifecycle | Register, approve, issue, transfer, and retire. Inspect transaction results and demonstrate role, quota, and replay rejections | Live |
| Tx & Audit Explorer | Inspect decoded event logs and filter by project ID, token ID, event type, or transaction hash | Live |
| Berkeley Reconciliation | Browse and filter the 100-project reconciliation and review matched totals | Archived |
| Gas & Research Analytics | Compare lifecycle gas and transaction counts, historical projections, traceability, and ablation findings | Archived |

### Demo walkthrough

After reset, the dashboard shows **3 projects, 2 approved, 1 pending, 33,000 issued, 5,000 retired, and 28,000 remaining**. The seeds are synthetic, even when their labels name a registry.

| Project | Owner | Status | Quota | Batch | Issued / retired / remaining |
| --- | --- | --- | ---: | --- | --- |
| 101 Amazon Basin Reforestation | Owner A | Approved | 50,000 | 10101 | 25,000 / 3,000 / 22,000 |
| 102 Mekong Delta Mangrove Restoration | Owner B | Approved | 10,000 | 10201 | 8,000 / 2,000 / 6,000 |
| 103 Central Highlands Solar Microgrid | Owner A | Pending | 0 | None | 0 / 0 / 0 |

Project 101's remaining batch balance is 20,000 for Owner A and 2,000 for Buyer. Owner B holds all 6,000 remaining units of batch 10201.

1. In **Credit Lifecycle**, use **Local Demo** signing. Register project `104` as Owner A with a non-empty source label, then approve it as Verifier with quota `5000`.
2. As Issuer, issue `2000` for project `104` into batch `10401` with a fresh replay label. The credits go to Owner A.
3. As Owner A, transfer `600` units of batch `10401` from Owner A to Buyer. As Buyer, retire `250` with a different fresh replay label.
4. In **Project Registry**, verify **2,000 issued, 250 retired, 1,750 remaining**, with Owner A holding **1,400** and Buyer holding **350**. Use **Tx & Audit Explorer** to filter project `104` or inspect a receipt by hash. Reset Demo restores the initial projects.

The deployer is Admin and starts as a Verifier and Issuer. Verifiers approve pending projects, issuers mint against quota, and a holder can retire its own balance. Transfers require the holder or an approved operator. See the [demo account and permission reference](README_DAPP.md#demo-accounts-and-permissions) for all seven accounts.

### Development checks

From the root, with the frontend dependencies installed and a **disposable Anvil node** running:

```powershell
npm.cmd --prefix frontend run build
& .\.venv-dapp\Scripts\python.exe -m pytest backend/tests/test_dapp_integration.py -v
```

The frontend command runs TypeScript and the Vite production build. The backend fixture resets and seeds Anvil, exercises the lifecycle and rejection paths, and checks the live and research APIs. Stop the app or avoid demo transactions while these tests run. If Anvil is unreachable, the suite skips.

## Week 5 research archive

[Final report PDF](paper/final/9T72NK_TRION_IS355_Final_Report.pdf) · [LaTeX source ZIP](paper/final/9T72NK_TRION_IS355_Final_Report_LaTeX.zip). The Week 5 report and Overleaf source were published in [v1.0-report](https://github.com/mphuongh/CarbonTrace_TRION/releases/tag/v1.0-report). For the registered scenarios, research methods, original-paper comparison, and reproducibility details, see the [completion matrix](docs/WEEK5_COMPLETION_MATRIX.md), [reproduction guide](docs/WEEK5_REPRODUCTION.md), and [submission audit](docs/FINAL_SUBMISSION_AUDIT.md).

- **Historical snapshots.** The repeated Ape study used five runs per 1- and 100-credit configuration with zero observed gas SD. At 100 credits the measured totals were 299,163 gas for ERC-1155-style, 20,197,460 for ERC-721-style, and 459,532 for ERC-20 serial-range. The historical 10,000-credit ERC-721 feasibility figure of 2,019,746,000 gas is a projection from the smaller run. [Repeated gas data](results/tables/T4_lifecycle_gas.csv) · [Historical feasibility data](results/tables/T5_block_gas_feasibility.csv)
- **Week 5 completion.** The 10,000-credit ERC-721-style lifecycle measured **2,012,966,000 gas across 30,000 transactions and 300 local Anvil blocks**. The measured ERC-1155-style and ERC-20 serial-range totals were **299,187** and **459,568 gas**, respectively, with three transactions per lifecycle. The completion archive also covers the registered functional, replay, controlled reorganization, and prepared-load runs. [Measured lifecycle totals](results/completion/analysis-002/T5_lifecycle_totals.csv) · [Verdicts](results/completion/analysis-002/verdicts.json)
- **Berkeley and PostgreSQL.** The historical PostgreSQL and ERC-1155-style aggregate totals agree for **100 projects, 51,958,796 issued, 31,450,405 retired, and 20,508,391 remaining**. The SQL mean project transaction duration including commit was **3.832 ms** in the recorded sequential local run. The ablations test replay protection, quota checks, and project–batch binding. [PostgreSQL summary](results/baseline/berkeley_summary.json) · [Ablations](results/tables/T7_ablation_results.csv)

The processed manifest comes from the [Berkeley Voluntary Registry Offsets Database, August 2026 edition](https://gspp.berkeley.edu/berkeley-carbon-trading-project/offsets-database). The external workbook is `Voluntary-Registry-Offsets-Database--v2026-08.xlsx` (SHA-256 `cda76b917a574713d040ea27a5098cd77f14f33bc87aa9dfafaf87a3f329cd88`). See [field mapping and eligibility](docs/BERKELEY_MAPPING.md). The DApp reads the processed files and requires no workbook download or running PostgreSQL service.

Run `python scripts/verify_results_manifest.py` and `python scripts/week5/evaluate.py analysis-002 --verify` from the root to verify saved evidence. Use a disposable checkout for historical research rebuilds and fresh measurements. The research setup uses the [pinned Ape dependencies](requirements-blockchain.txt), Vyper 0.4.3, and the [recorded environments and methods](docs/WEEK5_REPRODUCTION.md). Some historical benchmark commands write into `results/`.

Local demo gas is a live receipt measurement, while the Analytics page shows archived workloads. EVM gas measures execution work, and PostgreSQL timings measure duration. Berkeley replay reconstructs aggregates and cannot establish chronological transaction history or independently certify credits. Controlled local reorganization tests have a narrower scope than public-chain finality. Sepolia confirmation latency and exact earlier harness source identity remain [documented limitations](docs/FINAL_SUBMISSION_AUDIT.md). The contracts are educational prototypes, with ablation variants intended only for local misuse tests.
