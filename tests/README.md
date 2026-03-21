# Tests for simrun-cylcer

This directory contains tests for the simrun-cylcer project.

## Setup

Install the development dependencies:

```bash
uv pip install -e ".[dev]"
```

Or if using uv directly:

```bash
uv sync --extra dev
```

## Running Tests

Run all tests:

```bash
pytest
```

Run tests with coverage:

```bash
pytest --cov=simrun_cylcer --cov-report=term-missing
```

Run specific test file:

```bash
pytest tests/test_main.py
```

Run specific test class:

```bash
pytest tests/test_main.py::TestInstall
```

Run specific test:

```bash
pytest tests/test_main.py::TestInstall::test_install_success
```

Run tests in verbose mode:

```bash
pytest -v
```

Run tests and stop at first failure:

```bash
pytest -x
```

## Test Structure

- `test_main.py` - Tests for the main CLI module
  - `TestRunCmd` - Tests for command execution
  - `TestGetRsyncCmd` - Tests for rsync path resolution
  - `TestGetSrcDir` - Tests for source directory path generation
  - `TestSyncSrc` - Tests for workflow synchronization
  - `TestInstall` - Tests for workflow installation
  - `TestCLIIntegration` - Integration tests for CLI commands

## Writing Tests

Tests use:
- `pytest` as the test framework
- `pytest-mock` for mocking
- `typer.testing.CliRunner` for CLI integration tests

Example test:

```python
def test_example(mocker):
    """Test description"""
    mock_obj = mocker.patch("module.function")
    
    # Execute code under test
    result = some_function()
    
    # Assertions
    assert result == expected_value
    mock_obj.assert_called_once()
```

## Test Coverage

The tests cover:
- ✅ Command execution (success and failure cases)
- ✅ Rsync path resolution (environment variable, system PATH, errors)
- ✅ Source directory path generation
- ✅ Workflow synchronization
- ✅ Workflow installation (success and error cases)
- ✅ CLI integration