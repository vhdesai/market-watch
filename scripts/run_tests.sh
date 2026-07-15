#!/bin/bash
# Run the test suite with coverage reporting.
# Usage:
#   ./scripts/run_tests.sh          # Run all tests
#   ./scripts/run_tests.sh unit     # Run only unit tests
#   ./scripts/run_tests.sh integration  # Run only integration tests
#   ./scripts/run_tests.sh coverage # Run with coverage report

set -e

cd "$(dirname "$0")/.."

VENV=".venv"
if [ -d "$VENV" ]; then
    source "$VENV/bin/activate"
fi

case "${1:-all}" in
    unit)
        echo "🧪 Running unit tests..."
        python -m pytest tests/ -m "unit" -v --tb=short
        ;;
    integration)
        echo "🔗 Running integration tests..."
        python -m pytest tests/ -m "integration" -v --tb=short
        ;;
    e2e)
        echo "🌐 Running end-to-end tests..."
        python -m pytest tests/ -m "e2e" -v --tb=long
        ;;
    coverage)
        echo "📊 Running with coverage..."
        python -m pytest tests/ --cov=agents --cov=tools --cov=memory --cov=models --cov-report=term-missing --cov-report=html -v
        echo "Coverage report: htmlcov/index.html"
        ;;
    all)
        echo "🚀 Running all tests..."
        python -m pytest tests/ -v --tb=short
        ;;
    *)
        echo "Usage: $0 {unit|integration|e2e|coverage|all}"
        exit 1
        ;;
esac

echo "✅ Tests complete!"
