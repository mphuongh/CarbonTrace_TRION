#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${ROOT_DIR}/.venv-dapp/bin/python"
echo "Resetting Anvil & re-seeding CarbonTrace demo state..."
"$PYTHON_BIN" -c "from backend.chain import ChainService; s = ChainService().deploy_and_seed(reset_anvil=True); print('Reset complete. Contract:', s['contract_address'])"
