"""T4.4: Build reproducible charts and tables from measured CarbonTrace CSVs.

Run from project root: python scripts/build_t4_results.py
Requires: matplotlib (pip install matplotlib)
No invented measurements. Does not overwrite original experiment CSVs.
"""
from __future__ import annotations

import csv
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'results/evaluation/cross_design/repeated/summary_statistics.csv'
SINGLE_SOURCE = ROOT / 'results/evaluation/cross_design/gas_summary.csv'
OUT_TABLES = ROOT / 'results/tables'
OUT_FIGURES = ROOT / 'results/figures'
ORDER = ('ERC1155', 'ERC721', 'ERC20_RANGE')
OPS = ('issue', 'transfer', 'retire')
LABELS = {'ERC1155': 'ERC-1155', 'ERC721': 'ERC-721', 'ERC20_RANGE': 'ERC-20 ranges'}


def read_csv(path: Path):
    with path.open(newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def save_csv(path: Path, fields: list[str], rows: list[dict]):
    with path.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def parse_val(row, key):
    val = row.get(key, '')
    return float(val) if val not in ('', None) else None


def main():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    if not SOURCE.is_file():
        raise SystemExit(f'Missing repeated results: {SOURCE}')
    OUT_TABLES.mkdir(parents=True, exist_ok=True)
    OUT_FIGURES.mkdir(parents=True, exist_ok=True)

    rows = read_csv(SOURCE)
    known = {}
    for r in rows:
        if r.get('status') != 'measured':
            continue
        key = (r['design'], int(r['credits']), r['operation'])
        if key in known:
            raise ValueError(f'Duplicate summary row: {key}')
        if key[0] not in ORDER or key[2] not in OPS:
            raise ValueError(f'Unexpected design or operation: {key}')
        known[key] = r
    sizes = sorted({key[1] for key in known})
    if not sizes:
        raise ValueError('No measured data')

    lifecycle = []
    for size in sizes:
        for design in ORDER:
            group = [known.get((design, size, op)) for op in OPS]
            if any(r is None for r in group):
                continue
            runs = {int(r['n_runs']) for r in group}
            if len(runs) != 1:
                raise ValueError(f'Mismatched repetition count: {design}, {size}')
            total = sum(float(r['mean_total_gas']) for r in group)
            lifecycle.append({
                'design': design,
                'credits': size,
                'n_runs': runs.pop(),
                'mean_issue_gas': round(float(group[0]['mean_total_gas']), 4),
                'mean_transfer_gas': round(float(group[1]['mean_total_gas']), 4),
                'mean_retire_gas': round(float(group[2]['mean_total_gas']), 4),
                'mean_lifecycle_gas': round(total, 4),
                'mean_lifecycle_gas_per_credit': round(total / size, 6),
            })
    lifecycle_fields = ['design', 'credits', 'n_runs', 'mean_issue_gas', 'mean_transfer_gas', 'mean_retire_gas', 'mean_lifecycle_gas', 'mean_lifecycle_gas_per_credit']
    save_csv(OUT_TABLES / 'T4_lifecycle_gas.csv', lifecycle_fields, lifecycle)

    stat_fields = ['design', 'credits', 'operation', 'status', 'n_runs', 'mean_total_gas', 'sd_total_gas', 'ci95_low', 'ci95_high', 'min_total_gas', 'max_total_gas', 'mean_gas_per_credit', 'tx_per_run']
    save_csv(OUT_TABLES / 'T4_operation_statistics.csv', stat_fields, rows)

    # Focused chart for 100-credit workload if provided.
    data100 = {r['design']: r for r in lifecycle if r['credits'] == 100}
    if len(data100) == 3:
        fig, ax = plt.subplots(figsize=(9, 5))
        x = list(range(3))
        values = [float(data100[d]['mean_lifecycle_gas']) for d in ORDER]
        bars = ax.bar(x, values)
        ax.set_xticks(x, [LABELS[d] for d in ORDER])
        ax.set_ylabel('Total gas (issue + transfer + retire)')
        ax.set_title('100 carbon credits: measured lifecycle gas')
        ax.bar_label(bars, labels=[f'{v:,.0f}' for v in values], padding=4)
        ax.set_ylim(0, max(values) * 1.17)
        fig.tight_layout()
        fig.savefig(OUT_FIGURES / 'T4_total_gas_100.png', dpi=180)
        plt.close(fig)

    # Log scale avoids visually flattening ERC-1155/20 at N=100.
    if len(sizes) >= 2:
        fig, ax = plt.subplots(figsize=(9, 5))
        for design in ORDER:
            matched = sorted((r for r in lifecycle if r['design'] == design), key=lambda r: r['credits'])
            if matched:
                ax.plot([r['credits'] for r in matched], [r['mean_lifecycle_gas_per_credit'] for r in matched], marker='o', label=LABELS[design])
        ax.set_xscale('log')
        ax.set_yscale('log')
        ax.set_xlabel('Credits processed per run (log scale)')
        ax.set_ylabel('Gas per credit, complete lifecycle (log scale)')
        ax.set_title('Measured gas efficiency by workload')
        ax.legend()
        ax.grid(True, alpha=0.25)
        fig.tight_layout()
        fig.savefig(OUT_FIGURES / 'T4_gas_per_credit.png', dpi=180)
        plt.close(fig)

    # Descriptive capabilities; do not treat a design-level assessment as automated test evidence.
    traceability = [
        {'design': 'ERC1155', 'project_linkage': 'batch_to_project', 'holder_tracking': 'balance_per_token_id', 'retirement_tracking': 'amount_per_token_id', 'individual_credit_identity': 'no'},
        {'design': 'ERC721', 'project_linkage': 'token_to_project', 'holder_tracking': 'owner_per_token', 'retirement_tracking': 'burn_plus_event', 'individual_credit_identity': 'yes'},
        {'design': 'ERC20_RANGE', 'project_linkage': 'range_to_project', 'holder_tracking': 'balance_per_range', 'retirement_tracking': 'amount_per_range', 'individual_credit_identity': 'no'},
    ]
    save_csv(OUT_TABLES / 'T4_traceability_capabilities.csv', list(traceability[0]), traceability)

    readme = OUT_TABLES / 'T4_INTERPRETATION.md'
    readme.write_text(
        '# T4 Results — interpretation notes\n\n'
        '- Source: `results/evaluation/cross_design/repeated/summary_statistics.csv`.\n'
        '- Gas totals exclude contract deployment and project setup.\n'
        '- The lifecycle average is the sum of operation means; it does **not** provide a lifecycle confidence interval.\n'
        '- Operation CIs are as reported in the input; they must not be summed to make a lifecycle CI.\n'
        '- Runs are repeated under the same local EVM conditions; SD = 0 does not imply stability on a public chain.\n'
        '- Comparisons use experimental *-style* contracts, not fully standards-compliant reference implementations.\n'
        '- ERC-721 processes one credit per NFT/transaction; ERC-1155 and ERC-20 ranges aggregate quantities.\n'
        '- Traceability table describes implementation capabilities, not external credit authenticity.\n'
        '- N = 10,000 for ERC-721 was not measured; do not report as an out-of-gas failure.\n'
        '- Raw evidence: keep original CSVs and test XML/logs unchanged.\n',
        encoding='utf-8',
    )
    print('T4.4 results prepared')
    for p in sorted((*OUT_TABLES.glob('T4_*'), *OUT_FIGURES.glob('T4_*'))):
        print(' -', p.relative_to(ROOT))


if __name__ == '__main__':
    main()
