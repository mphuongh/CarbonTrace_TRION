"""Deterministic validation/normalization. No implicit acceptance of Berkeley columns."""
from __future__ import annotations
import csv, hashlib, json, re
from pathlib import Path

FIELDS = ('source_id', 'registry', 'project_id', 'vintage', 'unit', 'issued', 'retired', 'status')
RULES = {
    'E01': 'missing source/registry/project identifier',
    'E02': 'unsupported or unverified physical unit',
    'E03': 'retired exceeds issued',
    'E04': 'missing or non-numeric quantity',
    'E05': 'negative quantity',
    'E06': 'zero issued quantity (not replayable)',
    'E07': 'duplicate canonical key',
    'E08': 'fractional or adjusted quantity without source-approved policy',
    'E09': 'missing vintage when vintage granularity is required',
    'E10': 'invalid / unsupported registry status',
    'E11': 'token ID collision between different canonical keys',
}


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, fieldnames):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def source_digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _integer(text):
    val = str(text or '').strip().replace(',', '')
    if not re.fullmatch(r'\d+', val):
        if re.fullmatch(r'-\d+', val):
            return None, 'E05'
        if re.fullmatch(r'\d+\.\d+', val):
            return None, 'E08'
        return None, 'E04'
    return int(val), None


def normalize(records, source_hash, max_projects=100, strict_vintage=True):
    """Return accepted and rejected rows. Exclusion occurs before selection.

    This is a pre-registered, deliberately strict *demo* interpretation of quantities.
    Confirm unit, vintage and registry status meanings against the real source before use.
    """
    accepted, rejected = [], []
    keys, ids = set(), {}
    stable = sorted(enumerate(records), key=lambda x: tuple(str(x[1].get(k, '')).strip().lower() for k in ('source_id','registry','project_id','vintage')) + (x[0],))
    for row_index, row in stable:
        src, reg, pid = [str(row.get(k, '') or '').strip() for k in ('source_id','registry','project_id')]
        vintage = str(row.get('vintage', '') or '').strip()
        unit = str(row.get('unit', '') or '').strip()
        status = str(row.get('status', '') or '').strip().lower()
        reasons = []
        if not src or not reg or not pid: reasons.append('E01')
        if unit not in ('tCO2e', 'tCO₂e'): reasons.append('E02')
        if strict_vintage and not re.fullmatch(r'\d{4}', vintage): reasons.append('E09')
        if status not in ('issued','active','registered'): reasons.append('E10')
        issued, ierr = _integer(row.get('issued'))
        retired, rerr = _integer(row.get('retired'))
        if ierr: reasons.append(ierr)
        if rerr: reasons.append(rerr)
        if issued is not None and retired is not None:
            if retired > issued: reasons.append('E03')
            if issued == 0: reasons.append('E06')
        canonical = '|'.join((src.lower(), reg.lower(), pid.lower(), vintage))
        if canonical in keys: reasons.append('E07')
        # 256-bit deterministic digest; no truncation. Python SHA3 differs from Ethereum Keccak,
        # so use ID as hex source_key fingerprint here and derive EVM ID in replay via Web3.keccak.
        fingerprint = hashlib.sha256(canonical.encode()).hexdigest()
        if fingerprint in ids and ids[fingerprint] != canonical: reasons.append('E11')
        if reasons:
            rejected.append({'row_index': row_index+2, 'source_id': src, 'registry': reg, 'project_id': pid, 'vintage': vintage,
                             'reason_codes': '|'.join(sorted(set(reasons)))})
            continue
        keys.add(canonical)
        ids[fingerprint] = canonical
        if len(accepted) < max_projects:
            accepted.append({'source_id': src, 'registry': reg, 'project_id': pid, 'vintage': vintage,
                             'unit': 'tCO2e', 'issued': issued, 'retired': retired, 'outstanding': issued-retired,
                             'canonical_key': canonical, 'source_sha256': source_hash,
                             'mint_key': hashlib.sha256((canonical+'|issue|aggregate').encode()).hexdigest(),
                             'retire_key': hashlib.sha256((canonical+'|retire|aggregate').encode()).hexdigest()})
    return accepted, rejected


def save_manifest(input_path, out_dir, max_projects=100):
    input_path = Path(input_path)
    out_dir = Path(out_dir)
    rows = read_csv(input_path)
    missing = set(FIELDS) - set(rows[0].keys() if rows else ())
    if missing: raise ValueError('Missing canonical CSV columns: ' + ', '.join(sorted(missing)))
    accepted, rejected = normalize(rows, source_digest(input_path), max_projects)
    write_csv(out_dir/'replay_manifest.csv', accepted, ('source_id','registry','project_id','vintage','unit','issued','retired','outstanding','canonical_key','source_sha256','mint_key','retire_key'))
    write_csv(out_dir/'rejected_manifest.csv', rejected, ('row_index','source_id','registry','project_id','vintage','reason_codes'))
    report = {'input_file': str(input_path), 'input_sha256': source_digest(input_path), 'input_rows':len(rows), 'eligible_selected':len(accepted), 'rejected_rows':len(rejected), 'max_projects':max_projects,
              'rules':RULES, 'mode':'aggregate-state reconstruction; NOT chronological history', 'source_verified': False}
    (out_dir/'quality_report.json').write_text(json.dumps(report,indent=2), encoding='utf-8')
    return report
