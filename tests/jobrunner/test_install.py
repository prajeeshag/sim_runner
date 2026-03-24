"""Tests for the install command"""

import pytest
from pathlib import Path
from simrun.jobrunner.jobrunner import (
    install,
    JobRunnerError,
    get_src_dir,
    get_messenger_workflow_name,
)


def test_install_fail_src_exist():
    """Test that install fails when source directory already exists"""
    workflow_name = "existing_workflow"
    get_src_dir(workflow_name).mkdir(parents=True)
    with pytest.raises(JobRunnerError) as e:
        install(workflow_name, Path("."), "", "")
    assert str(e.value) == f"A workflow with the name {workflow_name} already exists"


def test_install_fail_workflow_file_not_exist(input_dir):
    """Test that install fails when workflow file doesn't exist"""
    inputdir = input_dir
    workflow = "test_workflow1"
    with pytest.raises(JobRunnerError, match=f"workflow.cylc not found in {inputdir}"):
        install(workflow, inputdir, "", "")


def test_install_fail_rsync_not_found(mocker, input_dir):
    """Test that install fails when rsync is not found"""
    inputdir = input_dir
    workflow = "workflow1"
    (input_dir / "workflow.cylc").write_text("")
    mocker.patch("shutil.which", return_value=None)

    with pytest.raises(
        JobRunnerError, match="rsync not found. Install it or set RSYNC_BIN"
    ):
        install(workflow, inputdir, "", "")


def test_install_fail_RSYNC_BIN_invalid(mocker, input_dir):
    """Test that install fails when RSYNC_BIN is invalid"""
    inputdir = input_dir
    workflow = "workflow1"
    (input_dir / "workflow.cylc").write_text("")
    # Set an invalid RSYNC_BIN environment variable
    mocker.patch("os.environ", {"RSYNC_BIN": "/invalid/path/rsync"})

    with pytest.raises(
        JobRunnerError, match="RSYNC_BIN is set but not valid: /invalid/path/rsync"
    ):
        install(workflow, inputdir, "", "")


def test_install_fail_cylc_validate_fails(mocker, input_dir, mock_cylc_cmd):
    """Test that install fails when cylc validate fails"""
    inputdir = input_dir
    (input_dir / "workflow.cylc").write_text("")
    workflow = "workflow1"

    src_dir = get_src_dir(workflow)
    msg_dir = get_src_dir(get_messenger_workflow_name(workflow))

    def side_effect(arg):
        if arg[0] == "validate":
            raise Exception("boom")

    cylc_cmd = mock_cylc_cmd(side_effect=side_effect)

    with pytest.raises(JobRunnerError, match="boom"):
        install(workflow, inputdir, "", "")

    cylc_cmd.assert_called_once_with(["validate", str(src_dir)])
    assert not src_dir.exists()
    assert not msg_dir.exists()


def test_install_fail_cylc_install_fails(mocker, input_dir, mock_cylc_cmd):
    """Test that install fails when cylc install fails"""
    inputdir = input_dir
    (input_dir / "workflow.cylc").write_text("")
    workflow = "workflow1"

    src_dir = get_src_dir(workflow)
    msg_dir = get_src_dir(get_messenger_workflow_name(workflow))

    def side_effect(arg):
        if arg[0] == "install":
            raise Exception("boom")

    cylc_cmd = mock_cylc_cmd(side_effect=side_effect)

    with pytest.raises(JobRunnerError, match="boom"):
        install(workflow, inputdir, "", "")

    assert cylc_cmd.call_count == 3
    assert cylc_cmd.call_args_list[0][0][0] == ["validate", str(src_dir)]
    assert cylc_cmd.call_args_list[1][0][0] == ["validate", str(msg_dir)]
    assert cylc_cmd.call_args_list[2][0][0] == ["install", str(src_dir)]
    assert not src_dir.exists()
    assert not msg_dir.exists()


def test_install_success(mocker, input_dir, mock_home, mock_cylc_cmd):
    """Test that install succeeds when workflow file is valid"""

    # Setup
    workflow = "test_workflow1"
    messenger_workflow = f"{workflow}_messenger"

    cylc_cmd = mock_cylc_cmd()
    mock_get_main_flow_content = mocker.patch(
        "simrun.jobrunner.sync.get_main_flow_content"
    )
    mock_get_message_flow_content = mocker.patch(
        "simrun.jobrunner.sync.get_message_flow_content"
    )
    main_flow_content = "main flow content"
    message_flow_content = "message flow content"
    mock_get_main_flow_content.return_value = main_flow_content
    mock_get_message_flow_content.return_value = message_flow_content

    workflow_file = input_dir / "workflow.cylc"
    user_content = "user content"
    workflow_file.write_text(user_content)

    etc_dir = input_dir / "etc"
    etc_dir.mkdir(parents=True, exist_ok=True)
    etc_file = etc_dir / "_test"
    etc_file.write_text(user_content)

    main_src_dir = mock_home / ".simrun/cylc-src" / workflow
    messenger_src_dir = mock_home / ".simrun/cylc-src" / messenger_workflow

    install(workflow, input_dir, "", "")

    assert (main_src_dir / "flow.cylc").exists()
    assert (messenger_src_dir / "flow.cylc").exists()

    # assert content of flow_file contains user_content
    content = (main_src_dir / "flow.cylc").read_text()
    assert user_content in content
    assert main_flow_content in content

    content = (messenger_src_dir / "flow.cylc").read_text()
    assert message_flow_content in content

    # assert original files and directories are copied
    assert (main_src_dir / "workflow.cylc").exists()
    assert (main_src_dir / "etc").exists()

    assert cylc_cmd.call_count == 4

    assert cylc_cmd.call_args_list[0][0][0] == [
        "validate",
        f"{mock_home}/.simrun/cylc-src/{workflow}",
    ]

    assert cylc_cmd.call_args_list[1][0][0] == [
        "validate",
        f"{mock_home}/.simrun/cylc-src/{messenger_workflow}",
    ]

    assert cylc_cmd.call_args_list[2][0][0] == [
        "install",
        f"{mock_home}/.simrun/cylc-src/{workflow}",
    ]

    assert cylc_cmd.call_args_list[3][0][0] == [
        "install",
        f"{mock_home}/.simrun/cylc-src/{messenger_workflow}",
    ]
