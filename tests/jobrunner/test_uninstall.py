"""Tests for the uninstall command"""

from simrun.jobrunner.jobrunner import (
    uninstall,
    get_src_dir,
)


class TestUnInstall:
    """Tests for uninstall command"""

    def test_uninstall_success(self, mocker, mock_cylc_cmd):
        """Test that uninstall succeeds when workflow exists"""
        workflow = "workflow1"
        src_dir = get_src_dir(workflow)
        src_dir.mkdir(parents=True)

        # mock _cylc_cmd to avoid actually running cylc clean
        cylc_cmd = mock_cylc_cmd()

        uninstall(workflow)

        assert cylc_cmd.call_count == 1
        assert cylc_cmd.call_args_list[0][0][0] == ["clean", workflow, "--yes"]
        assert not src_dir.exists()
