# Research experiments — implementation checklist

**Before any real replay**: M0 actual Berkeley header inspection + `BERKELEY_MAPPING.md`, sample eligibility and source digest. Download Zenodo separately if available.

- T1: same valid/invalid cases for competent PostgreSQL and EVM; roles in DB baseline must be added first.
- T2-01: restart/duplicate RPC page resilience; existing offline dedup test is only a precursor.
- T2-02/T5: 1/10/100 true batched operations; storage cold vs warm and event shape. **The demo does not yet benchmark batch gas.**
- T2-03: 2-block local reorg (canonical block hash + removed logs); not implemented. Do not claim passed.
- T3: valid/reject function tests under Ape. Basic tests included; add full function coverage.
- T4: 5+ abuse/negative cases; key compromise, duplicate source, over-quota, over-retirement, receiver hooks.
- T5: gas by size (10 distinct inputs/config), 30 issue and 30 retire Sepolia receipts over 2 time windows if funded. Testnet ETH is not real ETH.
- T6: 3 fresh end-to-end workflows with real UI (UI not yet implemented).
- T7: second-source robustness after Zenodo is downloaded; otherwise synthetic fallback clearly labeled.

**State/supply invariant:** `token_supply[id] == issued[id] - retired[id] == sum(balanceOf(holder,id) for every holder in the full canonical transfer-event-derived set)`. This requires a *complete* holder set and handling reorgs before claiming event coverage = 100%.

**Quota semantics:** one aggregate reconstruction row -> verified issued total becomes the *maximum lifetime minted* in the demo; real production quotas would need vintage/issuance-period governance.

**Governance limitations:** PAUSED/REVOKED are out of scope here. External registry double counting and dishonest verification are not solved by blockchain.
