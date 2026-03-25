import logging
import subprocess

from simrun.jobrunner.utils import get_cylc_executable

logger = logging.getLogger(__name__)

CYLC_CMD = get_cylc_executable()


def _run_cmd(cmd: list[str]) -> str:
    try:
        result = subprocess.run(cmd, text=True, capture_output=True, check=True)
    except subprocess.CalledProcessError as e:
        logger.error(f"Command failed: {e.stderr}")
        raise
    if result.stdout:
        logger.info(result.stdout.strip())
    return result.stdout.strip()


def _cylc_cmd(cmd: list[str]) -> str:
    return _run_cmd([CYLC_CMD, *cmd])


def cylc_play(workflow_name: str):
    _cylc_cmd(["play", workflow_name])


def cylc_install(src_dir: str, workflow_name: str):
    _cylc_cmd(["install", "--no-run-name", "-n", workflow_name, str(src_dir)])


def cylc_stop(workflow_name: str):
    _cylc_cmd(["stop", workflow_name])


def cylc_clean(workflow_name: str):
    _cylc_cmd(["clean", workflow_name, "--yes"])


def cylc_validate(src_dir: str):
    _cylc_cmd(["validate", str(src_dir)])


def cylc_ext_trigger(workflow_name: str, trigger_name: str, trigger_id: str):
    _cylc_cmd(["ext-trigger", workflow_name, trigger_name, trigger_id])


def cylc_vr(workflow_name: str):
    _cylc_cmd(["vr", workflow_name, "--yes"])


def cylc_ping(workflow_name: str) -> bool:
    try:
        _cylc_cmd(["ping", workflow_name])
        return True
    except subprocess.CalledProcessError:
        return False
