.DEFAULT_GOAL := help
export PATH := $(CURDIR)/.venv/bin:$(PATH)
export UV_CACHE_DIR ?= $(CURDIR)/.uv-cache
PYTHON := .venv/bin/python
CODE := src scripts tests designs

.PHONY: help setup doctor toolchain-test test lint format typecheck check clean

help: ## Show available commands
	@awk -F ':.*## ' '/^[a-z-]+:.*## / {printf "  %-16s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: ## Sync the editable package and locked development dependencies
	uv sync --locked --inexact

doctor: ## Check Python packages and external programs
	@$(PYTHON) scripts/check_env.py

toolchain-test: ## Lint and simulate a temporary inverter
	$(PYTHON) scripts/check_toolchain.py

test: ## Run Python infrastructure tests
	$(PYTHON) -m pytest -q

lint: ## Check Python style and formatting
	.venv/bin/ruff check $(CODE)
	.venv/bin/ruff format --check $(CODE)

format: ## Apply Ruff formatting
	.venv/bin/ruff format $(CODE)

typecheck: ## Check Python types
	.venv/bin/mypy

check: doctor lint typecheck test toolchain-test ## Run all checks

clean: ## Clear generated Python bytecode (simulation builds self-clean)
	$(PYTHON) scripts/clean.py
