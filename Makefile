# Makefile for Fast-CrewAI
# Provides convenient commands for development and testing

.PHONY: help install install-dev build test test-fast test-coverage test-compatibility clean lint format docs

# Default target
help:
	@echo "Fast-CrewAI - Available Commands:"
	@echo "======================================"
	@echo ""
	@echo "Setup:"
	@echo "  install           - Install package in development mode"
	@echo "  install-dev       - Install with development dependencies"
	@echo "  build             - Build the Rust extension"
	@echo ""
	@echo "Testing:"
	@echo "  test              - Run all tests"
	@echo "  test-fast         - Run fast tests only"
	@echo "  test-coverage     - Run tests with coverage report"
	@echo "  test-compatibility- Test compatibility with CrewAI"
	@echo "  test-comparison   - Compare CrewAI performance with/without Fast-CrewAI"
	@echo "  test-comparison-keep - Compare performance (keeping environment)"
	@echo "  test-comparison-extensive - Extensive comparison (1000 iterations)"
	@echo "  benchmark         - Run performance benchmarks"
	@echo "  benchmark-keep    - Run benchmarks (keeping environment)"
	@echo ""
	@echo "Code Quality:"
	@echo "  lint              - Run linting checks"
	@echo "  format            - Format code with black and isort"
	@echo ""
	@echo "Documentation:"
	@echo "  docs              - Build documentation"
	@echo ""
	@echo "Cleanup:"
	@echo "  clean             - Clean build artifacts"
	@echo "  clean-test        - Clean test artifacts and compatibility test environment"

# Installation
install:
	uv sync
	uv run maturin develop

install-dev:
	uv sync --dev
	uv run maturin develop

# Building
build:
	maturin develop

# Testing
test:
	uv run pytest -v

test-fast:
	uv run pytest -m "not slow and not integration and not performance" -v

test-coverage:
	uv run pytest --cov=fast_crewai --cov-report=html --cov-report=term

test-compatibility:
	@echo "Running CrewAI compatibility tests..."
	./scripts/test_crewai_compatibility.sh

test-compatibility-keep:
	@echo "Running CrewAI compatibility tests (keeping environment)..."
	./scripts/test_crewai_compatibility.sh --keep-env

test-comparison:
	@echo "Running CrewAI vs Fast-CrewAI performance comparison..."
	./scripts/test_crewai_comparison.sh

test-comparison-keep:
	@echo "Running CrewAI vs Fast-CrewAI performance comparison (keeping environment)..."
	./scripts/test_crewai_comparison.sh --keep-env

test-comparison-extensive:
	@echo "Running extensive CrewAI vs Fast-CrewAI performance comparison (1000 iterations)..."
	./scripts/test_crewai_comparison.sh --iterations 1000 --keep-env

benchmark:
	@echo "Running Fast-CrewAI benchmarks..."
	./scripts/test_benchmarking.sh

benchmark-keep:
	@echo "Running Fast-CrewAI benchmarks (keeping environment)..."
	./scripts/test_benchmarking.sh --keep-env

# Code quality
lint:
	uv run flake8 fast_crewai tests
	uv run mypy fast_crewai

format:
	uv run black fast_crewai tests
	uv run isort fast_crewai tests

# Documentation
docs:
	cd docs && make html

# Cleanup
clean:
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	rm -rf htmlcov/
	rm -rf .coverage
	rm -rf .pytest_cache/
	rm -rf .mypy_cache/
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

clean-test:
	rm -rf test_compatibility/
	rm -rf .pytest_cache/
	rm -rf htmlcov/
	rm -rf .coverage
