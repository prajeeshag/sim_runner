import hashlib
import json
import subprocess
import shutil
from pathlib import Path
import os
import fcntl
import time
import logging
from functools import wraps
from typing import TypeVar, ParamSpec, Callable
from importlib.resources import files
from jinja2 import Template


P = ParamSpec("P")
R = TypeVar("R")

JSON = str | int | float | bool | None | dict[str, "JSON"] | list["JSON"]
JSONDict = dict[str, JSON]

EVENT_HANDLER = "event_handler.sh"

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class WorkflowError(Exception):
    pass


def _run_cmd(cmd: list[str]) -> None:
    try:
        result = subprocess.run(cmd, text=True, capture_output=True, check=True)
    except subprocess.CalledProcessError as e:
        logger.error(f"Command failed: {e.stderr}")
        cmd_str = " ".join(cmd)
        raise WorkflowError(f"Command {cmd_str} failed: {e.stderr}") from e
    if result.stdout:
        logger.info(result.stdout.strip())


def _get_rsync_cmd() -> str:
    env_rsync = os.environ.get("RSYNC_BIN")
    if env_rsync:
        if Path(env_rsync).exists():
            return env_rsync
        raise WorkflowError(f"RSYNC_BIN is set but not valid: {env_rsync}")
    rsync = shutil.which("rsync")
    if rsync:
        return rsync
    raise WorkflowError("rsync not found. Install it or set RSYNC_BIN")


def get_src_dir(workflow_name: str) -> Path:
    return Path.home() / ".simrun/cylc-src" / workflow_name


def get_messenger_workflow_name(workflow_name: str) -> str:
    return f"{workflow_name}_messenger"


def _get_lock_file(workflow_name: str) -> Path:
    """Get the lock file path for a workflow"""
    lock_dir = Path.home() / ".simrun/cylc-src" / ".locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    return lock_dir / f"{workflow_name}.lock"


def _acquire_workflow_lock(workflow_name: str, timeout: int = 30):
    """
    Acquire an exclusive lock for a workflow.
    Returns a file handle that should be closed when done.
    Raises TimeoutError if lock cannot be acquired within timeout.
    """
    lock_file = _get_lock_file(workflow_name)
    lock_fd = open(lock_file, "w")

    start_time = time.time()
    while True:
        try:
            # Try to acquire an exclusive lock (non-blocking)
            fcntl.flock(lock_fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return lock_fd
        except IOError:
            # Lock is held by another process
            if time.time() - start_time > timeout:
                lock_fd.close()
                raise TimeoutError(
                    f"Could not acquire lock for workflow '{workflow_name}' within {timeout} seconds. "
                    "Another operation may be in progress."
                )
            # Wait a bit before retrying
            time.sleep(0.1)


def _release_workflow_lock(lock_fd):
    """Release the workflow lock"""
    if lock_fd and not lock_fd.closed:
        fcntl.flock(lock_fd.fileno(), fcntl.LOCK_UN)
        lock_fd.close()


def with_workflow_lock(timeout: int = 30) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """
    Decorator that adds workflow locking to a command function.
    The decorated function must have 'workflow_name' as its first parameter.
    Args:
        timeout: Lock timeout in seconds (default: 30)

    Usage:
        @with_workflow_lock(timeout=60)
        def my_command(workflow_name: str, other_args...):
            # Command implementation
            pass
    """

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            workflow_name = args[0] if args else kwargs["workflow_name"]
            # Get timeout from kwargs if provided, otherwise use decorator default
            lock_timeout = kwargs.pop("timeout", timeout)
            lock_fd = None
            try:
                # Acquire lock for this workflow
                lock_fd = _acquire_workflow_lock(workflow_name, lock_timeout)  # type: ignore
                logger.info(f"Lock acquired for workflow: {workflow_name}")
                # Call the original function
                result = func(*args, **kwargs)
                return result
            except TimeoutError as e:
                logger.error(f"Lock acquisition failed: {e}")
                raise WorkflowError(f"Lock acquisition failed: {e}") from e
            finally:
                # Always release the lock
                if lock_fd is not None:
                    _release_workflow_lock(lock_fd)
                    logger.info(f"Lock released for workflow: {workflow_name}")

        return wrapper

    return decorator


def _rm_src(workflow_name: str):
    src_dir = get_src_dir(workflow_name)
    msg_dir = get_src_dir(get_messenger_workflow_name(workflow_name))
    if src_dir.exists():
        shutil.rmtree(src_dir)
    if msg_dir.exists():
        shutil.rmtree(msg_dir)


def _run_rsync(src_dir: Path):
    _run_cmd([_get_rsync_cmd(), "-av", "--delete", str(Path.cwd()), str(src_dir)])


def get_main_flow_content() -> str:
    path = files("simrun.data").joinpath("main_flow.cylc")
    return path.read_text()


def get_message_flow_content() -> str:
    path = files("simrun.data").joinpath("message_flow.cylc")
    return path.read_text()


def _cylc_cmd(cmd: list[str]) -> None:
    _run_cmd(["cylc", *cmd])


def _cylc_play(workflow_name: str):
    _cylc_cmd(["play", workflow_name])


def _cylc_install(src_dir: str):
    _cylc_cmd(["install", str(src_dir)])


def _cylc_stop(workflow_name: str):
    _cylc_cmd(["stop", workflow_name])


def _cylc_clean(workflow_name: str):
    _cylc_cmd(["clean", workflow_name, "--yes"])


def _cylc_validate(src_dir: str):
    _cylc_cmd(["validate", str(src_dir)])


def _sync_src(workflow_name: str, inputdir: Path, job_status_url: str, token: str):
    workflow_file = inputdir / "workflow.cylc"
    if not workflow_file.exists():
        msg = f"workflow.cylc not found in {inputdir}"
        logger.error(msg)
        raise WorkflowError(msg)

    src_dir = get_src_dir(workflow_name)
    messenger_dir = get_src_dir(get_messenger_workflow_name(workflow_name))

    _run_cmd([_get_rsync_cmd(), "-av", "--delete", f"{inputdir}/", f"{src_dir}/"])

    shutil.copy(src_dir / "workflow.cylc", src_dir / "flow.cylc")
    flow_content = get_main_flow_content()
    with open(src_dir / "flow.cylc", "a") as f:
        f.write(flow_content)

    rendered = Template(get_message_flow_content()).render(
        job_status_url=job_status_url, token=token
    )
    output_path = messenger_dir / "flow.cylc"
    messenger_dir.mkdir()
    output_path.write_text(rendered)


@with_workflow_lock()
def install(
    workflow_name: str,
    inputdir: Path,
    job_status_url: str,
    token: str,
    timeout: int = 30,
):
    """Install a workflow"""

    src_dir = get_src_dir(workflow_name)
    messenger_name = get_messenger_workflow_name(workflow_name)
    msg_dir = get_src_dir(messenger_name)

    if src_dir.exists() or msg_dir.exists():
        logger.error(f"A workflow with the name {workflow_name} already exists")
        raise WorkflowError(f"A workflow with the name {workflow_name} already exists")

    _sync_src(workflow_name, inputdir, job_status_url, token)

    try:
        _cylc_validate(str(src_dir))
        _cylc_validate(str(msg_dir))
        _cylc_install(str(src_dir))
        _cylc_install(str(msg_dir))
    except WorkflowError:
        _rm_src(workflow_name)
        raise


@with_workflow_lock()
def play(workflow_name: str, timeout: int = 30):
    messenger_name = get_messenger_workflow_name(workflow_name)
    _cylc_play(workflow_name)
    try:
        _cylc_play(messenger_name)
    except Exception:
        _cylc_stop(workflow_name)
        raise


@with_workflow_lock()
def stop(workflow_name: str, timeout: int = 30):
    messenger_name = get_messenger_workflow_name(workflow_name)
    _cylc_stop(workflow_name)
    _cylc_stop(messenger_name)


@with_workflow_lock()
def uninstall(workflow_name: str, timeout: int = 30):
    """Clean a workflow with synchronized access"""
    _cylc_clean(workflow_name)
    _cylc_clean(get_messenger_workflow_name(workflow_name))
    _rm_src(workflow_name)


@with_workflow_lock()
def trigger(workflow_name: str, task_id: str, payload: JSONDict, timeout: int = 30):
    """
    Trigger a task with synchronized access per workflow.
    """
    src_dir = get_src_dir(workflow_name)

    payload_dir = src_dir / "payloads"

    # TODO: Validate of payload

    try:
        payload_dir.mkdir(exist_ok=True)
    except FileNotFoundError:
        logger.error(f"Workflow directory not found: {src_dir}")
        raise WorkflowError(f"Workflow directory not found: {src_dir}")

    payload_str = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    payload_path = payload_dir / f"{task_id}.json"

    with open(payload_path, "w") as f:
        f.write(payload_str)

    _cylc_cmd(["vr", workflow_name, "--yes"])
    _cylc_cmd(["ext-trigger", workflow_name, "trigger", task_id])
