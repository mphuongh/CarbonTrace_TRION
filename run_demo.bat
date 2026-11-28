@echo off
cd /d %~dp0
set PYTHONPATH=%CD%\src
python scripts\00_check_environment.py
python -m pytest tests\test_data.py -q
if errorlevel 1 exit /b 1
python scripts\03_offline_demo.py
if errorlevel 1 exit /b 1
python scripts\05_generate_report.py
if errorlevel 1 exit /b 1
echo Simulation CSV: results\offline_demo\reconciliation.csv
