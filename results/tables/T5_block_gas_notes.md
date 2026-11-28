# T5.1 — Local block gas feasibility (not a gas-limit failure test)

- Local connected chain latest block gas limit: **30,029,122 gas**.
- Source: `results/evaluation/cross_design/gas_summary.csv` from the existing cross-design benchmark.
- ERC-1155 and ERC-20-range at N=10,000 are **measured** (one transaction per operation).
- ERC-721 at N=10,000 is **not measured**: total gas is a **linear projection** from the measured N=100 workload, multiplying total gas by 100. The projected count is 10,000 transactions **per operation**, not one giant transaction.
- A workload's **aggregate** gas exceeding one block's gas limit does **not** prove an individual transaction would revert, or that a workload cannot execute across multiple blocks.
- For measured one-transaction operations, comparing receipt gas with the connected chain's block gas limit checks only this local configuration. It does not demonstrate real-world mainnet capacity or a failing out-of-gas case.
- A genuine block-gas-limit experiment requires deliberately constructing a specific transaction that exceeds the applicable limit and recording its failure and provider configuration. No such experiment is performed by this script.
- This comparison excludes deployment, registration, approval, cross-block ordering, network congestion, calldata compression, transaction base fees and serial-level proof costs.
- Baseline contracts are experimental-style, not complete standard-compliant ERC implementations.
