# CarbonTrace_TRION Web DApp developer guide

Start with the [Windows Quick Start and demo walkthrough](README.md#quick-start-windows-powershell). This guide covers the local configuration, seed resets, WSL2, and test commands. [Final report PDF](paper/final/9T72NK_TRION_IS355_Final_Report.pdf) · [LaTeX source ZIP](paper/final/9T72NK_TRION_IS355_Final_Report_LaTeX.zip).

## Runtime configuration

| Setting | Repository behavior |
| --- | --- |
| `ANVIL_RPC_URL` | Defaults to `http://127.0.0.1:8545`. Set it before launching either the backend or the Python deploy/reset command. |
| `CARBONTRACE_CHAIN_ID` | Defaults to `31337`. The local demo instructions and wallet setup use that chain ID. |
| FastAPI | Run on `127.0.0.1:8000` for the checked-in Vite `/api` proxy. |
| Vite | Use `127.0.0.1:5173` for development. |
| Compiled cache | `backend/compiled_carbontrace.json` stores the ABI and bytecode. On a clean checkout the backend compiles with Vyper 0.4.3. The cache is keyed by source length, so remove it before restarting the backend if developing a contract change. |
| Deployment state | `backend/deployment_state.json` stores the address and seed metadata. With Anvil reachable, the backend reuses the recorded deployment if that address has code. Otherwise, its first contract read can deploy and seed a fresh instance. |

The two generated JSON files are ignored by Git. The Web DApp uses its own Python environment and the dependencies in the Quick Start. The setup command pins Vyper and resolves the other Python packages at install time. The frontend installs the committed npm lockfile with `npm ci`.

## Reset the demo

For a dedicated local Anvil instance, click **Reset Demo → Confirm Reset** and wait for the dashboard to refresh. This calls `POST /api/demo/reset`. Alternatively, from the root in PowerShell:

```powershell
$env:ANVIL_RPC_URL = "http://127.0.0.1:8545"
$env:CARBONTRACE_CHAIN_ID = "31337"
& .\.venv-dapp\Scripts\python.exe -c "from backend.chain import ChainService; state = ChainService().deploy_and_seed(reset_anvil=True); print(state['contract_address'])"
```

Refresh the browser after the CLI reset. The backend requests `anvil_reset`, redeploys the registry, grants the seed roles, and recreates the [initial state](README.md#demo-walkthrough). If Anvil's reset RPC is unavailable, stop and restart the dedicated node to clear its history, then repeat the fresh-node deploy step. Both resets and integration tests affect the live demo chain, so use a node reserved for the demo.

## WSL2 Ubuntu

The repository includes Bash scripts for this layout. Use an Ubuntu checkout with **Linux** Python, Node/npm, Foundry's `anvil`, and `lsof` on PATH. Create the virtual environment inside that checkout. Keep the backend, frontend and Anvil together in the same WSL distro.

```bash
python3 -m venv .venv-dapp
.venv-dapp/bin/python -m pip install "vyper==0.4.3" web3 fastapi uvicorn pydantic pytest httpx
npm --prefix frontend ci
bash demo/start_demo.sh
```

The script starts Anvil if port 8545 is free, then compiles or loads the cached ABI, resets and seeds the chain, and starts FastAPI and Vite. If port 8545 is occupied it reuses that listener, so verify that it belongs to your disposable Anvil node before startup. The script writes process logs to `/tmp/carbontrace_anvil.log`, `/tmp/carbontrace_backend.log`, and `/tmp/carbontrace_frontend.log`. Open [the frontend](http://127.0.0.1:5173) in your browser. Use `bash demo/reset_demo.sh` from the root to reseed the running node. If localhost routing causes trouble from Windows, keep all three processes in WSL and check that the forwarded ports are reachable.

## Demo accounts and permissions

The account selector uses the built-in accounts in [backend/config.py](backend/config.py). The table describes the seeded state of [CarbonTrace.vy](contracts/CarbonTrace.vy) and [the deployment routine](backend/chain.py). Use these public test accounts and the backend signing API only on a private local development node.

| Demo ID | Account | Address | Seeded permissions and use |
| --- | --- | --- | --- |
| `admin` | #0 Registry Admin | `0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266` | Deployer and initial Verifier and Issuer. Can grant or revoke those roles. |
| `verifier` | #1 Independent Verifier | `0x70997970C51812dc3A010C7d01b50e0d17dc79C8` | Approves pending projects and sets issuance quotas |
| `issuer` | #2 Registry Issuer | `0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC` | Issues to an approved project's owner within the quota and with an unused replay key |
| `owner_a` | #3 Project Owner A | `0x90F79bf6EB2c4f870365E785982E1f101E93b906` | Owns projects 101 and 103 and controls credits in its balance |
| `owner_b` | #4 Project Owner B | `0x15d34AAf54267DB7D7c367839AAf71A00a2C6A65` | Owns project 102 and controls credits in its balance |
| `buyer` | #5 Credit Buyer | `0x9965507D1a55bcC2695C58ba16FB37d819B0A4dc` | Receives seed transfers and can transfer or retire credits it holds |
| `outsider` | #6 Unauthorized Outsider | `0x976EA74026E726554dB657fA54763abd0C3a0aa9` | Has neither privileged role. Use for rejection demos |

Any caller can register an unused positive project ID with a nonzero source digest and becomes its owner. Only a verifier can approve it. Transfer requires the holder or its approved operator. Retirement debits the caller's own balance and requires an unused replay key. In local signing mode, FastAPI selects a test signer for the requested demo account. If using MetaMask, select local chain `31337` at `http://127.0.0.1:8545` and use an account with the relevant on-chain role or balance. Resetting Anvil can make wallet activity or nonces stale.

## Checks and data sources

From the WSL checkout root, use a disposable running Anvil instance:

```bash
npm --prefix frontend run build
.venv-dapp/bin/python -m pytest backend/tests/test_dapp_integration.py -v
```

See the [PowerShell equivalents](README.md#development-checks) on Windows. The build covers TypeScript and Vite. The integration tests reset and seed the chain, exercise lifecycle and rejection paths, and use FastAPI's test client, so they do not require a running Uvicorn or Vite server.

Overview, Registry, Lifecycle, and Explorer use the deployed contract and live logs. Berkeley and Analytics read archived evidence via `/api/research/berkeley` and `/api/research/benchmarks`. The archived 100-project data and gas benchmarks stay separate from the three synthetic seed projects. The [research reproduction guide](docs/WEEK5_REPRODUCTION.md) documents the historical Ape/PostgreSQL environment, evidence verification, and completion runs.

## Historical research environment

The historical Ape benchmark checkpoint used Python 3.12.16 on Ubuntu WSL2, eth-ape 0.8.55, ape-vyper 0.8.13, Vyper 0.4.3, GNU Make 4.4.1, and a local Docker PostgreSQL 16.16 baseline with psycopg 3.3.9. That environment is separate from both the Web DApp and the later completion harness. Set up the historical tests in a disposable checkout with a configured local Ape test provider:

```bash
python3 -m venv .venv-ape
source .venv-ape/bin/activate
python -m pip install -e .
python -m pip install -r requirements-blockchain.txt
ape compile
make test
```

The saved historical run recorded 25 passing tests in [JUnit evidence](results/raw/T7_full_test_suite.xml). Use the [Week 5 guide](docs/WEEK5_REPRODUCTION.md) for the later completion environment. Follow [Berkeley mapping](docs/BERKELEY_MAPPING.md) when rebuilding the source manifest. Benchmark and table generation commands can refresh evidence files, so use a disposable checkout for new runs. See [deviations](results/DEVIATIONS.md) and [threats to validity](results/tables/T7_threats_to_validity.md) for what each comparison supports.
