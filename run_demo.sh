#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/src"
python scripts/00_check_environment.py
python -m pytest tests/test_data.py -q
python scripts/03_offline_demo.py
python scripts/05_generate_report.py
printf '\nSIMULATED demo result: results/offline_demo/reconciliation.csv\n'
