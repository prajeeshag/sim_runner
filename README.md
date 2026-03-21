# simrun-cylcer

A CLI tool for managing Cylc workflows with simulation runs.

## Installation

Install the package with development dependencies:

```bash
uv sync --extra dev
```

Or using pip:

```bash
pip install -e ".[dev]"
```

## Usage

### Install a workflow

```bash
simrun-cylcer install <workflow_name>
```

This command:
1. Syncs your current directory to `~/simrun-cylcer/<workflow_name>`
2. Copies `workflow.cylc` to `flow.cylc` in the destination
3. Appends the base flow configuration
4. Validates the workflow with `cylc validate`
5. Installs the workflow with `cylc install`

### Requirements

- `rsync` must be installed on your system (or set `RSYNC_BIN` environment variable)
- `cylc` command-line tool must be available

## Development

### Running Tests

Run all tests:

```bash
./run_tests.sh
```

Run tests with coverage:

```bash
./run_tests.sh --cov
```

Run specific tests:

```bash
pytest tests/test_main.py::TestInstall
```

Run tests in verbose mode:

```bash
pytest -v
```

### Test Coverage

The test suite includes:

- **Command execution tests** - Success and failure scenarios
- **Rsync resolution tests** - Environment variable, system PATH, and error handling
- **Source directory tests** - Path generation for different workflows
- **Workflow sync tests** - File synchronization and validation
- **Installation tests** - Complete workflow installation process
- **CLI integration tests** - End-to-end command-line interface testing

### Test Structure

```
tests/
├── __init__.py
├── conftest.py         # Shared fixtures
├── test_main.py        # Main CLI tests
└── README.md          # Test documentation
```

### Installing Dev Dependencies

```bash
# Using uv
uv sync --extra dev

# Using pip
pip install -e ".[dev]"
```

## Configuration

### Environment Variables

- `RSYNC_BIN` - Path to rsync binary (optional, falls back to system PATH)

### Directory Structure

- `~/simrun-cylcer/<workflow_name>/` - Workflow source directory
- `workflow.cylc` - Your workflow configuration file (required in current directory)
- `flow.cylc` - Base flow configuration (bundled with package)

## Contributing

1. Write tests for any new functionality
2. Ensure all tests pass: `./run_tests.sh`
3. Check test coverage: `./run_tests.sh --cov`
4. Follow the existing code style

## License

[Add your license here]