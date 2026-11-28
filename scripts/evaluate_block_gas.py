"""T5.1: Evidence-based block gas feasibility, not an out-of-gas experiment.

Run: ape run evaluate_block_gas
Reads the measured cross-design gas CSV and queries the connected chain's
latest block gas limit. ERC-721 N=10000 values are explicitly projections.
"""

import csv
from pathlib import Path

from ape import chain

ROOT = Path('results')
INPUT = ROOT / 'evaluation/cross_design/gas_summary.csv'
OUTPUT = ROOT / 'tables/T5_block_gas_feasibility.csv'
NOTES = ROOT / 'tables/T5_block_gas_notes.md'
OPERATIONS = ('issue', 'transfer', 'retire')
DESIGNS = ('ERC1155', 'ERC721', 'ERC20_RANGE')


def load_rows():
    if not INPUT.is_file():
        raise FileNotFoundError(f'Missing benchmark input: {INPUT}')
    with INPUT.open(newline='', encoding='utf-8-sig') as handle:
        records = list(csv.DictReader(handle))
    indexed = {(r['design'], int(r['credits']), r['operation']): r for r in records}
    for design in DESIGNS:
        for operation in OPERATIONS:
            if (design, 100, operation) not in indexed:
                raise ValueError(f'Missing N=100 input for {design} {operation}')
    return indexed


def measured_gas(row):
    if row['status'] != 'measured' or not row['total_gas']:
        return None
    return int(row['total_gas'])


def main():
    data = load_rows()
    limit = int(chain.blocks.head.gas_limit)
    if limit <= 0:
        raise ValueError('Chain returned a non-positive block gas limit')

    rows = []
    for design in DESIGNS:
        for operation in OPERATIONS:
            actual = data.get((design, 10000, operation))
            if actual is not None and measured_gas(actual) is not None:
                tx_count = int(actual['tx_count'])
                total = measured_gas(actual)
                if tx_count != 1:
                    raise ValueError(f'Expected one tx at N=10000 for {design} {operation}')
                status = 'measured'
                per_tx = total
                verdict = 'observed_receipt_gas_within_block_limit' if total <= limit else 'unexpected_above_block_limit'
            else:
                baseline = data[(design, 100, operation)]
                baseline_gas = measured_gas(baseline)
                baseline_txs = int(baseline['tx_count'])
                if design != 'ERC721' or baseline_gas is None or baseline_txs != 100:
                    raise ValueError(f'Insufficient measured basis for {design} {operation}')
                # One NFT per credit. Mean gas per tx is from 100 measured transactions.
                # This is NOT an empirical measurement at N=10000.
                status = 'projected_from_N100'
                tx_count = 10000
                total = baseline_gas * 100  # 10000 / 100
                per_tx = round(baseline_gas / 100, 2)
                verdict = 'not_tested_at_N10000'

            rows.append({
                'design': design,
                'credits': 10000,
                'operation': operation,
                'evidence_status': status,
                'transaction_count': tx_count,
                'total_gas': total,
                'gas_per_transaction': per_tx,
                'local_block_gas_limit': limit,
                'total_gas_over_block_limit_ratio': round(total / limit, 6),
                'single_tx_assessment': verdict,
            })

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    note = f'''# T5.1 — Local block gas feasibility (not a gas-limit failure test)\n\n- Local connected chain latest block gas limit: **{limit:,} gas**.\n- Source: `{INPUT}` from the existing cross-design benchmark.\n- ERC-1155 and ERC-20-range at N=10,000 are **measured** (one transaction per operation).\n- ERC-721 at N=10,000 is **not measured**: total gas is a **linear projection** from the measured N=100 workload, multiplying total gas by 100. The projected count is 10,000 transactions **per operation**, not one giant transaction.\n- A workload's **aggregate** gas exceeding one block's gas limit does **not** prove an individual transaction would revert, or that a workload cannot execute across multiple blocks.\n- For measured one-transaction operations, comparing receipt gas with the connected chain's block gas limit checks only this local configuration. It does not demonstrate real-world mainnet capacity or a failing out-of-gas case.\n- A genuine block-gas-limit experiment requires deliberately constructing a specific transaction that exceeds the applicable limit and recording its failure and provider configuration. No such experiment is performed by this script.\n- This comparison excludes deployment, registration, approval, cross-block ordering, network congestion, calldata compression, transaction base fees and serial-level proof costs.\n- Baseline contracts are experimental-style, not complete standard-compliant ERC implementations.\n'''
    NOTES.write_text(note, encoding='utf-8')

    print(f'Latest local block gas limit: {limit:,}')
    print('Design       Operation   Evidence                Tx count       Total gas')
    for r in rows:
        print(f"{r['design']:<12} {r['operation']:<11} {r['evidence_status']:<23} {r['transaction_count']:>8,} {r['total_gas']:>15,}")
    print(f'\nSaved: {OUTPUT}')
    print(f'Saved: {NOTES}')
    print('IMPORTANT: ERC721 N=10000 values are projections, NOT measured gas.')


if __name__ == '__main__':
    main()
