# CarbonTrace_TRION — Carbon Credit Registry Evaluation

> **Educational research prototype (IS355).** Token records are not certified real-world carbon credits. The three token designs are experimental-style implementations, **not** audited or guaranteed fully compliant with ERC standards. This repository reports local experimental measurements; it is not a production registry.

**Week 5 report.** [PDF](paper/final/9T72NK_TRION_IS355_Week5_Report.pdf) · [Overleaf ZIP](paper/final/9T72NK_TRION_IS355_Week5_Report_LaTeX.zip) · [Submission audit](docs/FINAL_SUBMISSION_AUDIT.md) · [Reproduction instructions](docs/WEEK5_REPRODUCTION.md).

## Research objective

Evaluate the trade-offs between transaction gas, provenance granularity, and data integrity for carbon-credit issuance, transfer, and retirement. The evaluated designs are:

- `contracts/CarbonTrace.vy`: ERC-1155-style multi-token registry (project/batch-level accounting).
- `contracts/CarbonTrace721.vy`: ERC-721-style one-NFT-per-credit baseline (individual token IDs).
- `contracts/CarbonTrace20.vy`: ERC-20-style fungible balances with per-range tracking (not full ERC-20 conformance).
- `baseline/schema.sql`: PostgreSQL registry with transactional updates and audit records (aggregate issuance/retirement baseline).

The ablation contracts `CarbonTraceNoReplay.vy`, `CarbonTraceNoQuota.vy`, and `CarbonTraceNoProvenance.vy` **deliberately disable controls**, for local testing only; never deploy them to a public network.

## Tested environment

| Tool | Version used |
| --- | --- |
| Ubuntu on WSL2 | Local WSL environment |
| Python | 3.12.16 |
| eth-ape | 0.8.55 |
| ape-vyper | 0.8.13 |
| Vyper | 0.4.3 |
| PostgreSQL | 16.16 (Docker-based local instance) |
| psycopg / psycopg-binary | 3.3.9 |
| GNU Make | 4.4.1 |

Direct Python package versions are documented in `requirements-blockchain.txt`; this is not a complete transitive lockfile. `ape-config.yaml` configures Vyper 0.4.3.

## Installation (Ubuntu WSL)

Open an **Ubuntu WSL** shell, not the `docker-desktop` distribution. In a fresh checkout:

```bash
sudo apt update
sudo apt install -y make python3-venv
python3 -m venv .venv-ape
source .venv-ape/bin/activate
python -m pip install -e .
python -m pip install -r requirements-blockchain.txt
ape compile
```

If `pip` is unavailable in your Ubuntu virtual environment, install `uv` using its official instructions and use `uv pip install --python .venv-ape/bin/python -e .` and `uv pip install --python .venv-ape/bin/python -r requirements-blockchain.txt`. Exact Python 3.12 availability varies by Ubuntu release. The local Ape test provider must be configured; commands below assume the provider used for the recorded runs is available.

## Tests

```bash
make help
make test
```

The explicit test suite covers the three registry baselines, data processing, traceability, gas-limit stress tests, and ablation tests. At the recorded checkpoint, **25/25 tests passed**. See `results/raw/T7_full_test_suite.xml` for recorded evidence. Passing tests are not a security audit.

## Dataset and provenance

The real-data case study uses the Berkeley Carbon Trading Project's **Voluntary Registry Offsets Database, August 2026 edition** (workbook: `Voluntary-Registry-Offsets-Database--v2026-08.xlsx`). Obtain the original workbook from the [Berkeley Carbon Trading Project](https://gspp.berkeley.edu/berkeley-carbon-trading-project/offsets-database); it is **not bundled** in this repository. Put it in `data/raw/` only after verifying the file/version and headers.

Recorded source-workbook SHA-256 (verify against the exact August 2026 file):

```text
cda76b917a574713d040ea27a5098cd77f14f33bc87aa9dfafaf87a3f329cd88
```

On Linux/WSL:

```bash
sha256sum data/raw/Voluntary-Registry-Offsets-Database--v2026-08.xlsx
python scripts/04_prepare_berkeley.py
```

The prepared 100-project input is `data/processed/berkeley_replay_manifest.csv`. See `docs/BERKELEY_MAPPING.md` and the eligibility summary for selection rules and limitations. Berkeley source totals enable **aggregate state reconstruction**, not a chronological reconstruction of original registry transactions. Synthetic sample data under `data/samples/` is separate and must not be described as real Berkeley evidence.

## Recorded experiments and reproducing them

| Stage | Method | Evidence |
| --- | --- | --- |
| T3 | Functional and data tests | `results/raw/` |
| T4 | Cross-design gas, repeated runs, traceability | `results/evaluation/cross_design/`, `results/tables/` |
| T5 | Gas feasibility and controlled failure tests | `results/tables/T5_*`, `tests/test_gas_limits.py` |
| T6 | PostgreSQL replay, constraints, latency and reconciliation | `results/baseline/`, `results/tables/T6_*` |
| T7 | Evidence audit, ablation, research findings | `results/RESULTS_MANIFEST.csv`, `results/tables/T7_*` |

Rebuild the historical derived tables in a disposable checkout:

```bash
make tables
make results
make verify
```

`make results` also refreshes the historical evidence manifest. `make verify` compares SHA-256 checksums against the saved manifest. For the Week 5 paper analysis, use `make report-results` in a disposable checkout and see the [Week 5 commands](docs/WEEK5_REPRODUCTION.md). Both analysis targets work from saved data without chain or database execution.

To produce a new cross-design gas measurement in a correctly configured Ape local environment:

```bash
CARBONTRACE_SIZES=1,100 ape run benchmark_designs
```

For the three workload sizes (with ERC-721 at N=10,000 deliberately marked not measured):

```bash
CARBONTRACE_SIZES=1,100,10000 ape run benchmark_designs
```

**Warning:** rerunning benchmarks may overwrite recorded CSVs. Archive existing evidence before running fresh measurements. Repeated-gas study script and run configuration are in `scripts/benchmark_designs_repeated.py` and `results/evaluation/cross_design/repeated/` if present in your checkout.

## PostgreSQL baseline (local Docker)

A local PostgreSQL 16 server is used for the database baseline. The recorded example exposed a test container on `127.0.0.1:55432`. Use your own test credentials and keep `DATABASE_URL` out of Git history:

```bash
# Start an EXISTING container, if it is stopped:
docker start carbontrace-postgres
# Set DATABASE_URL for that container in your shell (do not commit it).
python baseline/run_berkeley_baseline.py
python baseline/test_postgres_robustness.py
python baseline/evaluate_postgres.py
```

`run_berkeley_baseline.py` requires the prepared Berkeley manifest and PostgreSQL schema. Running it again can encounter duplicate IDs or preexisting state depending on implementation; use a **separate clean test database** for a fresh replay. The database robustness tests use rollback, and the analytical script reads previously exported CSVs.

## Selected recorded findings

- ERC-1155-style lifecycle gas: **299,151** (N=1), **299,163** (N=100), **299,187** (N=10,000).
- ERC-721-style lifecycle gas: **269,693** (N=1), **20,197,460** (N=100); **N=10,000 not measured**.
- ERC-20 range-style lifecycle gas: **459,532** (N=1), **459,532** (N=100), **459,568** (N=10,000).
- The repeated benchmark used five runs per recorded N=1/N=100 configuration; the local gas measurements had **zero observed standard deviation**.
- Berkeley PostgreSQL replay matched the ERC-1155 aggregate totals across **100 projects**, **51,958,796 issued**, **31,450,405 retired**, and **20,508,391 remaining** credits.
- PostgreSQL mean project transaction duration (including commit) was **3.832 ms** in the recorded sequential local run.
- Ablation tests supported the role of replay protection, quota checks, and project–batch binding in the specifically tested misuse scenarios.

## Interpretation and limitations

- **Gas is not latency.** PostgreSQL statement timings and EVM gas usage must not be compared as if they have the same units or scope.
- ERC-721 uses one NFT per credit; ERC-1155 batches quantities per token ID; ERC-20-style stores balances per range. Differences in provenance functionality are part of the observed trade-off.
- The historical block feasibility CSV contains N=10,000 ERC-721 projections. The completion archive measures that workload across 300 local blocks and preserves both results with separate evidence labels.
- The controlled local EVM does not model real-world network congestion, public-chain confirmation time, finality, reorg effects, or mainnet cost variability.
- Aggregate reconstruction from Berkeley totals does not establish individual environmental quality, ownership history, or chronological event authenticity.
- No comprehensive EIP-conformance, security audit, matched PostgreSQL-versus-chain throughput experiment, or production deployment is claimed.

See `results/DEVIATIONS.md`, `results/tables/T7_threats_to_validity.md`, and `results/tables/T7_research_findings.csv` for evidence limitations and research interpretations.

## Reproducibility checklist

1. Checkout the recorded repository revision and create an isolated Python environment.
2. Install pinned direct requirements and compile with Vyper 0.4.3.
3. Run `make test` and inspect the JUnit XML.
4. Use `make verify` to confirm saved-evidence integrity before regenerating outputs.
5. Run `make results` to regenerate derived tables; then `make verify` again.
6. For fully fresh experiments, separately prepare the Berkeley workbook, local EVM, and PostgreSQL test database; record new environment details, logs, manifest and hashes.

**Do not create the final `v1.0-report` tag until the LNCS paper, slides, README, results, and clean-checkout test have been reviewed.**

## Week 5 completion archive

The experiment completion work is archived separately under `results/completion/`. The benchmark and scenario descriptions above refer to the earlier evidence snapshot. The completion archive adds the registered functional, replay, reorganization and prepared-load runs, plus local dashboard tests and a measured 10,000-credit lifecycle.

See the [completion matrix](docs/WEEK5_COMPLETION_MATRIX.md), [local reproduction guide](docs/WEEK5_REPRODUCTION.md), and [validated analysis](results/completion/analysis-002/verdicts.json). Sepolia confirmation latency remains unmeasured under the local-only scope.
