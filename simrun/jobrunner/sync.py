import shutil
import os
import logging
from pathlib import Path
from importlib.resources import files
from jinja2 import Template

from .types import JobRunnerError
from .cylc import _run_cmd

logger = logging.getLogger(__name__)


def get_src_dir(workflow_name: str) -> Path:
    return Path.home() / ".simrun/cylc-src" / workflow_name


def get_messenger_workflow_name(workflow_name: str) -> str:
    return f"{workflow_name}_messenger"


def get_main_flow_content() -> str:
    path = files("simrun.data").joinpath("main_flow.cylc")
    return path.read_text()


def get_message_flow_content() -> str:
    path = files("simrun.data").joinpath("message_flow.cylc")
    return path.read_text()


def rm_src(workflow_name: str):
    src_dir = get_src_dir(workflow_name)
    msg_dir = get_src_dir(get_messenger_workflow_name(workflow_name))
    if src_dir.exists():
        shutil.rmtree(src_dir)
    if msg_dir.exists():
        shutil.rmtree(msg_dir)


def sync_src(workflow_name: str, inputdir: Path, job_status_url: str, token: str):
    workflow_file = inputdir / "workflow.cylc"
    if not workflow_file.exists():
        msg = f"workflow.cylc not found in {inputdir}"
        logger.error(msg)
        raise JobRunnerError(msg)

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


def _get_rsync_cmd() -> str:
    env_rsync = os.environ.get("RSYNC_BIN")
    if env_rsync:
        if Path(env_rsync).exists():
            return env_rsync
        raise JobRunnerError(f"RSYNC_BIN is set but not valid: {env_rsync}")
    rsync = shutil.which("rsync")
    if rsync:
        return rsync
    raise JobRunnerError("rsync not found. Install it or set RSYNC_BIN")
