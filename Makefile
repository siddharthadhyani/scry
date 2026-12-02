PYTHON ?= python3
export PYTHONPATH := src

.PHONY: help test check demo clean

help:
	@echo "make test   - run the suite"
	@echo "make check  - compile every module, then run the suite"
	@echo "make demo   - run each command against examples/"
	@echo "make clean  - remove caches and report output"

test:
	$(PYTHON) -m unittest discover -s tests -v

check:
	$(PYTHON) -m compileall -q src
	$(PYTHON) -m unittest discover -s tests

demo:
	@echo "== headers =="
	-$(PYTHON) -m scry.cli headers examples/saved-response.txt
	@echo "\n== extract =="
	$(PYTHON) -m scry.cli extract examples/ --base https://portal.example.com/ --scope examples/scope.txt
	@echo "\n== secrets =="
	-$(PYTHON) -m scry.cli secrets examples/ --fail-on never
	@echo "\n== perms =="
	$(PYTHON) -m scry.cli perms example.com --limit 5

clean:
	rm -rf out .pytest_cache
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
	find . -name '*.pyc' -delete
