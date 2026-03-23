"""
Shared test fixtures for simrun-cylcer tests
"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock


@pytest.fixture(autouse=True)
def mock_home(tmp_path, mocker):
    """Mock Path.home() to return a temporary directory"""
    home_dir = tmp_path / "home"
    home_dir.mkdir(parents=True)
    mocker.patch("pathlib.Path.home", return_value=home_dir)
    return home_dir


@pytest.fixture
def mock_cylc_cmd(mocker):
    def _mock(**kwargs):
        return mocker.patch(
            "simrun.jobrunner.cylc._cylc_cmd",
            **kwargs,
        )

    return _mock


@pytest.fixture
def input_dir(tmp_path, mocker):
    dir = tmp_path / "input_dir"
    dir.mkdir(parents=True)
    return dir
