from simrun.jobrunner.jobrunner import trigger, JobRunnerError
from simrun.jobrunner.jobrunner import get_job_status_file, get_payload_file, get_src_dir
import pytest


def mock_cylc_running(mocker, **kwrgs):
    return mocker.patch("simrun.jobrunner.jobrunner.cylc_ping", **kwrgs)


def mock_hash(mocker, **kwrgs):
    return mocker.patch("simrun.jobrunner.jobrunner.hash", **kwrgs)

@pytest.mark.asyncio
async def test_trigger_fail_main_flow_not_running(mocker):
    workflow = "workflow1"
    def side_effect(args):
        if args == workflow:
            return False
        return True
    cylc_running = mock_cylc_running(mocker, side_effect=side_effect)
    with pytest.raises(JobRunnerError, match="Workflow not running:"):
        await trigger("workflow1", {})
    cylc_running.assert_called_once_with(workflow)


@pytest.mark.asyncio
async def test_trigger_fail_cylc_ext_trigger_error(mock_cylc_cmd, mocker):
    mock_cylc_running(mocker, return_value=True)

    def side_effect(args):
        if args[0] == "ext-trigger":
            raise Exception("boom")

    hash = mock_hash(mocker, return_value="id")
    cylc_cmd = mock_cylc_cmd(side_effect=side_effect)
    workflow = "workflow1"
    src_dir = get_src_dir(workflow)
    src_dir.mkdir(parents=True)
    payload_file = get_payload_file(workflow, "id")

    with pytest.raises(JobRunnerError, match="cylc command failed: boom"):
        await trigger(workflow, {"x": 3})

    assert not payload_file.exists()
    assert cylc_cmd.call_count == 1
    assert cylc_cmd.call_args_list[0][0][0] == [
        "ext-trigger",
        workflow,
        "trigger",
        "id",
    ]


@pytest.mark.asyncio
async def test_trigger_success(mock_cylc_cmd, mocker):
    mock_cylc_running(mocker, return_value=True)
    mock_hash = mocker.patch("simrun.jobrunner.jobrunner.hash", return_value="id")
    cylc_cmd = mock_cylc_cmd()
    workflow = "workflow1"
    src_dir = get_src_dir(workflow)
    src_dir.mkdir(parents=True)
    result = await trigger(workflow, {"x": 3})
    payload_file = get_payload_file(workflow, "id")
    status_file = get_job_status_file(workflow, "id")

    assert result == "id"
    assert payload_file.exists()
    assert payload_file.read_text() == '{"x":3}'
    assert status_file.exists()
    assert status_file.read_text() == "submitted"
    assert cylc_cmd.call_count == 1
    assert cylc_cmd.call_args_list[0][0][0] == [
        "ext-trigger",
        workflow,
        "trigger",
        "id",
    ]
