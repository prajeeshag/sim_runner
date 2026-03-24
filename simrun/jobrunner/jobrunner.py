import json
import logging
from pathlib import Path

from .types import JSONDict, JobRunnerError
from .locking import with_workflow_lock
from .cylc import (
    cylc_check_running,
    cylc_ext_trigger,
    cylc_play,
    cylc_stop,
    cylc_clean,
    cylc_validate,
    cylc_install,
    cylc_vr,
)
from .sync import get_src_dir, get_messenger_workflow_name, sync_src, rm_src

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@with_workflow_lock()
def install(
    workflow_name: str,
    inputdir: Path,
    job_status_url: str,
    token: str,
    timeout: int = 30,
):
    src_dir = get_src_dir(workflow_name)
    messenger_name = get_messenger_workflow_name(workflow_name)
    msg_dir = get_src_dir(messenger_name)

    if src_dir.exists() or msg_dir.exists():
        logger.error(f"A workflow with the name {workflow_name} already exists")
        raise JobRunnerError(f"A workflow with the name {workflow_name} already exists")

    sync_src(workflow_name, inputdir, job_status_url, token)

    try:
        cylc_validate(str(src_dir))
        cylc_validate(str(msg_dir))
        cylc_install(str(src_dir))
        cylc_install(str(msg_dir))
    except Exception as e:
        rm_src(workflow_name)
        raise JobRunnerError(f"Cylc command failed: {e}") from e


@with_workflow_lock()
def play(workflow_name: str, timeout: int = 30):
    messenger_name = get_messenger_workflow_name(workflow_name)
    cylc_play(workflow_name)
    try:
        cylc_play(messenger_name)
    except Exception as e:
        cylc_stop(workflow_name)
        raise JobRunnerError(f"cylc play failed: {e}") from e


@with_workflow_lock()
def stop(workflow_name: str, timeout: int = 30):
    messenger_name = get_messenger_workflow_name(workflow_name)
    cylc_stop(workflow_name)
    cylc_stop(messenger_name)


@with_workflow_lock()
def uninstall(workflow_name: str, timeout: int = 30):
    cylc_clean(workflow_name)
    cylc_clean(get_messenger_workflow_name(workflow_name))
    rm_src(workflow_name)


@with_workflow_lock()
def trigger(workflow_name: str, task_id: str, payload: JSONDict, timeout: int = 30):
    src_dir = get_src_dir(workflow_name)
    payload_dir = src_dir / "payloads"

    if not cylc_check_running(workflow_name):
        raise JobRunnerError(f"Workflow not running: {workflow_name}")

    if not cylc_check_running(get_messenger_workflow_name(workflow_name)):
        raise JobRunnerError(f"Messenger not running: {get_messenger_workflow_name(workflow_name)}")

    try:
        payload_dir.mkdir(exist_ok=True)
    except Exception as e:
        raise JobRunnerError(f"Could not create payload directory: {e}") from e

    payload_str = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    payload_path = payload_dir / f"{task_id}.json"

    with open(payload_path, "w") as f:
        f.write(payload_str)

    try:
        cylc_vr(workflow_name)
        cylc_ext_trigger(workflow_name, "trigger", task_id)
    except Exception as e:
        payload_path.unlink(missing_ok=True)
        raise JobRunnerError(f"cylc command failed: {e}") from e
