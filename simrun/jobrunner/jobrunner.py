import enum
import asyncio
import hashlib
import json
import logging
from pathlib import Path
import shutil
from importlib.resources import files

from jinja2 import Environment, StrictUndefined

from .types import JSONDict, JobRunnerError
from .locking import with_workflow_lock
from .cylc import (
    cylc_ext_trigger,
    cylc_ping,
    cylc_play,
    cylc_stop,
    cylc_clean,
    cylc_validate,
    cylc_install,
)

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class JobState(enum.StrEnum):
    FINISHED = "finished"
    RUNNING = "running"
    FAILED = "failed"
    UNKNOWN = "unknown"
    SUBMITTED = "submitted"


def json_dumps(data: JSONDict) -> str:
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )

def hash(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def write_text(path: Path, content: str) -> None:
    path.write_text(content)

def get_src_dir(workflow_name: str) -> Path:
    return Path.home() / ".simrun/cylc-src" / workflow_name

def get_payload_dir(workflow_name: str) -> Path:
    return get_src_dir(workflow_name) / "payload"

def get_payload_file(workflow_name: str, job_id: str) -> Path:
    return get_payload_dir(workflow_name) / f"{job_id}.json"

def get_job_src_dir(workflow_name: str) -> Path:
    return get_src_dir(workflow_name) / "job_src"

def get_job_status_dir(workflow_name: str) -> Path:
    return get_src_dir(workflow_name) / "job_status"

def get_task_cmd() -> dict[str, str]:
    return {
        "cylc_vip": 'cylc vip -n "$SUBWF_ID" --no-run-name .',
        "cylc_vr": 'cylc vr "$SUBWF_ID"',
        "cylc_ping": 'cylc ping $SUBWF_ID',
        "task_pool": '$(sqlite3 "${HOME}/cylc-run/${SUBWF_ID}/log/db" "select * from task_pool")',
        "clean": 'cylc clean --yes "$SUBWF_ID"'
    }

def get_job_status_file(workflow_name: str, job_id: str) -> Path:
    return get_job_status_dir(workflow_name) / job_id


def get_jobrunner_content() -> str:
    path = files("simrun.data").joinpath("jobrunner.cylc")
    return path.read_text()

def _sync_src(workflow_name: str):
    src_dir = get_src_dir(workflow_name)
    src_dir.mkdir(parents=True, exist_ok=True)
    env = Environment(undefined=StrictUndefined)
    template = env.from_string(get_jobrunner_content())
    content = template.render(
        payload_dir=get_payload_dir(workflow_name),
        job_src_dir=get_job_src_dir(workflow_name),
        job_status_dir=get_job_status_dir(workflow_name),
        task_cmd=get_task_cmd(),
    )
    (src_dir / "flow.cylc").write_text(content)


@with_workflow_lock()
def install(
    workflow_name: str,
    timeout: int = 30,
):
    src_dir = get_src_dir(workflow_name)

    if src_dir.exists():
        logger.error(f"A workflow with the name {workflow_name} already exists")
        raise JobRunnerError(f"A workflow with the name {workflow_name} already exists")

    _sync_src(workflow_name)

    try:
        cylc_validate(str(src_dir))
        cylc_install(str(src_dir), workflow_name)
    except Exception as e:
        _rm_src(workflow_name)
        raise JobRunnerError(f"Cylc command failed: {e}") from e


@with_workflow_lock()
def play(workflow_name: str, timeout: int = 30):
    try:
        cylc_play(workflow_name)
    except Exception as e:
        raise JobRunnerError(f"cylc play failed: {e}") from e


def stop(workflow_name: str, timeout: int = 30):
    try:
        cylc_stop(workflow_name)
    except Exception as e:
        raise JobRunnerError(f"stop failed: {e}") from e


@with_workflow_lock()
def uninstall(workflow_name: str, timeout: int = 30):
    try:
        cylc_clean(workflow_name)
        _rm_src(workflow_name)
    except Exception as e:
        raise JobRunnerError(f"uninstall failed: {e}") from e


def job_state(workflow_name: str, job_id: str) -> JobState:
    status_file = get_job_status_file(workflow_name, job_id)
    if not status_file.exists():
        return JobState.UNKNOWN
    status = status_file.read_text().strip()
    if status == "finished":
        return JobState.FINISHED
    if status == "failed":
        return JobState.FAILED
    if status == "running":
        return JobState.RUNNING
    if status == "submitted":
        return JobState.SUBMITTED
    raise JobRunnerError(f"Unknown status: {status}")


def _rm_src(workflow_name: str):
    src_dir = get_src_dir(workflow_name)
    if src_dir.exists():
        shutil.rmtree(src_dir)



async def trigger(
    workflow_name: str,
    payload: JSONDict,
    timeout: int = 30,
) -> str:
    if not await asyncio.to_thread(cylc_ping, workflow_name):
        raise JobRunnerError(f"Workflow not running: {workflow_name}")

    payload_dir = get_payload_dir(workflow_name)
    await asyncio.to_thread(payload_dir.mkdir, exist_ok=True)

    status_dir = get_job_status_dir(workflow_name)
    await asyncio.to_thread(status_dir.mkdir, exist_ok=True)

    payload_str = json_dumps(payload)
    job_id = hash(payload_str)

    payload_path = get_payload_file(workflow_name, job_id)

    await asyncio.to_thread(write_text, payload_path, payload_str)

    try:
        await asyncio.to_thread(
            cylc_ext_trigger,
            workflow_name,
            "trigger",
            job_id,
        )
    except Exception as e:
        await asyncio.to_thread(payload_path.unlink, missing_ok=True)
        raise JobRunnerError(f"cylc command failed: {e}") from e

    await asyncio.to_thread(
        write_text,
        get_job_status_file(workflow_name, job_id),
        "submitted",
    )

    return job_id
