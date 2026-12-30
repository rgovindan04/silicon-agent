.DEFAULT_GOAL := help
export PATH := $(CURDIR)/.venv/bin:$(PATH)
export UV_CACHE_DIR ?= $(CURDIR)/.uv-cache
PYTHON := .venv/bin/python
CODE := src scripts tests designs

.PHONY: help setup doctor toolchain-test smoke mutation-smoke regression test lint format typecheck check clean

help: ## Show available commands
	@awk -F ':.*## ' '/^[a-z-]+:.*## / {printf "  %-16s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: ## Sync the editable package and locked development dependencies
	uv sync --locked --inexact

doctor: ## Check Python packages and external programs
	@$(PYTHON) scripts/check_env.py

toolchain-test: ## Lint and simulate a temporary inverter
	$(PYTHON) scripts/check_toolchain.py

smoke: ## Verify the FIFO against the five-cycle contract
	$(PYTHON) -m scripts.run_smoke

mutation-smoke: ## Require a clean baseline, exact FIFO-001 detection and clean recheck
	$(PYTHON) -m scripts.mutation_smoke

regression: ## Run directed tests (optional CONFIG=8x3 TEST=ordered_reads WAVES=1)
	$(PYTHON) -m scripts.regression

test: ## Run Python infrastructure and model tests
	$(PYTHON) -m pytest -q

lint: ## Check Python style and formatting
	.venv/bin/ruff check $(CODE)
	.venv/bin/ruff format --check $(CODE)

format: ## Apply Ruff formatting
	.venv/bin/ruff format $(CODE)

typecheck: ## Check Python types
	.venv/bin/mypy

check: doctor lint typecheck test toolchain-test smoke ## Run all checks

clean: ## Clear generated Python bytecode (simulation builds self-clean)
	$(PYTHON) scripts/clean.py
