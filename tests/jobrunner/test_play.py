from this import s
from simrun.jobrunner.main import play, WorkflowError
import pytest


def test_play_when_fail_messenger_play_fail(mock_cylc_cmd):
    def side_effect(args):
        if args[1] == "workflow_messenger":
            raise WorkflowError("boom")
    cylc_cmd = mock_cylc_cmd(side_effect=side_effect)
    with pytest.raises(WorkflowError, match="boom"):
        play("workflow")
    assert cylc_cmd.call_count == 3
    assert cylc_cmd.call_args_list[0][0][0] == ["play", "workflow"]
    assert cylc_cmd.call_args_list[1][0][0] == ["play", "workflow_messenger"]
    assert cylc_cmd.call_args_list[2][0][0] == ["stop", "workflow"]
