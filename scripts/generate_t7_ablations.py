"""Generate isolated research-only Vyper ablations from CarbonTrace.vy.

Run from repository root: python scripts/generate_t7_ablations.py
Will not modify contracts/CarbonTrace.vy.
"""
from pathlib import Path
import hashlib

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'contracts' / 'CarbonTrace.vy'
TARGETS = {
    'CarbonTraceNoReplay.vy': [
        ('assert replayKey != empty(bytes32) and not self.used_replay_keys[replayKey], "replay"',
         'assert replayKey != empty(bytes32), "empty replay key"', 2),
    ],
    'CarbonTraceNoQuota.vy': [
        ('assert self.projects[id].issued + amount <= self.projects[id].quota, "over quota"',
         'pass  # ABLATION ONLY: quota check disabled', 1),
    ],
    'CarbonTraceNoProvenance.vy': [
        ('assert self.batch_project[tokenId] == id, "wrong project batch"',
         'pass  # ABLATION ONLY: project binding check disabled', 1),
    ],
}


def main():
    if not SOURCE.is_file():
        raise SystemExit(f'Missing {SOURCE}')
    original = SOURCE.read_text(encoding='utf-8')
    print('Baseline SHA256:', hashlib.sha256(original.encode()).hexdigest())
    for filename, substitutions in TARGETS.items():
        modified = original
        for old, new, expected in substitutions:
            found = modified.count(old)
            if found != expected:
                raise RuntimeError(f'{filename}: expected {expected} occurrence(s) of {old!r}, found {found}; source changed. STOP.')
            modified = modified.replace(old, new)
        modified = modified.replace('#pragma version ^0.4.3', '#pragma version ^0.4.3\n# ABLATION RESEARCH ONLY. DO NOT DEPLOY TO PUBLIC NETWORKS.', 1)
        path = SOURCE.parent / filename
        if path.exists() and path.read_text(encoding='utf-8') != modified:
            raise RuntimeError(f'Refusing to overwrite modified ablation: {path}')
        path.write_text(modified, encoding='utf-8')
        print(f'Created: {path.relative_to(ROOT)}')
    print('Baseline untouched. Run: ape compile')


if __name__ == '__main__':
    main()
