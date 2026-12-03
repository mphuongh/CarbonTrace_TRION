# Reproduce the Week 5 completion experiments

The original evidence remains under `results/`. Each completion command creates a new directory under `results/completion/` and refuses to reuse an ID. The archived IDs and their artifacts are in the [completion matrix](WEEK5_COMPLETION_MATRIX.md). All blockchains and database connections use local fixtures.

## Verify archived evidence without a chain or database

Run from the repository root on Python 3.13.5. These commands use the standard library and read the archives in place.

```powershell
python -B scripts/verify_results_manifest.py
python -B scripts/week5/evaluate.py analysis-001 --verify
python -B scripts/week5/evaluate.py analysis-002 --verify
python -B scripts/week5/audit_submission.py
```

To regenerate the final analysis and active manuscript exhibits from the saved data, install Matplotlib 3.11.2 and ReportLab in the Python environment used for analysis. In a disposable checkout, run `make report-results` or the two commands below. Choose a new analysis ID. The source generator updates the working paper exhibits. The original checksummed results and run directories stay intact. PDF and PNG bytes can vary with toolchain metadata and font versions. Use the archived assets for the exact submission build.

```powershell
python -B scripts/week5/evaluate.py analysis-repro
python -B paper/lncs/build_assets.py --report-only analysis-repro
```

## Environment and input for new runs

- Use Python 3.13.5 and install the [direct experiment pins](../configs/week5_completion_requirements.txt) in a project-local virtual environment. The executed runs used Vyper 0.4.3, web3 7.16.0, eth-tester 0.13.0b1, and Py-EVM 0.12.1b1 on Windows 11. Run-level configuration records the exact detected versions, source file hashes, base Git commit, and machine identifier. The historical artifacts were produced in a different environment.
- Retain `data/processed/berkeley_replay_manifest.csv` and `berkeley_rejected_manifest.csv`. Place the official August 2026 workbook under `data/raw/` with the filename and SHA-256 in the project README. The primary replay only needs the processed manifest. The dashboard and optional mixed sample also inspect the workbook.
- T7 inspects Zenodo v1, DOI `10.5281/zenodo.11175474`. Save the workbook as `data/raw/zenodo-11175474.xlsx`. The publisher records MD5 `0943f2156a72dd8b90f06146c5d9e727`. The archived input SHA-256 is `85534b7cd442bd1b4af8b2ffba10dd3d165700158443620ae848111c82ed84ac`. Its annual flow fields do not supply a comparable lifetime balance, so the registered synthetic schema conditions are kept separate. [Zenodo record and download](https://zenodo.org/records/11175474)
- The paired and dashboard runs used PostgreSQL 18.3. Obtain the PostgreSQL server binaries, including `initdb` and `pg_ctl`, separately. The wrapper starts a dedicated cluster under `.build/experiment-completion/postgres` on `127.0.0.1:55433`, uses disposable per-run schemas, and stops its server. It rejects an unrelated database data directory. Keep that test port free. Install Node and Playwright and point `WEEK5_PLAYWRIGHT` at its module directory. Set `WEEK5_BROWSER` to an installed Chromium-family executable. The archived dashboard reported browser version 158.0.4370.45.
- For the extended lifecycle, unpack pinned Anvil 1.7.1 into the ignored workspace build tree and set `WEEK5_ANVIL` to its executable. The archived Windows x64 npm package is `@foundry-rs/anvil-win32-amd64@1.7.1` with SHA-1 `9f2c0b8a84f32296ea73aead69838e2b5c6c46b0`. The script records the executable SHA-256 and starts a fresh server on an available loopback port with a Prague block limit of 30,029,122 gas. The package can be fetched with `npm pack --ignore-scripts`. [Foundry releases](https://github.com/foundry-rs/foundry/releases)

## Execute and validate

From the repository root, with a Python terminal using the pinned dependencies, run each scenario with a new ID. The PowerShell commands below show Windows paths. Replace the PostgreSQL, Playwright, Edge, and Anvil locations with the corresponding verified local installations.

```powershell
python -B scripts/week5/run.py h3 h3-repro
python -B scripts/week5/run.py h4 h4-repro
python -B scripts/week5/run.py h1 h1-repro
python -B scripts/week5/run.py boundaries boundaries-repro

& scripts/week5/run_with_postgres.ps1 -Stage matched -RunId paired-repro -PgBin 'D:/PostgreSQL/bin'

python -B scripts/week5/run.py h2 h2-repro
$env:WEEK5_PLAYWRIGHT = 'D:/path/to/node_modules/playwright'
$env:WEEK5_BROWSER = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
& scripts/week5/run_with_postgres.ps1 -Stage ui -RunId ui-repro -PgBin 'D:/PostgreSQL/bin'

python -B scripts/week5/run.py extra extra-repro
$env:WEEK5_ANVIL = (Resolve-Path '.build/experiment-completion/anvil/package/bin/anvil.exe').Path
python -B scripts/week5/run.py nft10000 lifecycle-repro

python -B scripts/week5/evaluate.py analysis-repro --h3 h3-repro --h4 h4-repro --h1 h1-repro --paired paired-repro --h2 h2-repro --ui ui-repro --extra extra-repro --lifecycle lifecycle-repro --boundaries boundaries-repro
python -B scripts/week5/evaluate.py analysis-repro --verify
python -B scripts/verify_results_manifest.py
```

The `evaluate.py` command regenerates the completion verdicts, descriptive tables, and the vector and PNG lifecycle figure from archived evidence. It compares receipt totals and block limits for the large workload, verifies the canonical recovery proofs, checks row-level replay, and recomputes gas statistics. Use the verification mode for a read-only checksum check. `make results` is the historical table build and is outside the completion reproduction procedure.

Preserve unexpected failures as separate run directories. Positive completion selectors are explicit in the [analysis metadata](../results/completion/analysis-002/verdicts.json). The archived configurations retain historical source digests even when a later script revision differs. The release includes the consolidated runnable harness. See the [submission audit](FINAL_SUBMISSION_AUDIT.md) for the scope of source-version verification. T5-02 remains unmeasured under the local-only execution scope.
