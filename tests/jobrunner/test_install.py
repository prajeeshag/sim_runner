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

    mocker.patch(
        "simrun.jobrunner.jobrunner.get_payload_dir", return_value="payload_dir"
    )
    mocker.patch(
        "simrun.jobrunner.jobrunner.get_job_src_dir", return_value="job_src_dir"
    )
    mocker.patch(
        "simrun.jobrunner.jobrunner.get_job_status_dir", return_value="job_status_dir"
    )

    mocker.patch(
        "simrun.jobrunner.jobrunner.get_task_cmd",
        return_value={
            "cylc_vip": "cylc_vip__",
            "cylc_vr": "cylc_vr__",
            "cylc_ping": "cylc_ping__",
            "task_pool": "task_pool__",
            "clean": "task_clean__",
        },
    )

    install(workflow)

    assert flow_path.exists()

    # assert content of flow_file contains user_content
    content = flow_path.read_text()
    assert "job_src_dir" in content
    assert "job_status_dir" in content
    assert "payload_dir" in content
    assert "cylc_vip__" in content
    assert "cylc_vr__" in content
    assert "cylc_ping__" in content
    assert "task_pool__" in content
    assert "task_clean__" in content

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
