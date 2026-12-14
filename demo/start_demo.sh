#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${ROOT_DIR}/.venv-dapp/bin/python"
if [ ! -x "$PYTHON_BIN" ]; then
  echo "Error: .venv-dapp not found at $PYTHON_BIN"
  exit 1
fi

if ! command -v anvil >/dev/null 2>&1; then
  echo "Error: anvil not found in PATH. Install Foundry first (brew install foundry)."
  exit 1
fi

PIDS=()
cleanup() {
  echo ""
  echo "Stopping CarbonTrace demo services..."
  for pid in "${PIDS[@]:-}"; do
    kill "$pid" 2>/dev/null || true
  done
}
trap cleanup EXIT INT TERM

echo "1/4 Starting local Anvil EVM on http://127.0.0.1:8545 (Chain ID 31337)..."
if ! lsof -i :8545 >/dev/null 2>&1; then
  anvil --host 127.0.0.1 --port 8545 --chain-id 31337 > /tmp/carbontrace_anvil.log 2>&1 &
  PIDS+=($!)
  sleep 2
else
  echo "    Anvil already listening on port 8545."
fi

echo "2/4 Compiling CarbonTrace.vy and seeding deterministic demo state..."
"$PYTHON_BIN" -c "from backend.chain import ChainService; s = ChainService().deploy_and_seed(reset_anvil=True); print('    Deployed CarbonTrace at:', s['contract_address'])"

echo "3/4 Starting FastAPI backend on http://127.0.0.1:8000..."
"$PYTHON_BIN" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 > /tmp/carbontrace_backend.log 2>&1 &
PIDS+=($!)
sleep 2

echo "4/4 Starting Vite React frontend on http://127.0.0.1:5173..."
(cd "$ROOT_DIR/frontend" && npm run dev -- --host 127.0.0.1 --port 5173) > /tmp/carbontrace_frontend.log 2>&1 &
PIDS+=($!)
sleep 2

echo ""
echo "============================================================"
echo " CarbonTrace_TRION DApp & Research Dashboard is RUNNING"
echo "------------------------------------------------------------"
echo " Frontend UI : http://127.0.0.1:5173"
echo " Backend API : http://127.0.0.1:8000/docs"
echo " Anvil RPC   : http://127.0.0.1:8545 (Chain ID 31337)"
echo "------------------------------------------------------------"
echo " Press Ctrl+C to stop all services."
echo "============================================================"

wait
