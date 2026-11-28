# T4 Results — interpretation notes

- Source: `results/evaluation/cross_design/repeated/summary_statistics.csv`.
- Gas totals exclude contract deployment and project setup.
- The lifecycle average is the sum of operation means; it does **not** provide a lifecycle confidence interval.
- Operation CIs are as reported in the input; they must not be summed to make a lifecycle CI.
- Runs are repeated under the same local EVM conditions; SD = 0 does not imply stability on a public chain.
- Comparisons use experimental *-style* contracts, not fully standards-compliant reference implementations.
- ERC-721 processes one credit per NFT/transaction; ERC-1155 and ERC-20 ranges aggregate quantities.
- Traceability table describes implementation capabilities, not external credit authenticity.
- N = 10,000 for ERC-721 was not measured; do not report as an out-of-gas failure.
- Raw evidence: keep original CSVs and test XML/logs unchanged.
