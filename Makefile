.PHONY: test demo smoke check

PYTHON ?= python3

test:
	$(PYTHON) -m unittest discover -s tests -v

check:
	$(PYTHON) -m compileall -q src
	$(PYTHON) setup.py check

demo:
	$(PYTHON) -m agentkernel.cli --db /tmp/agentkernel-demo.db demo

smoke:
	$(PYTHON) -m agentkernel.cli --db /tmp/agentkernel-smoke.db run examples/basic.yaml
