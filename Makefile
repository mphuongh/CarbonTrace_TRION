# CarbonTrace_TRION reproducibility helpers; run from repository root.
PYTHON ?= python
APE ?= ape

.PHONY: help test tables results verify audit benchmark-smoke postgres-evaluate

help:
	@echo "make test              - run explicit full Ape test suite"
	@echo "make tables            - recreate derived T4/T6 tables from existing evidence"
	@echo "make results           - recreate tables and refresh evidence manifest"
	@echo "make verify            - independently verify SHA-256 against saved manifest"
	@echo "make audit             - regenerate current evidence manifest (not independent verification)"
	@echo "make benchmark-smoke   - rerun N=1 gas benchmark (overwrites benchmark CSVs!)"
	@echo "make postgres-evaluate - recreate T6 summary tables; no live DB required"

test:
	@mkdir -p results/raw results/logs
	$(APE) test tests/test_contract.py tests/test_erc721.py tests/test_erc20.py tests/test_traceability.py tests/test_data.py tests/test_gas_limits.py tests/test_t7_ablation.py -v --junitxml=results/raw/T7_full_test_suite.xml

tables:
	$(PYTHON) scripts/build_t4_results.py
	$(PYTHON) scripts/evaluate_cross_design.py
	$(PYTHON) baseline/evaluate_postgres.py

results: tables audit

verify:
	$(PYTHON) scripts/verify_results_manifest.py

audit:
	$(PYTHON) scripts/build_results_manifest.py

benchmark-smoke:
	CARBONTRACE_SIZES=1 $(APE) run benchmark_designs

postgres-evaluate:
	$(PYTHON) baseline/evaluate_postgres.py
