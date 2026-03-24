"""Tests for the uninstall command"""

from simrun.jobrunner.jobrunner import (
    uninstall,
    get_src_dir,
    get_messenger_workflow_name,
)


class TestUnInstall:
    """Tests for uninstall command"""

    def test_uninstall_success(self, mocker, mock_cylc_cmd):
        """Test that uninstall succeeds when workflow exists"""
        workflow = "workflow1"
        messenger = get_messenger_workflow_name(workflow)
        src_dir = get_src_dir(workflow)
        msg_dir = get_src_dir(messenger)
        src_dir.mkdir(parents=True)
        msg_dir.mkdir(parents=True)

        # mock _cylc_cmd to avoid actually running cylc clean
        cylc_cmd = mock_cylc_cmd()

        uninstall(workflow)

        assert cylc_cmd.call_count == 2
        assert cylc_cmd.call_args_list[0][0][0] == ["clean", workflow, "--yes"]
        assert cylc_cmd.call_args_list[1][0][0] == ["clean", messenger, "--yes"]
        assert not src_dir.exists()
        assert not msg_dir.exists()
