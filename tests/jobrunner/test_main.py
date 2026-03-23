import time
import subprocess
from pathlib import Path
from unittest.mock import MagicMock, mock_open, call
import pytest
import typer
import logging
from simrun.jobrunner.main import (
    install,
    WorkflowError,
    EVENT_HANDLER,
    uninstall,
    _acquire_workflow_lock,
    _release_workflow_lock,
    with_workflow_lock,
    trigger,
    get_src_dir,
    get_messenger_workflow_name,
    get_main_flow_content,
    get_message_flow_content,
)
import multiprocessing


def get_cylc_cmd(mocker, side_effect=None):
    return mocker.patch("simrun.jobrunner.main._cylc_cmd", side_effect=side_effect)


class TestInstall:
    """Tests for install command"""

    def test_install_fail_src_exist(self, mocker, input_dir, mock_home):
        """Test that install fails when source directory already exists"""
        workflow_name = "existing_workflow"
        get_src_dir(workflow_name).mkdir(parents=True)
        with pytest.raises(WorkflowError) as e:
            install(workflow_name)
        assert (
            str(e.value) == f"A workflow with the name {workflow_name} already exists"
        )

    def test_install_fail_workflow_file_not_exist(self, mocker, input_dir, mock_home):
        """Test that install fails when workflow file does't exist"""
        inputdir = input_dir
        workflow = "test_workflow1"
        with pytest.raises(
            WorkflowError, match=f"workflow.cylc not found in {inputdir}"
        ):
            install(workflow, inputdir=inputdir)

    def test_install_fail_rsync_not_found(self, mocker, input_dir, mock_home):
        """Test that install fails when rsync is not found"""
        inputdir = input_dir
        workflow = "workflow1"
        (input_dir / "workflow.cylc").write_text("")
        mocker.patch("shutil.which", return_value=None)

        with pytest.raises(
            WorkflowError, match=f"rsync not found. Install it or set RSYNC_BIN"
        ):
            install(workflow, inputdir=inputdir)

    def test_install_fail_RSYNC_BIN_invalid(self, mocker, input_dir, mock_home):
        """Test that install fails when RSYNC_BIN is invalid"""
        inputdir = input_dir
        workflow = "workflow1"
        (input_dir / "workflow.cylc").write_text("")
        # Set an invalid RSYNC_BIN environment variable
        mocker.patch("os.environ", {"RSYNC_BIN": "/invalid/path/rsync"})

        with pytest.raises(
            WorkflowError, match=f"RSYNC_BIN is set but not valid: /invalid/path/rsync"
        ):
            install(workflow, inputdir=inputdir)

    def test_install_fail_cylc_validate_fails(self, mocker, input_dir, mock_home):
        """Test that install fails when cylc validate fails"""
        inputdir = input_dir
        (input_dir / "workflow.cylc").write_text("")
        workflow = "workflow1"

        src_dir = get_src_dir(workflow)
        msg_dir = get_src_dir(get_messenger_workflow_name(workflow))

        def side_effect(arg):
            if arg[0] == "validate":
                raise WorkflowError("boom")

        cylc_cmd = get_cylc_cmd(mocker, side_effect=side_effect)

        with pytest.raises(WorkflowError, match=f"boom"):
            install(workflow, inputdir=inputdir)

        cylc_cmd.assert_called_once_with(["validate", str(src_dir)])
        assert not src_dir.exists()
        assert not msg_dir.exists()

    def test_install_fail_cylc_install_fails(self, mocker, input_dir, mock_home):
        """Test that install fails when cylc validate fails"""
        inputdir = input_dir
        (input_dir / "workflow.cylc").write_text("")
        workflow = "workflow1"

        src_dir = get_src_dir(workflow)
        msg_dir = get_src_dir(get_messenger_workflow_name(workflow))

        def side_effect(arg):
            if arg[0] == "install":
                raise WorkflowError("boom")

        cylc_cmd = get_cylc_cmd(mocker, side_effect=side_effect)

        with pytest.raises(WorkflowError, match=f"boom"):
            install(workflow, inputdir=inputdir)

        assert cylc_cmd.call_count == 3
        assert cylc_cmd.call_args_list[0][0][0] == ["validate", str(src_dir)]
        assert cylc_cmd.call_args_list[1][0][0] == ["validate", str(msg_dir)]
        assert cylc_cmd.call_args_list[2][0][0] == ["install", str(src_dir)]
        assert not src_dir.exists()
        assert not msg_dir.exists()

    def test_install_fail_cylc_play_fails(self, mocker, input_dir, mock_home):
        """Test that install fails when cylc validate fails"""
        inputdir = input_dir
        (input_dir / "workflow.cylc").write_text("")
        workflow = "workflow1"

        src_dir = get_src_dir(workflow)
        msg_dir = get_src_dir(get_messenger_workflow_name(workflow))

        def side_effect(arg):
            if arg[0] == "play":
                raise WorkflowError("boom")

        cylc_cmd = get_cylc_cmd(mocker, side_effect=side_effect)

        with pytest.raises(WorkflowError, match=f"boom"):
            install(workflow, inputdir=inputdir)

        assert cylc_cmd.call_count == 7
        assert cylc_cmd.call_args_list[0][0][0] == ["validate", str(src_dir)]
        assert cylc_cmd.call_args_list[1][0][0] == ["validate", str(msg_dir)]
        assert cylc_cmd.call_args_list[2][0][0] == ["install", str(src_dir)]
        assert cylc_cmd.call_args_list[3][0][0] == ["install", str(msg_dir)]
        assert cylc_cmd.call_args_list[4][0][0] == ["play", workflow]
        assert cylc_cmd.call_args_list[5][0][0] == ["clean", workflow, "--yes"]
        assert cylc_cmd.call_args_list[6][0][0] == [
            "clean",
            get_messenger_workflow_name(workflow),
            "--yes",
        ]

        assert not src_dir.exists()
        assert not msg_dir.exists()

    def test_install_success(self, mocker, input_dir, mock_home):
        """Test that install succeeds when workflow file is valid"""

        # Setup
        workflow = "test_workflow1"
        messenger_workflow = f"{workflow}_messenger"

        cylc_cmd = get_cylc_cmd(mocker)
        mock_get_main_flow_content = mocker.patch(
            "simrun.jobrunner.main.get_main_flow_content"
        )
        mock_get_message_flow_content = mocker.patch(
            "simrun.jobrunner.main.get_message_flow_content"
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

        install(workflow, inputdir=input_dir)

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

        assert cylc_cmd.call_count == 6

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

        assert cylc_cmd.call_args_list[4][0][0] == ["play", workflow]

        assert cylc_cmd.call_args_list[5][0][0] == ["play", messenger_workflow]


class TestUnInstall:
    """Tests for uninstall command"""

    def test_uninstall_success(self, mocker, input_dir, mock_home):
        """Test that install succeeds when workflow file is valid"""
        workflow = "workflow1"
        messenger = get_messenger_workflow_name(workflow)
        src_dir = get_src_dir(workflow)
        msg_dir = get_src_dir(messenger)
        src_dir.mkdir(parents=True)
        msg_dir.mkdir(parents=True)

        # mock _run_cmd to avoid actually running cylc play
        cylc_cmd = get_cylc_cmd(mocker)

        uninstall(workflow)

        assert cylc_cmd.call_count == 2
        assert cylc_cmd.call_args_list[0][0][0] == ["clean", workflow, "--yes"]
        assert cylc_cmd.call_args_list[1][0][0] == ["clean", messenger, "--yes"]
        assert not src_dir.exists()
        assert not msg_dir.exists()


def test_lock_blocks_and_retries(tmp_path):
    wf = "wf1"
    fd1 = _acquire_workflow_lock(wf, timeout=1)
    start = time.time()
    with pytest.raises(TimeoutError):
        _acquire_workflow_lock(wf, timeout=1)
    elapsed = time.time() - start
    assert elapsed >= 1  # ensures retry loop happened
    _release_workflow_lock(fd1)


def _try_lock(wf, q):
    try:
        fd = _acquire_workflow_lock(wf, timeout=1)
        _release_workflow_lock(fd)
        q.put("acquired")
    except TimeoutError:
        q.put("timeout")


def test_lock_exclusive():
    wf = "wf2"
    q = multiprocessing.Queue()
    fd = _acquire_workflow_lock(wf, timeout=1)
    p = multiprocessing.Process(target=_try_lock, args=(wf, q))
    p.start()
    p.join()
    result = q.get()
    assert result == "timeout"
    _release_workflow_lock(fd)


def test_lock_release_allows_reacquire():
    wf = "wf3"

    fd = _acquire_workflow_lock(wf, timeout=1)
    _release_workflow_lock(fd)

    # Should succeed now
    fd2 = _acquire_workflow_lock(wf, timeout=1)
    _release_workflow_lock(fd2)


def test_release_called_even_if_fd_zero(mocker):
    wf = "wf4"

    fake_fd = mocker.Mock()
    fake_fd.closed = False
    fake_fd.fileno.return_value = 0  # simulate fd=0

    flock = mocker.patch("fcntl.flock")

    _release_workflow_lock(fake_fd)

    flock.assert_called_once()
    fake_fd.close.assert_called_once()


def test_decorator_releases_lock_on_error(mocker):
    wf = "wf5"

    acquire = mocker.patch("simrun.jobrunner.main._acquire_workflow_lock")
    release = mocker.patch("simrun.jobrunner.main._release_workflow_lock")

    acquire.return_value = object()

    @with_workflow_lock()
    def failing(wf):
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        failing(wf)

    release.assert_called_once()


def test_exception_chaining(mocker):
    wf = "wf6"

    mocker.patch(
        "simrun.jobrunner.main._acquire_workflow_lock",
        side_effect=TimeoutError("timeout"),
    )

    @with_workflow_lock()
    def func(wf):
        pass

    with pytest.raises(WorkflowError) as e:
        func(wf)

    assert isinstance(e.value.__cause__, TimeoutError)


def _run_locked(func, wf, q):
    start = time.time()
    func(wf)
    end = time.time()
    q.put((start, end))


@with_workflow_lock(timeout=5)
def slow_func(workflow_name: str):
    import time

    time.sleep(1)


def test_decorated_runs_sequentially(tmp_path):
    wf = "wf_seq"
    q = multiprocessing.Queue()

    # start first process
    p1 = multiprocessing.Process(target=_run_locked, args=(slow_func, wf, q))
    p1.start()

    time.sleep(0.02)  # ensure p1 acquires lock first

    # start second process
    p2 = multiprocessing.Process(target=_run_locked, args=(slow_func, wf, q))
    p2.start()

    p1.join()
    p2.join()

    (s1, e1) = q.get()
    (s2, e2) = q.get()

    # Sort by start time
    (s1, e1), (s2, e2) = sorted([(s1, e1), (s2, e2)])

    assert s2 < e1  # overlapped attempt
    assert e2 > e1  # but actually executed after lock released

    # Stronger assertion (optional)
    assert e2 - s2 >= 1  # second actually waited + executed


class TestTrigger:
    def test_trigger_fail_workflow_directory_not_found(self):
        with pytest.raises(WorkflowError, match="Workflow directory not found"):
            trigger(
                "non_existent_workflow",
                "id",
                {},
            )

    def test_trigger_success(self, mock_home, input_dir, mocker):
        workflow = "workflow1"
        src_dir = get_src_dir(workflow)
        src_dir.mkdir(parents=True)

        cylc_cmd = get_cylc_cmd(mocker)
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


def test_get_main_flow_content():
    content = get_main_flow_content()
    assert "message_workflow_id=${CYLC_WORKFLOW_ID}_messenger" in content


def test_get_message_flow_content():
    content = get_message_flow_content()
    assert 'external-trigger = send_message("trigger")' in content
