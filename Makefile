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
