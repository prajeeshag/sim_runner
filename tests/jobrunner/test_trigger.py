from simrun.jobrunner.jobrunner import trigger, JobRunnerError
from simrun.jobrunner.sync import get_messenger_workflow_name, get_src_dir
import pytest

def mock_cylc_running(mocker, **kwrgs):
    return mocker.patch("simrun.jobrunner.jobrunner.cylc_check_running", **kwrgs)

def test_trigger_fail_main_flow_not_running(mocker):
    workflow = "workflow1"
    def side_effect(args):
        if args == workflow:
            return False
        return True
    cylc_running = mock_cylc_running(mocker, side_effect=side_effect)

    with pytest.raises(JobRunnerError, match="Workflow not running:"):
        trigger("workflow1", "id", {}, timeout=0)

    cylc_running.assert_called_once_with(workflow)

def test_trigger_fail_messenger_not_running(mocker):
    workflow = "workflow1"
    def side_effect(args):
        if args == get_messenger_workflow_name(workflow):
            return False
        return True
    cylc_running = mock_cylc_running(mocker, side_effect=side_effect)

    with pytest.raises(JobRunnerError, match="Messenger not running:"):
        trigger("workflow1", "id", {}, timeout=0)

    assert cylc_running.call_count == 2
    cylc_running.assert_called_with(get_messenger_workflow_name(workflow))


def test_trigger_fail_workflow_directory_not_found(mocker):
    cylc_running = mock_cylc_running(mocker, return_value=True)

    with pytest.raises(JobRunnerError, match="Could not create payload directory:"):
        trigger("workflow", "id", {})

def test_trigger_fail_cylc_vr_error(mock_cylc_cmd, mocker):
    mock_cylc_running(mocker, return_value=True)
    def side_effect(args):
        if args[0] == "vr":
            raise Exception("boom")

    cylc_cmd = mock_cylc_cmd(side_effect=side_effect)
    workflow = "workflow1"
    src_dir = get_src_dir(workflow)
    src_dir.mkdir(parents=True)
    payload_file = src_dir / "payloads" / "id.json"

    with pytest.raises(JobRunnerError, match="cylc command failed: boom"):
        trigger(workflow, "id", {"x": 3})

    assert not payload_file.exists()
    assert cylc_cmd.call_count == 1
    assert cylc_cmd.call_args_list[0][0][0] == ["vr", workflow, "--yes"]

def test_trigger_fail_cylc_ext_trigger_error(mock_cylc_cmd, mocker):
    mock_cylc_running(mocker, return_value=True)
    def side_effect(args):
        if args[0] == "ext-trigger":
            raise Exception("boom")

    cylc_cmd = mock_cylc_cmd(side_effect=side_effect)
    workflow = "workflow1"
    src_dir = get_src_dir(workflow)
    src_dir.mkdir(parents=True)
    payload_file = src_dir / "payloads" / "id.json"

    with pytest.raises(JobRunnerError, match="cylc command failed: boom"):
        trigger(workflow, "id", {"x": 3})

    assert not payload_file.exists()
    assert cylc_cmd.call_count == 2
    assert cylc_cmd.call_args_list[0][0][0] == ["vr", workflow, "--yes"]
    assert cylc_cmd.call_args_list[1][0][0] == [
        "ext-trigger",
        workflow,
        "trigger",
        "id",
    ]


def test_trigger_success(mock_cylc_cmd, mocker):
    mock_cylc_running(mocker, return_value=True)
    cylc_cmd = mock_cylc_cmd()
    workflow = "workflow1"
    src_dir = get_src_dir(workflow)
    src_dir.mkdir(parents=True)
    trigger(workflow, "id", {"x": 3})
    payload_file = src_dir / "payloads" / "id.json"
    assert payload_file.exists()
    assert payload_file.read_text() == '{"x":3}'
    assert cylc_cmd.call_count == 2
    assert cylc_cmd.call_args_list[0][0][0] == ["vr", workflow, "--yes"]
    assert cylc_cmd.call_args_list[1][0][0] == [
        "ext-trigger",
        workflow,
        "trigger",
        "id",
    ]

def test_payload_written_before_cylc_vr(tmp_path, mocker):
    cylc_running = mock_cylc_running(mocker, return_value=True)
    workflow_name = "wf"
    task_id = "job1"
    payload = {"a": 1}
    # mock src_dir
    mocker.patch(
        "simrun.jobrunner.jobrunner.get_src_dir",
        return_value=tmp_path,
    )
    payload_path = tmp_path / "payloads" / f"{task_id}.json"
    def check_file_exists(*args, **kwargs):
        assert payload_path.exists()
    mocker.patch(
        "simrun.jobrunner.jobrunner.cylc_vr",
        side_effect=check_file_exists,
    )
    mocker.patch("simrun.jobrunner.jobrunner.cylc_ext_trigger")
    trigger(workflow_name, task_id, payload) # type: ignore
