PYTHON ?= python
.PHONY: test audit plot

test:
	$(PYTHON) -m unittest discover -s tests -v

audit:
	$(PYTHON) scripts/audit_sensors.py

plot:
	$(PYTHON) scripts/plot_scenarios.py

.PHONY: pilot
pilot:
	$(PYTHON) scripts/run_experiment.py

STUDY_ROOT ?= build
.PHONY: study
study:
	OPENBLAS_NUM_THREADS=1 $(PYTHON) scripts/run_experiment.py --study --output-root "$(STUDY_ROOT)"
	$(PYTHON) scripts/summarize_study.py --study-dir "$(STUDY_ROOT)/study"
	$(PYTHON) scripts/paired_bootstrap.py --study-dir "$(STUDY_ROOT)/study"
	$(PYTHON) scripts/budget_analysis.py --study-dir "$(STUDY_ROOT)/study"

.PHONY: figures paper notebooks
figures:
	$(PYTHON) scripts/plot_study.py

paper: figures
	cd paper && latexmk -pdf -halt-on-error -interaction=nonstopmode report.tex

notebooks:
	$(PYTHON) notebooks/execute.py

.PHONY: verify reproduce
verify:
	$(PYTHON) scripts/verify_study.py --study-dir "$(STUDY_ROOT)/study"

reproduce: study
	$(MAKE) verify
