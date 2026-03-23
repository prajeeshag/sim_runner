from simrun.jobrunner.main import trigger, WorkflowError
from simrun.jobrunner.sync import get_src_dir
import pytest


def test_trigger_fail_workflow_directory_not_found():
    with pytest.raises(WorkflowError, match="Workflow directory not found"):
        trigger("workflow", "id", {})


def test_trigger_success(mock_cylc_cmd, mocker):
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
