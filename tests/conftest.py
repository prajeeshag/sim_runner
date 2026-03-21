"""
Shared test fixtures for simrun-cylcer tests
"""
import pytest
from pathlib import Path
from unittest.mock import MagicMock


@pytest.fixture
def mock_home(tmp_path, mocker):
    """Mock Path.home() to return a temporary directory"""
    home_dir = tmp_path / "home" / "testuser"
    home_dir.mkdir(parents=True)
    mocker.patch("pathlib.Path.home", return_value=home_dir)
    return home_dir


@pytest.fixture
def mock_cwd(tmp_path, mocker):
    """Mock Path.cwd() to return a temporary directory"""
    cwd_dir = tmp_path / "cwd"
    cwd_dir.mkdir(parents=True)
    mocker.patch("pathlib.Path.cwd", return_value=cwd_dir)
    return cwd_dir


@pytest.fixture
def workflow_file(mock_cwd):
    """Create a sample workflow.cylc file in the current directory"""
    workflow = mock_cwd / "workflow.cylc"
    workflow.write_text("""[scheduling]
    cycling mode = integer
    initial cycle point = 1
    [[graph]]
        R1 = start => end
""")
    return workflow


@pytest.fixture
def base_flow_file(tmp_path):
    """Create a sample base flow.cylc file"""
    flow = tmp_path / "flow.cylc"
    flow.write_text("""
[runtime]
    [[root]]
        [[[events]]]
            handlers = echo "%(event)s"
""")
    return flow


@pytest.fixture
def mock_subprocess_success(mocker):
    """Mock subprocess.run to return success"""
    mock_result = MagicMock()
    mock_result.returncode = 0
    mock_result.stderr = ""
    mock_result.stdout = ""
    return mocker.patch("subprocess.run", return_value=mock_result)


@pytest.fixture
def mock_subprocess_failure(mocker):
    """Mock subprocess.run to return failure"""
    mock_result = MagicMock()
    mock_result.returncode = 1
    mock_result.stderr = "Command failed"
    mock_result.stdout = ""
    return mocker.patch("subprocess.run", return_value=mock_result)


@pytest.fixture
def mock_rsync(mocker):
    """Mock rsync command availability"""
    return mocker.patch("shutil.which", return_value="/usr/bin/rsync")


@pytest.fixture
def workflow_name():
    """Provide a default workflow name for tests"""
    return "test_workflow"


@pytest.fixture
def src_dir(mock_home, workflow_name):
    """Create and return a source directory path"""
    src = mock_home / "simrun-cylcer" / workflow_name
    return src
