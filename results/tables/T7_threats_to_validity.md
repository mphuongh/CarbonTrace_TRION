# T7.3 — Threats to Validity

## Internal validity
- Smart contracts were evaluated on a controlled local EVM.
- Repeated gas measurements produced zero observed standard deviation.
- Experimental variants differ in the functions and provenance granularity they implement.
- Ablation tests evaluate selected invalid operations rather than all possible attacks.

## Construct validity
- Gas measures computational transaction cost, not transaction confirmation latency.
- ERC-721 individual identity differs from ERC-1155 batch balances and ERC-20 range balances.
- Exact individual-credit provenance is not established for the aggregate models.
- Berkeley aggregate records are used to reconstruct state, not historical transaction order.

## External validity
- Results cannot be directly generalized to Ethereum mainnet or other EVM networks.
- Network congestion, gas prices, confirmation times and reorganization behavior were not evaluated by local execution.
- The selected 100 Berkeley projects may not represent the full source dataset.

## Statistical validity
- The repeated benchmark used five runs per measured configuration.
- Identical gas values characterize the controlled executions, not real-world uncertainty.
- ERC-721 N=10000 values are projections, not measurements.

## PostgreSQL comparison
- PostgreSQL and ERC-1155 matched aggregate quantities for 100 projects.
- SQL execution latency and EVM gas are different metrics.
- No equivalent cross-system throughput benchmark has been completed.

## Interpretation
The findings apply to the evaluated implementations, workloads,
test environment and recorded evidence. They do not establish
production security, complete carbon-credit authenticity or
universal superiority of a token standard.
