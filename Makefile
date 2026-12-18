# FleetSense task runner: the single entry point for every project command.
# Run `make` or `make help` to list the targets. Each target runs inside the
# project's locked environment through `uv run`.

.DEFAULT_GOAL := help
.PHONY: help install lock lint lint-fix test coverage check pipeline rebuild features charts run clean

RUN := uv run

help: ## List the available commands
	@python -c "import re; print('Usage: make <target>\n'); [print(f'  {t:<10} {d}') for t, d in re.findall(r'^([a-z-]+):.*?## (.*)$$', open('Makefile').read(), re.M)]"

install: ## Install the exact locked dependencies into .venv
	uv sync --locked

lock: ## Re-resolve dependencies, then refresh uv.lock and requirements.txt
	uv lock
	uv export --no-dev --no-hashes --format requirements-txt -o requirements.txt

lint: ## Check the code style with ruff
	$(RUN) ruff check .

lint-fix: ## Apply ruff's safe automatic fixes
	$(RUN) ruff check . --fix

test: ## Run the test suite
	$(RUN) pytest

coverage: ## Run the tests with a coverage report
	$(RUN) pytest --cov=pipeline --cov=metrics --cov=features --cov-report=term-missing

check: lint test ## Run lint and tests, the same as CI

pipeline: ## Download and load new months only (incremental)
	$(RUN) python -m pipeline.run_pipeline

rebuild: ## Delete the warehouse and rebuild everything from raw data
	$(RUN) python -m pipeline.run_pipeline --fresh

features: ## Build the zone-hour feature table from the warehouse
	$(RUN) python -m features.build_features

charts: ## Regenerate the exploration charts in docs/charts
	$(RUN) python -m notebooks.generate_charts

run: ## Start the Streamlit dashboard
	$(RUN) streamlit run dashboard/app.py

clean: ## Remove Python cache folders
	@python -c "import pathlib, shutil; [shutil.rmtree(p) for p in pathlib.Path('.').rglob('__pycache__') if '.venv' not in p.parts]"
