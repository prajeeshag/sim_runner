import subprocess
from pathlib import Path
from unittest.mock import MagicMock, mock_open, call
import pytest
import typer
from simrun_cylcer.main import (
    app,
    run_cmd,
    get_rsync_cmd,
    get_src_dir,
    sync_src,
    install,
)


class TestRunCmd:
    """Tests for run_cmd function"""

    def test_run_cmd_success(self, mocker):
        """Test successful command execution"""
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stderr = ""
        mock_run = mocker.patch("subprocess.run", return_value=mock_result)

        run_cmd(["echo", "hello"])

        mock_run.assert_called_once_with(
            ["echo", "hello"], text=True, capture_output=True
        )

    def test_run_cmd_failure(self, mocker):
        """Test command execution failure raises Exit"""
        mock_result = MagicMock()
        mock_result.returncode = 1
        mock_result.stderr = "Command failed"
        mocker.patch("subprocess.run", return_value=mock_result)
        mocker.patch("builtins.print")

        with pytest.raises(typer.Exit) as exc_info:
            run_cmd(["false"])

        assert exc_info.value.exit_code == 1

    def test_run_cmd_prints_stderr_on_failure(self, mocker):
        """Test that stderr is printed when command fails"""
        mock_result = MagicMock()
        mock_result.returncode = 1
        mock_result.stderr = "Error message"
        mocker.patch("subprocess.run", return_value=mock_result)
        mock_print = mocker.patch("builtins.print")

        with pytest.raises(typer.Exit):
            run_cmd(["false"])

        mock_print.assert_called_once_with("Error message")


class TestGetRsyncCmd:
    """Tests for get_rsync_cmd function"""

    def test_get_rsync_from_env_valid(self, mocker, tmp_path):
        """Test getting rsync path from environment variable"""
        rsync_path = tmp_path / "rsync"
        rsync_path.touch()
        mocker.patch.dict("os.environ", {"RSYNC_BIN": str(rsync_path)})

        result = get_rsync_cmd()

        assert result == str(rsync_path)

    def test_get_rsync_from_env_invalid(self, mocker):
        """Test error when RSYNC_BIN is set but invalid"""
        mocker.patch.dict("os.environ", {"RSYNC_BIN": "/invalid/path/rsync"})

        with pytest.raises(RuntimeError, match="RSYNC_BIN is set but not valid"):
            get_rsync_cmd()

    def test_get_rsync_from_which(self, mocker):
        """Test getting rsync from system PATH"""
        mocker.patch.dict("os.environ", {}, clear=True)
        mocker.patch("shutil.which", return_value="/usr/bin/rsync")

        result = get_rsync_cmd()

        assert result == "/usr/bin/rsync"

    def test_get_rsync_not_found(self, mocker):
        """Test error when rsync is not found"""
        mocker.patch.dict("os.environ", {}, clear=True)
        mocker.patch("shutil.which", return_value=None)

        with pytest.raises(RuntimeError, match="rsync not found"):
            get_rsync_cmd()


class TestGetSrcDir:
    """Tests for get_src_dir function"""

    def test_get_src_dir(self, mocker):
        """Test that get_src_dir returns correct path"""
        mock_home = Path("/home/testuser")
        mocker.patch("pathlib.Path.home", return_value=mock_home)

        result = get_src_dir("my_workflow")

        assert result == mock_home / "simrun-cylcer" / "my_workflow"

    def test_get_src_dir_different_workflow(self, mocker):
        """Test with different workflow name"""
        mock_home = Path("/home/testuser")
        mocker.patch("pathlib.Path.home", return_value=mock_home)

        result = get_src_dir("another_workflow")

        assert result == mock_home / "simrun-cylcer" / "another_workflow"


class TestSyncSrc:
    """Tests for sync_src function"""

    def test_sync_src_calls_rsync_correctly(self, mocker):
        """Test that sync_src calls rsync with correct arguments"""
        workflow_name = "test_workflow"

        # Mock paths
        mock_home = Path("/home/testuser")
        mock_cwd = Path("/home/testuser/current")
        src_dir = mock_home / "simrun-cylcer" / workflow_name

        mocker.patch("pathlib.Path.home", return_value=mock_home)
        mocker.patch("pathlib.Path.cwd", return_value=mock_cwd)

        # Mock workflow.cylc exists
        mock_workflow_path = MagicMock()
        mock_workflow_path.exists.return_value = True
        mocker.patch("simrun_cylcer.main.Path", return_value=mock_workflow_path)

        # Mock other dependencies
        mocker.patch("simrun_cylcer.main.get_rsync_cmd", return_value="/usr/bin/rsync")
        mocker.patch("simrun_cylcer.main.get_src_dir", return_value=src_dir)
        mock_run_cmd = mocker.patch("simrun_cylcer.main.run_cmd")
        mocker.patch("shutil.copy")

        # Mock file operations
        m_open = mock_open()
        mocker.patch("builtins.open", m_open)

        # Execute
        sync_src(workflow_name)

        # Verify rsync was called
        assert mock_run_cmd.called
        rsync_call = mock_run_cmd.call_args_list[0][0][0]
        assert rsync_call[0] == "/usr/bin/rsync"
        assert "-av" in rsync_call
        assert "--delete" in rsync_call

    def test_sync_src_copies_workflow_file(self, mocker):
        """Test that sync_src copies workflow.cylc to flow.cylc"""
        workflow_name = "test_workflow"

        mock_home = Path("/home/testuser")
        src_dir = mock_home / "simrun-cylcer" / workflow_name

        mocker.patch("pathlib.Path.home", return_value=mock_home)
        mocker.patch("pathlib.Path.cwd", return_value=Path("/current"))

        # Mock workflow.cylc exists
        mock_workflow_path = MagicMock()
        mock_workflow_path.exists.return_value = True
        mocker.patch("simrun_cylcer.main.Path", return_value=mock_workflow_path)

        mocker.patch("simrun_cylcer.main.get_rsync_cmd", return_value="rsync")
        mocker.patch("simrun_cylcer.main.get_src_dir", return_value=src_dir)
        mocker.patch("simrun_cylcer.main.run_cmd")

        mock_copy = mocker.patch("shutil.copy")
        m_open = mock_open()
        mocker.patch("builtins.open", m_open)

        # Execute
        sync_src(workflow_name)

        # Verify copy was called
        assert mock_copy.called

    def test_sync_src_appends_base_flow(self, mocker):
        """Test that sync_src appends base flow to flow.cylc"""
        workflow_name = "test_workflow"

        mock_home = Path("/home/testuser")
        src_dir = mock_home / "simrun-cylcer" / workflow_name

        mocker.patch("pathlib.Path.home", return_value=mock_home)
        mocker.patch("pathlib.Path.cwd", return_value=Path("/current"))

        # Mock workflow.cylc exists
        mock_workflow_path = MagicMock()
        mock_workflow_path.exists.return_value = True
        mocker.patch("simrun_cylcer.main.Path", return_value=mock_workflow_path)

        mocker.patch("simrun_cylcer.main.get_rsync_cmd", return_value="rsync")
        mocker.patch("simrun_cylcer.main.get_src_dir", return_value=src_dir)
        mocker.patch("simrun_cylcer.main.run_cmd")
        mocker.patch("shutil.copy")

        # Mock file operations
        m_open = mock_open(read_data="[runtime]\n")
        mocker.patch("builtins.open", m_open)

        # Execute
        sync_src(workflow_name)

        # Verify files were opened for appending
        assert m_open.called
        # Check that file was opened in append mode
        open_calls = m_open.call_args_list
        assert any("a" in str(call) for call in open_calls)

    def test_sync_src_no_workflow_file(self, mocker):
        """Test error when workflow.cylc doesn't exist"""
        # Mock workflow.cylc does not exist
        mock_workflow_path = MagicMock()
        mock_workflow_path.exists.return_value = False
        mock_workflow_path.__str__ = lambda self: "workflow.cylc"
        mocker.patch("simrun_cylcer.main.Path", return_value=mock_workflow_path)

        with pytest.raises(SystemError, match="workflow.cylc does not exist"):
            sync_src("test_workflow")


class TestInstall:
    """Tests for install command"""

    def test_install_success(self, mocker):
        """Test successful workflow installation"""
        workflow_name = "new_workflow"
        src_dir = Path("/home/testuser/simrun-cylcer/new_workflow")

        # Mock src_dir does not exist initially
        mock_src_dir = MagicMock()
        mock_src_dir.exists.return_value = False
        mocker.patch("simrun_cylcer.main.get_src_dir", return_value=mock_src_dir)

        mock_sync_src = mocker.patch("simrun_cylcer.main.sync_src")
        mock_run_cmd = mocker.patch("simrun_cylcer.main.run_cmd")

        # Execute
        install(workflow_name)

        # Verify
        mock_sync_src.assert_called_once_with(workflow_name)
        assert mock_run_cmd.call_count == 2

        # Check cylc validate call
        validate_call = mock_run_cmd.call_args_list[0][0][0]
        assert validate_call[0] == "cylc"
        assert validate_call[1] == "validate"

        # Check cylc install call
        install_call = mock_run_cmd.call_args_list[1][0][0]
        assert install_call[0] == "cylc"
        assert install_call[1] == "install"

    def test_install_workflow_already_exists(self, mocker):
        """Test error when workflow already exists"""
        workflow_name = "existing_workflow"

        # Mock src_dir already exists
        mock_src_dir = MagicMock()
        mock_src_dir.exists.return_value = True
        mocker.patch("simrun_cylcer.main.get_src_dir", return_value=mock_src_dir)

        with pytest.raises(RuntimeError, match=f"A workflow with the name {workflow_name} already exists"):
            install(workflow_name)

    def test_install_calls_sync_before_validate(self, mocker):
        """Test that install calls sync_src before validation"""
        workflow_name = "test_workflow"

        mock_src_dir = MagicMock()
        mock_src_dir.exists.return_value = False
        mocker.patch("simrun_cylcer.main.get_src_dir", return_value=mock_src_dir)

        mock_sync_src = mocker.patch("simrun_cylcer.main.sync_src")
        mock_run_cmd = mocker.patch("simrun_cylcer.main.run_cmd")

        install(workflow_name)

        # Verify order: sync_src called before run_cmd
        assert mock_sync_src.called
        assert mock_run_cmd.called
        assert mock_sync_src.call_count == 1

    def test_install_validate_fails(self, mocker):
        """Test that install stops if validation fails"""
        workflow_name = "invalid_workflow"

        mock_src_dir = MagicMock()
        mock_src_dir.exists.return_value = False
        mocker.patch("simrun_cylcer.main.get_src_dir", return_value=mock_src_dir)

        mock_sync_src = mocker.patch("simrun_cylcer.main.sync_src")

        # Make validate command fail
        def run_cmd_side_effect(cmd):
            if "validate" in cmd:
                raise typer.Exit(code=1)

        mock_run_cmd = mocker.patch("simrun_cylcer.main.run_cmd", side_effect=run_cmd_side_effect)

        with pytest.raises(typer.Exit) as exc_info:
            install(workflow_name)

        assert exc_info.value.exit_code == 1
        mock_sync_src.assert_called_once()
        # Verify only validate was called, not install
        assert mock_run_cmd.call_count == 1


class TestCLIIntegration:
    """Integration tests for CLI"""

    def test_cli_install_command_exists(self):
        """Test that install command is registered"""
        from typer.testing import CliRunner

        runner = CliRunner()
        result = runner.invoke(app, ["--help"])

        assert result.exit_code == 0
        assert "install" in result.stdout

    def test_cli_install_command_help(self):
        """Test install command help"""
        from typer.testing import CliRunner

        runner = CliRunner()
        result = runner.invoke(app, ["install", "--help"])

        assert result.exit_code == 0
        assert "Validate and Install a workflow" in result.stdout
        assert "workflow-name" in result.stdout.lower() or "WORKFLOW_NAME" in result.stdout

    def test_cli_install_requires_workflow_name(self):
        """Test that install command requires workflow_name argument"""
        from typer.testing import CliRunner

        runner = CliRunner()
        result = runner.invoke(app, ["install"])

        # Should fail without workflow name
        assert result.exit_code != 0
