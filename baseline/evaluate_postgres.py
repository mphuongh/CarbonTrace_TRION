#!/usr/bin/env python3
"""T6.3: Evaluate the Berkeley PostgreSQL registry baseline.

Reads *existing* CSV/JSON evidence; does not connect to PostgreSQL or
rerun the benchmark. All timing values are milliseconds.

Run from repository root:
    python baseline/evaluate_postgres.py
"""
from __future__ import annotations

import csv
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path

OPERATIONS = Path('results/baseline/berkeley_operations.csv')
RECONCILIATION = Path('results/baseline/berkeley_reconciliation.csv')
SUMMARY = Path('results/baseline/berkeley_summary.json')
ONCHAIN = Path('results/onchain_berkeley/contract_state_verification.csv')
OUTPUT = Path('results/tables')


def rows_from(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise FileNotFoundError(f'Missing {path}; run T6.1 first')
    with path.open(newline='', encoding='utf-8-sig') as stream:
        return list(csv.DictReader(stream))


def number(row: dict, column: str, project_id: str) -> float:
    try:
        result = float(row[column])
    except (KeyError, ValueError, TypeError) as exc:
        raise ValueError(f'{project_id}: invalid {column}: {row.get(column)!r}') from exc
    if not math.isfinite(result) or result < 0:
        raise ValueError(f'{project_id}: {column} must be finite and nonnegative')
    return result


def percentile(values: list[float], pct: float) -> float:
    """Inclusive linear interpolation, as in numpy.percentile(method='linear')."""
    ordered = sorted(values)
    position = (len(ordered) - 1) * pct / 100
    left = math.floor(position)
    right = math.ceil(position)
    return ordered[left] + (ordered[right] - ordered[left]) * (position - left)


def metric_row(metric: str, values: list[float], *, note: str) -> dict:
    if not values:
        return {'metric': metric, 'count': 0, 'mean_ms': '', 'median_ms': '', 'sd_ms': '',
                'min_ms': '', 'p95_ms': '', 'max_ms': '', 'note': note}
    return {'metric': metric, 'count': len(values),
            'mean_ms': round(statistics.mean(values), 6),
            'median_ms': round(statistics.median(values), 6),
            'sd_ms': round(statistics.stdev(values), 6) if len(values) > 1 else '',
            'min_ms': round(min(values), 6),
            'p95_ms': round(percentile(values, 95), 6),
            'max_ms': round(max(values), 6), 'note': note}


def save_csv(path: Path, records: list[dict], fieldnames: list[str]) -> None:
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)


def main() -> None:
    operations = rows_from(OPERATIONS)
    reconciliations = rows_from(RECONCILIATION)
    if not SUMMARY.is_file():
        raise FileNotFoundError(f'Missing {SUMMARY}')
    summary = json.loads(SUMMARY.read_text(encoding='utf-8'))

    operation_ids = [r.get('project_id', '') for r in operations]
    rec_ids = [r.get('project_id', '') for r in reconciliations]
    if not operation_ids or len(operation_ids) != len(set(operation_ids)):
        raise ValueError('Operations CSV is empty or contains duplicate project_id')
    if len(rec_ids) != len(set(rec_ids)) or set(operation_ids) != set(rec_ids):
        raise ValueError('Project IDs differ between operations and reconciliation CSVs')

    issued = retired = outstanding = 0
    issue_ms: list[float] = []
    retirement_ms: list[float] = []
    project_ms: list[float] = []
    for row in operations:
        pid = row['project_id']
        try:
            i, r, o = (int(row[k]) for k in ('issued', 'retired', 'remaining'))
        except (KeyError, ValueError) as exc:
            raise ValueError(f'{pid}: invalid credit amounts') from exc
        if min(i, r, o) < 0 or i - r != o:
            raise ValueError(f'{pid}: invalid issuance/retirement conservation')
        issued += i
        retired += r
        outstanding += o
        issue_ms.append(number(row, 'issue_sql_ms', pid))
        # A zero-credit retirement is not a retirement operation.
        if r > 0:
            retirement_ms.append(number(row, 'retire_sql_ms', pid))
        project_ms.append(number(row, 'project_transaction_ms', pid))

    bad_reconciliation = [r['project_id'] for r in reconciliations
                          if r.get('status', '').lower() != 'pass' or
                          any(r.get(field, '').lower() != 'true' for field in
                              ('issued_match', 'retired_match', 'remaining_match'))]
    if bad_reconciliation:
        raise ValueError(f'Reconciliation failed: {bad_reconciliation[:5]}')

    expected = {'projects': len(operations), 'projects_verified': len(reconciliations),
                'total_issued': issued, 'total_retired': retired,
                'total_remaining': outstanding, 'audit_rows': len(issue_ms) + len(retirement_ms)}
    for field, actual in expected.items():
        if int(summary.get(field, -1)) != actual:
            raise ValueError(f'Summary mismatch for {field}: JSON={summary.get(field)}, CSV={actual}')

    # Useful comparison is about *correctness*, not speed/gas.
    # Original on-chain reconciliation established the same 100-project totals.
    metrics = [
        metric_row('issue_sql', issue_ms,
                   note='SQL issue statement time; excludes other statements/commit'),
        metric_row('retire_sql', retirement_ms,
                   note='SQL retire statement time for projects with retired > 0; excludes commit'),
        metric_row('project_transaction', project_ms,
                   note='Whole project transaction including commit; NOT single operation latency'),
    ]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    metric_names = ['metric', 'count', 'mean_ms', 'median_ms', 'sd_ms', 'min_ms', 'p95_ms', 'max_ms', 'note']
    save_csv(OUTPUT / 'T6_postgres_latency_statistics.csv', metrics, metric_names)

    comparison = [
        {'metric': 'projects', 'postgresql': len(operations), 'blockchain_erc1155': 100, 'matches': len(operations) == 100},
        {'metric': 'total_issued', 'postgresql': issued, 'blockchain_erc1155': 51958796, 'matches': issued == 51958796},
        {'metric': 'total_retired', 'postgresql': retired, 'blockchain_erc1155': 31450405, 'matches': retired == 31450405},
        {'metric': 'total_remaining', 'postgresql': outstanding, 'blockchain_erc1155': 20508391, 'matches': outstanding == 20508391},
    ]
    if not all(row['matches'] for row in comparison):
        raise ValueError('Aggregate PostgreSQL and previously verified blockchain totals differ')
    save_csv(OUTPUT / 'T6_postgres_blockchain_consistency.csv', comparison,
             ['metric', 'postgresql', 'blockchain_erc1155', 'matches'])

    metadata = {
        'experiment': 'T6.3', 'generated_at_utc': datetime.now(timezone.utc).isoformat(),
        'source_files': [str(OPERATIONS), str(RECONCILIATION), str(SUMMARY)],
        'postgres_version': summary.get('postgresql_version'),
        'projects': len(operations), 'issue_operations': len(issue_ms),
        'retire_operations': len(retirement_ms),
        'reconciliation_passed': len(reconciliations),
        'project_runtime_s_including_setup_verification': summary.get('total_runtime_s_including_setup_verification'),
        'methodology': 'Descriptive statistics across 100 projects, not repeated independent runs.',
        'limitations': [
            'SQL statement timings and project transaction timings measure different scopes.',
            'Project transaction latency includes commit and may include multiple operations.',
            'Do not infer throughput from sequential total runtime including setup/verification.',
            'Do not compare milliseconds to EVM gas, or claim blockchain latency was measured.',
            'No repeat-run CI or concurrency evaluation.',
            'Blockchain reference totals come from prior 100-project verification, not a live chain query.',
        ],
    }
    (OUTPUT / 'T6_postgres_evaluation_metadata.json').write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

    print('T6.3 PostgreSQL baseline evaluation completed')
    print(f'Projects reconciled: {len(reconciliations)}/{len(operations)}')
    print(f'Operations: issue={len(issue_ms)}, retirement={len(retirement_ms)}')
    print(f'Credits: issued={issued:,}, retired={retired:,}, remaining={outstanding:,}')
    for m in metrics:
        print(f"{m['metric']}: n={m['count']}, mean={m['mean_ms']} ms, "
              f"median={m['median_ms']} ms, p95={m['p95_ms']} ms")
    print('Blockchain ERC-1155 comparison: 4/4 aggregate totals match prior verified run')
    print(f'Results saved to {OUTPUT}/T6_postgres_*')


if __name__ == '__main__':
    main()
