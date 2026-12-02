# Deviations and limitations (T7.1 draft)

## Known deviations

- ERC-721 at N=10,000 was **not measured**; T5.1 projections are not observed receipts.
- ERC-1155 and ERC-20 serial-range measure quantities within token IDs/ranges, not individual tonne identities.
- ERC-721 and ERC-20 baselines are experimental **-style** contracts, not fully standard-compliant.
- PostgreSQL SQL latencies and EVM gas use different measurement units and scopes.
- Local EVM does not represent public-network latency or transaction finality.
- Berkeley workbook is intentionally excluded from Git; record its version, download instructions and SHA-256.

## Missing experiment evidence

Review `results/RESULTS_AUDIT.json` and update this section before submitting.
