.PHONY: test demo smoke check

PYTHON ?= python3

test:
	$(PYTHON) -m unittest discover -s tests -v

check:
	$(PYTHON) -m compileall -q src
	$(PYTHON) setup.py check

demo:
	$(PYTHON) -m agentrun.cli --db /tmp/agentrun-demo.db demo

smoke:
	$(PYTHON) -m agentrun.cli --db /tmp/agentrun-smoke.db run examples/basic.yaml
