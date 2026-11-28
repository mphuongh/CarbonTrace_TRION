"""Reconstruct supply from unique event records and source manifest."""
import csv
from collections import defaultdict
from pathlib import Path


def read_rows(path):
    with Path(path).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def reconcile(manifest, events):
    totals = defaultdict(lambda: {'mint':0,'retire':0})
    seen = set()
    holders = defaultdict(lambda: defaultdict(int))
    for ev in events:
        identity = (str(ev['chain_id']), str(ev['tx_hash']), str(ev['log_index']))
        if identity in seen: continue
        seen.add(identity)
        tok, amount, kind = str(ev['token_id']), int(ev['amount']), ev['kind']
        assert amount >= 0
        if kind == 'issue':
            totals[tok]['mint'] += amount
            holders[tok][ev['to']] += amount
        elif kind == 'retire':
            totals[tok]['retire'] += amount
            holders[tok][ev['from']] -= amount
        elif kind == 'transfer':
            holders[tok][ev['from']] -= amount
            holders[tok][ev['to']] += amount
        else:
            raise ValueError(f'Unsupported event kind {kind}')
    results = []
    for row in manifest:
        token = str(row['token_id'])
        iss, ret = int(row['issued']), int(row['retired'])
        on_iss, on_ret = totals[token]['mint'], totals[token]['retire']
        supply = sum(holders[token].values())
        results.append({'token_id':token, 'project_id':row['project_id'], 'source_issued':iss,
                        'event_issued':on_iss, 'source_retired':ret, 'event_retired':on_ret,
                        'delta_issued':on_iss-iss, 'delta_retired':on_ret-ret,
                        'event_outstanding':on_iss-on_ret, 'holder_balance_sum':supply,
                        'passed': int(iss==on_iss and ret==on_ret and supply==on_iss-on_ret and all(v>=0 for v in holders[token].values()))})
    return results
