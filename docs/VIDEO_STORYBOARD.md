# CarbonTrace_TRION — 7–8 Minute Video Demonstration Storyboard

**Target Audience:** IS355 Blockchain Technology University Lecturers  
**Total Duration:** ~7 minutes 30 seconds  
**Preparation:** Run `./demo/start_demo.sh` and open `http://127.0.0.1:5173`. If you have practiced earlier, click **Reset Demo** before recording so Projects #101, #102, and #103 are in their clean initial state.

---

## Stage 1 — Introduction & Overview Dashboard (0:00 – 1:15)

- **Screen:** **Overview Dashboard** (`http://127.0.0.1:5173`)
- **Visual Focus:**
  - Top bar showing `Anvil Local EVM · Chain 31337` and the deployed `CarbonTrace.vy` contract address.
  - KPI cards: `3 Registered Projects` (`2 approved · 1 pending`), `33,000 Total Issued`, `5,000 Retired`, `28,000 Remaining`.
  - *Issuance vs. Retirement by Project* bar chart and *Project Status Distribution* donut chart.
  - *Recent Blockchain Transactions* table at the bottom.
- **Narration Points:**
  - Introduce the IS355 research project: *"Evaluating Gas and Provenance Trade-offs in Blockchain Carbon-Credit Registries."*
  - Explain that this is an educational prototype running on a real local Anvil EVM with our Vyper 0.4.3 `CarbonTrace.vy` contract—not mocked numbers.
  - Point out the green **Live On-Chain State (Anvil)** badge and the disclaimer that tokens are simulated research credits.

---

## Stage 2 — Project Registry & Role-Based Governance (1:15 – 2:30)

- **Screen:** Click **Project Registry** in the left sidebar.
- **Actions:**
  1. Show the searchable table of Projects `#101`, `#102`, and `#103` with `source_digest` (`bytes32` SHA/Keccak provenance).
  2. Click **Inspect** on **Project #103 (Central Highlands Solar Microgrid)**, which is **Pending**.
  3. Explain why `approveProject` is restricted to `is_verifier == True` (Account #1).
  4. Approve Project `#103` with Verifier (Account #1) and a quota of `15,000`, or switch to the Lifecycle page to demonstrate it step-by-step.
- **Narration Points:**
  - Highlight separation of duties: Project Owners register projects, Independent Verifiers approve quotas, and Issuers mint credits.

---

## Stage 3 — Live Credit Lifecycle & EVM Guardrails (2:30 – 4:45)

- **Screen:** Click **Credit Lifecycle** in the left sidebar.
- **Actions:**
  1. **Issue Credits (Step 3):** Select Project `#101`, Token `10101`, Amount `1,000`, Signer `Account #2 (Issuer)`. Click **Execute ISSUE TRANSACTION**.
     - Point out the green confirmation banner: real `tx_hash`, `block_number`, `gas_used`, and emitted `TransferSingle` + `CreditsIssued` events.
  2. **Transfer Credits (Step 4):** Transfer `500` credits from `Account #3 (Owner A)` to `Account #5 (Buyer)`. Show the live *Token Balances* panel updating immediately.
  3. **Retire Credits (Step 5):** Switch signer to `Account #5 (Buyer)` and retire `250` credits. Explain permanent supply burn (`token_supply` decreases, `projects[id].retired` increases).
  4. **Guardrail / Revert Demonstrations:** Click the three red guardrail buttons on the right:
     - *Unauthorized Issuance (Account #6 Outsider)* → Show real EVM revert `"not issuer"`.
     - *Over-Quota Issuance (999,999 on #102)* → Show real EVM revert `"over quota"`.
     - *Replay Key Reuse* → Show real EVM revert `"replay"`.
- **Narration Points:**
  - Emphasize that every write is a real signed EVM transaction on Anvil—no simulated writes—and that smart contract invariants enforce access control, quota caps, and replay protection on-chain.

---

## Stage 4 — Transaction & Audit Explorer (4:45 – 5:30)

- **Screen:** Click **Tx & Audit Explorer** in the left sidebar.
- **Actions:**
  1. Filter by Event Type (`CreditsIssued`, `CreditsRetired`, `TransferSingle`) and by Project ID (`101`).
  2. Point out the blue **Event-Derived Audit Trail vs. Direct Contract-State Reads** banner.
- **Narration Points:**
  - Explain the architectural distinction between historical event logs (provenance) and authoritative storage reads (`readProject`, `balanceOf`).

---

## Stage 5 — Berkeley Data & PostgreSQL Reconciliation (5:30 – 6:20)

- **Screen:** Click **Berkeley Reconciliation** in the left sidebar.
- **Visual Focus:**
  - Amber **Archived Research Evidence (Read-Only)** badge.
  - 100-project totals: **100/100 verified**, **51,958,796 issued**, **31,450,405 retired**, **20,508,391 remaining**.
  - *T6 PostgreSQL vs. ERC-1155 Consistency Checks* table showing exact match across all 4 metrics.
  - Scroll/search the 100-project Berkeley table.
- **Narration Points:**
  - Clarify that these are archived Week 4/5 research measurements from the Berkeley Voluntary Registry Offsets Database (v2026-08), kept strictly separate from live Anvil totals.

---

## Stage 6 — Research & Gas Analytics + Conclusion (6:20 – 7:30)

- **Screen:** Click **Gas & Research Analytics** in the left sidebar.
- **Visual Focus:**
  - Three N=10,000 summary cards:
    - **ERC-1155-style:** `299,187 gas` (3 tx, **99.985% savings** vs. ERC-721)
    - **ERC-20 serial-range:** `459,568 gas` (3 tx)
    - **ERC-721-style:** `2,012,966,000 gas` (30,000 tx, measured across 300 local blocks)
  - Toggle the Y-axis between **Logarithmic (Log10)** and **Linear** to illustrate the 6,728× gas difference.
  - Briefly show the *Provenance Granularity Trade-Offs (T4)* table and *Research Findings (T7)*.
- **Narration Points:**
  - Conclude with the core research takeaway: ERC-721 provides per-credit NFT identity at O(N) transaction and gas cost, whereas ERC-1155 batching achieves O(1) gas scaling while preserving project-level provenance and on-chain auditability.
