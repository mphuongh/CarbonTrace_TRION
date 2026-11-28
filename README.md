# CarbonTrace — IS355 / Group 9T72NK (TRION)

> **EDUCATIONAL PROTOTYPE.** Tokens here are not legal carbon credits. The bundled rows are **SYNTHETIC**. This archive is a *starter implementation*, not a claim that T1–T7 have all passed. Real Berkeley files are not bundled. No results are manufactured.

## Quick start (Windows 11 with WSL Ubuntu recommended)

Open **Ubuntu / WSL** terminal, unzip the archive under `~/CarbonTrace_TRION` and run:

```bash
cd ~/CarbonTrace_TRION
sudo apt update
sudo apt install -y python3 python3-pip python3-venv
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
./run_demo.sh
```

This runs the **offline data validator and event-reconstruction unit tests**, followed by a **synthetic-only** reconciliation demo.

Expected output: `results/offline_demo/reconciliation.csv`, `metrics.json`, `rejected_manifest.csv`, and `results/report.html`. They are **not blockchain results**.

## Ethereum / Ape local tests

Continue in the same virtual environment:

```bash
python -m pip install -r requirements-blockchain.txt
ape --version
ape compile
ape test tests/test_contract.py -v
```

If local provider missing, install/configure `ape-foundry` and Anvil (documented in Ape provider docs), then `ape test tests/test_contract.py -v --network ethereum:local:foundry`. Pin tested versions after the first successful compile; `ape-config.yaml` targets Vyper 0.4.3. Do **not** run on mainnet.

Run on-chain local replay using the synthetic manifest:

```bash
python scripts/02_build_manifest.py data/samples/synthetic_registry.csv
ape run run_local_replay
```

On-chain receipt decoding writes `results/onchain/{receipts.csv,decoded_onchain_events.csv,reconciliation.csv,deployment.json}`. Unlike the offline demonstration, this path attempts **real local EVM transactions**. A persistent node or an Ape-managed local provider is required. On failure, retain terminal output; do not call results successful.

## Berkeley data — required M0 (must complete before real replay)

1. Obtain the XLSX from the [Berkeley Carbon Trading Project](https://gspp.berkeley.edu/berkeley-carbon-trading-project/offsets-database).
2. Place it in `data/raw/`. **No Berkeley XLSX is included in this archive.**
3. Inspect source sheet names and literal headers:

```bash
python scripts/01_inspect_source.py data/raw/YOUR_BERKELEY_FILE.xlsx
```

4. Document exact column mapping in `docs/BERKELEY_MAPPING.md`. **Do not blindly copy columns**: check whether the source contains per-vintage issuance/retirement or aggregate counts, and verify units before assuming `1 token = 1 tCO2e`.
5. Convert only verified fields to the canonical schema (`data/samples/synthetic_registry.csv` is a **schema example, NOT source data**). Reject non-matching rows with codes E01–E11.
6. Build the real manifest with `python scripts/02_build_manifest.py data/processed/berkeley_verified_canonical.csv`. Until the mapping is verified, use only the synthetic example.

**Important:** Source row `issued=100; retired=35` supports **aggregate state reconstruction**, NOT reconstructing historical transaction timestamps.

## PostgreSQL baseline (optional until local EVM passes)

A sample audited registry is in `baseline/schema.sql`, `baseline/run_baseline.py`. Use a local PostgreSQL database and a dedicated test user. Run with a fresh database for each benchmark. Example:

```bash
python -m pip install 'psycopg[binary]'
export DATABASE_URL='postgresql://carbontrace:YOUR_PASSWORD@localhost:5432/carbontrace'
python baseline/run_baseline.py
```

The baseline uses conditional transactional updates and a unique append-only audit log, rather than an intentionally insecure unrestricted mint baseline. It does **not yet** implement all matching role authorization scenarios; it is a correctness/performance starting point, not a finished T1 comparator.

## What is included vs still incomplete

| Module | Included | Validation status |
| --- | --- | --- |
| Canonical CSV schema, deterministic filtering, E01–E11 rejection | Yes | Offline tests provided |
| Synthetic demo + event/supply reconciliation | Yes | Offline tests provided |
| Vyper registry/role/quota/transfer/retire prototype | Yes | **Requires compile/Ape testing on your machine** |
| On-chain local replay + decoded events | Yes (script) | **Not executed in this environment** |
| Audited PostgreSQL baseline | Basic | Not tested with a live DB here |
| Real Berkeley input and schema verification | No | User must download and confirm source fields |
| Zenodo second dataset | No | Not included |
| DApp / complete event indexer with canonical reorg rollback | No | Future integration task |
| Sepolia latency, 60+ transactions, H4 gas-size benchmark, T1–T7 full suite | No | Must run and log honestly |

**ERC-1155 spike:** Contract covers single/batch transfer and approval hooks in a learning prototype, but needs conformance tests. It mints only to externally owned project-owner addresses; production ERC-1155 minting to smart-contract receivers is not supported in this implementation. Inspect snekmate API/compatibility before choosing a complete EIP-1155 module. Never claim production compliance without audit/testing.

## Research references

- [EIP-1155](https://eips.ethereum.org/EIPS/eip-1155)
- [Vyper ERC-1155 learning example](https://docs.vyperlang.org/en/latest/vyper-by-example/erc1155.html)
- [Ape testing](https://docs.apeworx.io/ape/stable/userguides/testing.html)
- [snekmate](https://github.com/pcaversaccio/snekmate)

See `docs/NEXT_STEPS.md` for T1–T7 status and limitations.
