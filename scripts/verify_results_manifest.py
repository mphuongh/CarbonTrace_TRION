#!/usr/bin/env python3
"""Verify an EXISTING results manifest without rewriting it.

Usage (from repository root): python scripts/verify_results_manifest.py

This checks SHA-256 and size for every listed file, verifies no path
escapes the repository, and reports files in evidence roots that are not
in the manifest. It does not prove scientific correctness or reproducibility.
"""
from __future__ import annotations
import csv
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / 'results' / 'RESULTS_MANIFEST.csv'
EVIDENCE_ROOTS = ('raw', 'tables', 'figures', 'evaluation', 'baseline', 'onchain_berkeley')
SUFFIXES = {'.csv', '.json', '.xml', '.md', '.png', '.pdf'}
SKIP = {'RESULTS_MANIFEST.csv', 'RESULTS_AUDIT.json', 'DEVIATIONS.md', '.gitkeep'}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    if not MANIFEST.is_file():
        print('FAIL: results/RESULTS_MANIFEST.csv missing. Run make audit first.')
        return 1
    with MANIFEST.open(newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        required = {'relative_path', 'bytes', 'sha256'}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            print('FAIL: manifest missing required columns')
            return 1
        rows = list(reader)
    failures = []
    paths = set()
    for row in rows:
        relative = row['relative_path']
        path = (ROOT / relative).resolve()
        if path != ROOT and ROOT not in path.parents:
            failures.append(f'path outside repository: {relative}')
            continue
        if relative in paths:
            failures.append(f'duplicate manifest entry: {relative}')
            continue
        paths.add(relative)
        if not path.is_file():
            failures.append(f'missing: {relative}')
            continue
        try:
            expected_size = int(row['bytes'])
        except ValueError:
            failures.append(f'invalid size in manifest: {relative}')
            continue
        if path.stat().st_size != expected_size:
            failures.append(f'size mismatch: {relative}')
        if sha256(path).lower() != row['sha256'].lower():
            failures.append(f'checksum mismatch: {relative}')

    # Match the evidence discovery scope of build_results_manifest.py.
    current = set()
    for root in EVIDENCE_ROOTS:
        base = ROOT / 'results' / root
        if not base.is_dir():
            continue
        for path in base.rglob('*'):
            if path.is_file() and path.suffix.lower() in SUFFIXES and path.name not in SKIP:
                rel_under_results = path.relative_to(ROOT / 'results')
                if any(p in {'evidence', 'onchain_berkeley_100_backup', '__pycache__', '.git'} for p in rel_under_results.parts):
                    continue
                current.add(path.relative_to(ROOT).as_posix())
    unindexed = sorted(current - paths)
    for path in unindexed:
        failures.append(f'not indexed: {path}')

    print(f'Manifest entries: {len(rows)}')
    print(f'Indexed files present in scope: {len(current)}')
    if failures:
        print(f'FAIL: {len(failures)} issues')
        for issue in failures[:30]:
            print('  -', issue)
        return 1
    print('PASS: existing manifest matches current indexed evidence.')
    print('NOTE: integrity check only; does not verify experiment correctness.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
