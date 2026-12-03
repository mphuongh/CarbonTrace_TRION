# CarbonTrace_TRION v1.0-report

Proposed annotated tag `v1.0-report`, titled **IS355 Week 5 research report**. Base experiment commit `342c3a23698b4e65d1ae8a86d9f917979477ef0a`.

## Release description

This snapshot packages the Week 5 study of gas and provenance across ERC-1155-style, ERC-721-style and ERC-20 serial-range registries with a PostgreSQL accounting baseline. It includes the instructor LNCS report, both result catalogs, receipts, analysis and the original Week 4 hypothesis decisions.

- Three paired SQL/EVM configurations agreed across 36 cases. Three fresh Berkeley replays reconstructed all 100 project rows per run. Three controlled two-block replacements recovered canonical logs and balances.
- Median mint and retire gas differed by 0% across the matched loads of 1, 10 and 100 prepared batch IDs. All four hypotheses were supported under the registered local criteria.
- The 10,000-credit NFT lifecycle measured 2,012,966,000 gas across 30,000 transactions and 300 local blocks. The batch and range comparators measured 299,187 and 459,568 gas. The older NFT projection remains archived.
- The results concern local execution. Sepolia confirmation latency remains unmeasured. See the reproducibility guide for the external workbooks and exact hashes.

[Final audit](FINAL_SUBMISSION_AUDIT.md) · [Reproduction guide](WEEK5_REPRODUCTION.md) · [Completion matrix](WEEK5_COMPLETION_MATRIX.md)

## Tag target and approval

The approved submission commit must contain the audited evidence and group-approved source. The base commit predates the completion archive. Confirm the Credits statements before freezing the target. Record its seven-character evidence revision in the delivered report and slides.

A commit ID depends on its contents. To cite the tagged evidence commit in the exported PDF, freeze the approved repository commit first. Insert its seven-character SHA in the release copy of the LaTeX source and build the matching PDF and ZIP for the release assets. Keep the exact delivered LaTeX source with those assets. If the instructor also requires byte-identical PDF and ZIP inside the tagged commit, confirm which preceding evidence revision the report may cite before creating the tag.

After explicit publication approval, verify the name is unused locally and remotely. Create the annotated tag on the approved full SHA and attach the checksummed PDF and matching ZIP when publishing. The notes describe the proposed release for review.
