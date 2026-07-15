# Contributing to MLX Agentic Stock Alerts

Thank you for your interest in contributing! This document provides guidelines
and information to help you get started.

## Getting Started

### Prerequisites

- macOS with Apple Silicon (M1/M2/M3/M4)
- Python 3.11 or later
- Git
- ~3 GB free disk space (~2.8 GB default model download)

### Development Setup

```bash
# Clone the repository
git clone https://github.com/vhdesai/mlx-stock-alerts.git
cd mlx-stock-alerts

# Create virtual environment
python3 -m venv .venv && source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Download models (optional — tests work without them)
./scripts/download_models.sh

# Verify setup
./scripts/run_tests.sh
```

### Running Tests

```bash
# All 69 tests must pass before submitting changes (uses MockLLM — no models needed)
./scripts/run_tests.sh              # Full suite (recommended)
./scripts/run_tests.sh unit         # Tests tagged @pytest.mark.unit
./scripts/run_tests.sh integration  # Tests tagged @pytest.mark.integration
./scripts/run_tests.sh e2e          # Tests tagged @pytest.mark.e2e
./scripts/run_tests.sh coverage     # Check coverage report
```

## How to Contribute

### Reporting Issues

- Use the [GitHub issue tracker](https://github.com/vhdesai/mlx-stock-alerts/issues)
- Include steps to reproduce, expected vs actual behavior
- Attach relevant logs, memory usage, or model output
- Specify your hardware (chip, RAM) and Python/MLX version

### Submitting Changes

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Make your changes
4. Add tests for new functionality
5. Run the full test suite: `./scripts/run_tests.sh`
6. Commit with a clear message: `git commit -m "Add feature X"`
7. Push to your fork: `git push origin feature/my-feature`
8. Open a Pull Request against `main`

### Pull Request Guidelines

- Keep PRs focused on a single change
- Include tests for new agents, tools, or behaviors
- Update documentation if your change affects user-facing behavior
- Add a CHANGELOG entry under `[Unreleased]` for notable changes
- Ensure all 69 tests pass before submitting

## Project Structure

```
agents/           # ReAct agents: orchestrator, research, analysis, risk (execution = retired stub)
services/         # Deterministic control plane: candidate, policy, alert_store, review, notification
review/           # Human review CLI (cli.py) — the only writer of human review states
tools/            # Read-only tool functions (market data, technicals, sentiment) + registry
memory/           # Episodic (SQLite), working (KV), semantic (FAISS — not wired into default pipeline)
models/           # MLX LLM and embedding model wrappers
tests/            # Automated test suite (69 tests, MockLLM-based)
  test_agents/    # Agent-level unit tests
  test_tools/     # Tool-level unit tests
  test_memory/    # Memory system tests
  test_services/  # Control-plane service tests
  test_integration/  # Multi-agent coordination
  test_e2e/       # Full alert lifecycle (propose → gate → persist → review)
scripts/          # Operational scripts
```

## Code Style

- Follow PEP 8 for Python code
- Use type hints on all public functions
- Keep functions focused — prefer small, testable units
- Document non-obvious decisions with brief comments
- Use `**kwargs` on tool functions for robustness against extra args

## Areas for Contribution

- **New technical indicators** — Add indicators to `tools/technical.py`
- **Alternative data sources** — Replace/supplement yfinance (e.g., polygon.io, alpaca)
- **Better sentiment models** — MLX-native financial sentiment when available
- **Backtesting framework** — `scripts/backtest.py` for historical validation
- **GitHub Actions CI** — Automated test runner on push/PR
- **Additional policy gates** — new deterministic eligibility checks in `services/policy_service.py`
- **Offline evaluation** — versioned, human-reviewed outcome analysis (learning stays offline)
- **Documentation** — Improve guides, add examples, fix typos

## Testing Conventions

- Use `MockLLM` from `tests/conftest.py` for agent tests (never require real models)
- Use `mock_registry` fixture for predictable tool outputs
- Use `memory_db` fixture (SQLite `:memory:`) for isolated memory tests
- Mark tests with `@pytest.mark.unit`, `@pytest.mark.integration`, or `@pytest.mark.e2e`
- Clear module-level caches between tests where applicable

## Questions?

Open a [discussion](https://github.com/vhdesai/mlx-stock-alerts/discussions) or file an issue.
