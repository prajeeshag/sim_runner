import fcntl
import time
import logging
from pathlib import Path
from functools import wraps
from typing import TypeVar, ParamSpec, Callable

from .types import JobRunnerError

P = ParamSpec("P")
R = TypeVar("R")

logger = logging.getLogger(__name__)


def _get_lock_file(workflow_name: str) -> Path:
    lock_dir = Path("/tmp/.simrun/.locks")
    lock_dir.mkdir(parents=True, exist_ok=True)
    return lock_dir / f"{workflow_name}.lock"


def _acquire_workflow_lock(workflow_name: str, timeout: int = 30):
    lock_file = _get_lock_file(workflow_name)
    lock_fd = open(lock_file, "w")

    start_time = time.time()
    while True:
        try:
            fcntl.flock(lock_fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return lock_fd
        except IOError:
            if time.time() - start_time > timeout:
                lock_fd.close()
                raise TimeoutError(
                    f"Could not acquire lock for workflow '{workflow_name}' within {timeout} seconds. "
                    "Another operation may be in progress."
                )
            time.sleep(0.1)


def _release_workflow_lock(lock_fd):
    if lock_fd and not lock_fd.closed:
        fcntl.flock(lock_fd.fileno(), fcntl.LOCK_UN)
        lock_fd.close()


def with_workflow_lock(timeout: int = 30) -> Callable[[Callable[P, R]], Callable[P, R]]:
    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            workflow_name = args[0] if args else kwargs["workflow_name"]
            lock_timeout = kwargs.pop("timeout", timeout)
            lock_fd = None
            try:
                lock_fd = _acquire_workflow_lock(workflow_name, lock_timeout)  # type: ignore
                logger.info(f"Lock acquired for workflow: {workflow_name}")
                result = func(*args, **kwargs)
                return result
            except TimeoutError as e:
                logger.error(f"Lock acquisition failed: {e}")
                raise JobRunnerError(f"Lock acquisition failed: {e}") from e
            finally:
                if lock_fd is not None:
                    _release_workflow_lock(lock_fd)
                    logger.info(f"Lock released for workflow: {workflow_name}")

        return wrapper

    return decorator
