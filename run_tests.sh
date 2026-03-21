#!/usr/bin/env bash

# Script to run tests for simrun-cylcer

set -e

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== simrun-cylcer Test Runner ===${NC}\n"

# Check if virtual environment is activated or use uv
if [ -z "$VIRTUAL_ENV" ]; then
    echo -e "${BLUE}Using uv to run tests...${NC}"
    PYTHON_CMD="uv run"
else
    echo -e "${BLUE}Using active virtual environment...${NC}"
    PYTHON_CMD=""
fi

# Install dev dependencies if needed
echo -e "\n${BLUE}Installing dependencies...${NC}"
if [ -z "$VIRTUAL_ENV" ]; then
    uv sync --extra dev
else
    pip install -e ".[dev]" > /dev/null 2>&1 || true
fi

# Parse command line arguments
PYTEST_ARGS=""
if [ "$1" = "--cov" ]; then
    PYTEST_ARGS="--cov=simrun_cylcer --cov-report=term-missing --cov-report=html"
    echo -e "${BLUE}Running tests with coverage...${NC}\n"
elif [ "$1" = "--help" ]; then
    echo "Usage: ./run_tests.sh [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  --cov       Run tests with coverage report"
    echo "  --help      Show this help message"
    echo ""
    echo "Examples:"
    echo "  ./run_tests.sh              # Run all tests"
    echo "  ./run_tests.sh --cov        # Run tests with coverage"
    echo ""
    echo "You can also pass pytest arguments directly:"
    echo "  ./run_tests.sh -v           # Verbose output"
    echo "  ./run_tests.sh -k test_install  # Run specific test"
    exit 0
else
    PYTEST_ARGS="$@"
    echo -e "${BLUE}Running tests...${NC}\n"
fi

# Run tests
if [ -z "$VIRTUAL_ENV" ]; then
    uv run pytest $PYTEST_ARGS
else
    pytest $PYTEST_ARGS
fi

EXIT_CODE=$?

if [ $EXIT_CODE -eq 0 ]; then
    echo -e "\n${GREEN}✓ All tests passed!${NC}"
else
    echo -e "\n${RED}✗ Tests failed${NC}"
fi

exit $EXIT_CODE
