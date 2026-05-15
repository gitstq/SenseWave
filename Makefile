.PHONY: help install dev test clean lint run

PYTHON = python3
PIP = pip3

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-15s\033[0m %s\n", $$1, $$2}'

install: ## Install the package
	$(PIP) install -e .

dev: ## Install in development mode
	$(PIP) install -e ".[dev]"

test: ## Run tests
	$(PYTHON) -m pytest tests/ -v

test-cov: ## Run tests with coverage
	$(PYTHON) -m pytest tests/ -v --cov=sensewave

lint: ## Run linting
	$(PYTHON) -m flake8 sensewave/ tests/

clean: ## Clean build artifacts
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	rm -rf build/ dist/ .pytest_cache/ 2>/dev/null || true

run: ## Run the CLI
	$(PYTHON) -m sensewave --help

scan: ## Run a WiFi scan
	$(PYTHON) -m sensewave scan

monitor: ## Start monitoring
	$(PYTHON) -m sensewave monitor

dashboard: ## Launch TUI dashboard
	$(PYTHON) -m sensewave dashboard

version: ## Show version
	$(PYTHON) -m sensewave --version
