# CarbonTrace_TRION v1.0-report

IS355 Week 5 research report. Audited evidence commit `e6c8932fe9db0f0fe91d9b6e4ddbf5c346290ea0`.

## Release description

This snapshot packages the Week 5 study of gas and provenance across ERC-1155-style, ERC-721-style and ERC-20 serial-range registries with a PostgreSQL accounting baseline. It includes the instructor LNCS report, both result catalogs, receipts, analysis and the original Week 4 hypothesis decisions.

- Three paired SQL/EVM configurations agreed across 36 cases. Three fresh Berkeley replays reconstructed all 100 project rows per run. Three controlled two-block replacements recovered canonical logs and balances.
- Median mint and retire gas differed by 0% across the matched loads of 1, 10 and 100 prepared batch IDs. All four hypotheses were supported under the registered local criteria.
- The 10,000-credit NFT lifecycle measured 2,012,966,000 gas across 30,000 transactions and 300 local blocks. The batch and range comparators measured 299,187 and 459,568 gas. The older NFT projection remains archived.
- The results concern local execution. Sepolia confirmation latency (T5-02) remains unmeasured. Some archived configurations record earlier harness hashes whose exact source bytes are unavailable. See the reproducibility guide for the external workbooks and exact hashes.

[Final audit](FINAL_SUBMISSION_AUDIT.md) · [Reproduction guide](WEEK5_REPRODUCTION.md) · [Completion matrix](WEEK5_COMPLETION_MATRIX.md)

## Release assets

- `9T72NK_TRION_IS355_Week5_Report.pdf` — SHA-256 `18bd5e957a13ee1c9bf5e109c9fed8f939cc4c58d8f2794e8135e5be514e14f2`
- `9T72NK_TRION_IS355_Week5_Report_LaTeX.zip` — SHA-256 `0ad7437083bdd5877286820e2121e14e88edf2af3fa4a84faec7aa902624f285`
