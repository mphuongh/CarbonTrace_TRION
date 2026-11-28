"""Verify source totals versus *on-chain receipt logs* using known deployment and receipt hashes.
Network endpoint should stay available; local Ape test provider may reset between processes.
Prefer running both replay and verification in a single Ape script/session.
"""
from pathlib import Path
print('Use `ape run run_local_replay` then `ape test tests/test_contract.py -v`.')
print('For a persistent RPC node and event indexing, follow docs/NEXT_STEPS.md.')
