import shutil
import os
import logging
from pathlib import Path

from .types import JobRunnerError
from jinja2 import Template

logger = logging.getLogger(__name__)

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
