# CarbonTrace Cross-Design Evaluation — Preliminary

Source: `results/evaluation/cross_design/gas_summary.csv` (existing measurements).

## Lifecycle gas by workload

| Credits | Design | Issue | Transfer | Retire | Total gas | Transactions | Status |
|---:|---|---:|---:|---:|---:|---:|---|
| 1 | ERC1155 | 171707 | 51123 | 76321 | 299151 | 3 | measured |
| 1 | ERC721 | 145709 | 29243 | 94741 | 269693 | 3 | measured |
| 1 | ERC20_RANGE | 265069 | 73841 | 120622 | 459532 | 3 | measured |
| 100 | ERC1155 | 171707 | 51123 | 76333 | 299163 | 3 | measured |
| 100 | ERC721 | 11185004 | 2924288 | 6088168 | 20197460 | 300 | measured |
| 100 | ERC20_RANGE | 265069 | 73841 | 120622 | 459532 | 3 | measured |
| 10000 | ERC1155 | 171707 | 51135 | 76345 | 299187 | 3 | measured |
| 10000 | ERC721 |  |  |  |  |  | not_measured |
| 10000 | ERC20_RANGE | 265081 | 73853 | 120634 | 459568 | 3 | measured |

## Gas savings for ERC-1155 relative to comparator

| Credits | Comparator | Saving (%) | Status |
|---:|---|---:|---|
| 1 | ERC721 | -10.92 | observed_single_configuration |
| 1 | ERC20_RANGE | 34.9 | observed_single_configuration |
| 100 | ERC721 | 98.52 | observed_single_configuration |
| 100 | ERC20_RANGE | 34.9 | observed_single_configuration |
| 10000 | ERC721 |  | not_measured |
| 10000 | ERC20_RANGE | 34.9 | observed_single_configuration |

## Interpretation / limitations

- These are gas measurements on the educational implementations, not standard-compliant implementation benchmarks.
- The same total quantity of credits is processed, but transaction granularity and traceability differ substantially.
- A row of 100 ERC-721 credits requires 100 NFTs for each operation; ERC-1155 and ERC-20 range use one aggregate transaction per operation.
- ERC-721 at 10,000 is `not_measured`, NOT a measured out-of-gas or block-gas-limit result. Do not extrapolate without labeling projection.
- The source summary does not establish independent repeats or gas variance; n=1 configuration per size/design unless separate run logs prove otherwise. No CI or statistical significance is claimed.
- Setup/deploy/register/approve gas is excluded from operation totals; compare this separately if relevant.
- Traceability notes are architectural inspection, not an executed per-tonne tracing accuracy test.
- Per the Week 4 test plan, PostgreSQL baseline is still a separate comparator and cannot be replaced by cross-token comparisons.

## Traceability inspection

- **ERC721** — individual token ID (one credit/NFT). educational ERC-721-style contract; full token-level history requires complete event indexing; no full ERC-721 conformance
- **ERC1155** — token ID + aggregate credit amount. units inside one token ID are fungible; cannot identify unique individual tonne serials
- **ERC20_RANGE** — issuance range + quantity per holder. partial transfers preserve source range attribution, but not exact sub-serial allocation; not fully ERC-20 compliant
