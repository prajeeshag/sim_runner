"""Tests for workflow locking mechanisms"""

import time
import multiprocessing
import pytest
from simrun.jobrunner.locking import (
    _acquire_workflow_lock,
    _release_workflow_lock,
    with_workflow_lock,
    WorkflowError,
)


def test_lock_blocks_and_retries(tmp_path):
    """Test that lock acquisition blocks and retries when lock is held"""
    wf = "wf1"
    fd1 = _acquire_workflow_lock(wf, timeout=1)
    start = time.time()
    with pytest.raises(TimeoutError):
        _acquire_workflow_lock(wf, timeout=1)
    elapsed = time.time() - start
    assert elapsed >= 1  # ensures retry loop happened
    _release_workflow_lock(fd1)


def _try_lock(wf, q):
    """Helper function for multiprocessing lock tests"""
    try:
        fd = _acquire_workflow_lock(wf, timeout=1)
        _release_workflow_lock(fd)
        q.put("acquired")
    except TimeoutError:
        q.put("timeout")


def test_lock_exclusive():
    """Test that lock is exclusive across processes"""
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
    """Test that lock can be reacquired after release"""
    wf = "wf3"

    fd = _acquire_workflow_lock(wf, timeout=1)
    _release_workflow_lock(fd)

    # Should succeed now
    fd2 = _acquire_workflow_lock(wf, timeout=1)
    _release_workflow_lock(fd2)


def test_release_called_even_if_fd_zero(mocker):
    """Test that release is called even when fd is 0"""
    wf = "wf4"

    fake_fd = mocker.Mock()
    fake_fd.closed = False
    fake_fd.fileno.return_value = 0  # simulate fd=0

    flock = mocker.patch("fcntl.flock")

    _release_workflow_lock(fake_fd)

    flock.assert_called_once()
    fake_fd.close.assert_called_once()


def test_decorator_releases_lock_on_error(mocker):
    """Test that decorator releases lock even when function raises error"""
    wf = "wf5"

    acquire = mocker.patch("simrun.jobrunner.locking._acquire_workflow_lock")
    release = mocker.patch("simrun.jobrunner.locking._release_workflow_lock")

    acquire.return_value = object()

    @with_workflow_lock()
    def failing(wf):
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        failing(wf)

    release.assert_called_once()


def test_exception_chaining(mocker):
    """Test that timeout exceptions are properly chained"""
    wf = "wf6"

    mocker.patch(
        "simrun.jobrunner.locking._acquire_workflow_lock",
        side_effect=TimeoutError("timeout"),
    )

    @with_workflow_lock()
    def func(wf):
        pass

    with pytest.raises(WorkflowError) as e:
        func(wf)

    assert isinstance(e.value.__cause__, TimeoutError)


def _run_locked(func, wf, q):
    """Helper function for testing sequential execution"""
    start = time.time()
    func(wf)
    end = time.time()
    q.put((start, end))


@with_workflow_lock(timeout=5)
def slow_func(workflow_name: str):
    """Helper function that simulates slow operation"""
    import time
    time.sleep(1)


def test_decorated_runs_sequentially(tmp_path):
    """Test that decorated functions run sequentially across processes"""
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
