"""Tests for the install command"""

import pytest

from simrun.jobrunner.jobrunner import (
    JobRunnerError,
    get_src_dir,
    install,
)


def test_install_fail_src_exist():
    """Test that install fails when source directory already exists"""
    workflow_name = "existing_workflow"
    get_src_dir(workflow_name).mkdir(parents=True)
    with pytest.raises(JobRunnerError) as e:
        install(workflow_name)
    assert str(e.value) == f"A workflow with the name {workflow_name} already exists"


def test_install_fail_cylc_validate_fails(mock_cylc_cmd):
    """Test that install fails when cylc validate fails"""
    workflow = "workflow1"
    src_dir = get_src_dir(workflow)

    def side_effect(arg):
        if arg[0] == "validate":
            raise Exception("boom")

    cylc_cmd = mock_cylc_cmd(side_effect=side_effect)

    with pytest.raises(JobRunnerError, match="boom"):
        install(workflow)

    cylc_cmd.assert_called_once_with(["validate", str(src_dir)])
    assert not src_dir.exists()


def test_install_fail_cylc_install_fails(mock_cylc_cmd):
    """Test that install fails when cylc install fails"""

    src_dir = get_src_dir("jobrunner")

    def side_effect(arg):
        if arg[0] == "install":
            raise Exception("boom")

    cylc_cmd = mock_cylc_cmd(side_effect=side_effect)

    with pytest.raises(JobRunnerError, match="boom"):
        install("jobrunner")

    assert cylc_cmd.call_count == 2
    assert cylc_cmd.call_args_list[0][0][0] == ["validate", str(src_dir)]
    assert cylc_cmd.call_args_list[1][0][0] == [
        "install",
        "--no-run-name",
        "-n",
        "jobrunner",
        str(src_dir),
    ]
    assert not src_dir.exists()


def test_install_success(mocker, mock_cylc_cmd):
    """Test that install succeeds when workflow file is valid"""

    # Setup
    workflow = "test_workflow1"
    src_dir = get_src_dir(workflow)
    flow_path = src_dir / "flow.cylc"
    cylc_cmd = mock_cylc_cmd()

    install(workflow)

    assert flow_path.exists()

    # assert content of flow_file contains user_content
    assert cylc_cmd.call_count == 2
    assert cylc_cmd.call_args_list[0][0][0] == [
        "validate",
        str(get_src_dir(workflow)),
    ]
    assert cylc_cmd.call_args_list[1][0][0] == [
        "install",
        "--no-run-name",
        "-n",
        workflow,
        str(get_src_dir(workflow)),
    ]
