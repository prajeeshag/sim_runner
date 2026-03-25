import asyncio
import subprocess
import time
from pathlib import Path

import pytest

from simrun.jobrunner.jobrunner import (
    JobPayload,
    JobState,
    get_job_cylc_job_id,
    get_job_src_dir,
    install,
    job_state,
    play,
    stop,
    trigger,
    uninstall,
)


def force_clean(workflow_name: str) -> None:
    subprocess.run(["cylc", "stop", "--now", "--now", workflow_name])
    while True:
        try:
            subprocess.run(["cylc", "ping", workflow_name], check=True)
        except subprocess.CalledProcessError:
            break
        time.sleep(1)
    uninstall(workflow_name)


def stop_and_wait(workflow_name: str) -> None:
    stop(workflow_name)
    while True:
        try:
            subprocess.run(["cylc", "ping", workflow_name], check=True)
        except subprocess.CalledProcessError:
            break
        time.sleep(1)


@pytest.mark.asyncio
async def test_cylc_integration_finished(mocker) -> None:
    workflow_name = "test_finished"
    force_clean(workflow_name)
    mocker.patch(
        "simrun.jobrunner.jobrunner.get_task_cmd",
        return_value={
            "cylc_vip": "true",
            "cylc_vr": "true",
            "cylc_ping": "false",
            "task_pool": "",
            "clean": "true",
        },
    )
    install(workflow_name)
    job_src_dir = get_job_src_dir(workflow_name)
    job_src_dir.mkdir(parents=True, exist_ok=True)
    (job_src_dir / "flow.cylc").write_text("")
    play(workflow_name)
    payload = JobPayload(job_id="job_id", data={"id": 3})
    job_id = await trigger(workflow_name, payload)
    time.sleep(1)
    stop_and_wait(workflow_name)
    try:
        assert job_state(workflow_name, job_id) == JobState.FINISHED
    finally:
        force_clean(workflow_name)


@pytest.mark.asyncio
async def test_cylc_integration_running(mocker) -> None:
    workflow_name = "test_running"
    force_clean(workflow_name)
    mocker.patch(
        "simrun.jobrunner.jobrunner.get_task_cmd",
        return_value={
            "cylc_vip": "true",
            "cylc_vr": "true",
            "cylc_ping": "true",
            "task_pool": "",
            "clean": "true",
        },
    )
    install(workflow_name)
    job_src_dir = get_job_src_dir(workflow_name)
    job_src_dir.mkdir(parents=True, exist_ok=True)
    (job_src_dir / "flow.cylc").write_text("")
    play(workflow_name)
    payload = JobPayload(job_id="job_id", data={"id": 3})
    job_id = await trigger(workflow_name, payload)
    await asyncio.sleep(4)
    try:
        assert job_state(workflow_name, job_id) == JobState.RUNNING
        payload_path = (
            Path.home() / "cylc-run" / workflow_name / "work/1/run/payload.json"
        )
        assert payload_path.exists()
        assert payload_path.read_text() == '{"job_id":"job_id","data":{"id":3}}'
    finally:
        force_clean(workflow_name)


@pytest.mark.asyncio
async def test_cylc_integration_failed(mocker) -> None:
    workflow_name = "test_failed"
    force_clean(workflow_name)
    mocker.patch(
        "simrun.jobrunner.jobrunner.get_task_cmd",
        return_value={
            "cylc_vip": "true",
            "cylc_vr": "true",
            "cylc_ping": "false",
            "task_pool": "lsls",
            "clean": "true",
        },
    )
    install(workflow_name)
    job_src_dir = get_job_src_dir(workflow_name)
    job_src_dir.mkdir(parents=True, exist_ok=True)
    (job_src_dir / "flow.cylc").write_text("")
    play(workflow_name)
    payload = JobPayload(job_id="job_id", data={"id": 3})
    job_id = await trigger(workflow_name, payload)
    time.sleep(10)
    try:
        assert job_state(workflow_name, job_id) == JobState.FAILED
        assert get_job_cylc_job_id(workflow_name, job_id) == f"{workflow_name}_run1"
        payload_path = (
            Path.home() / "cylc-run" / workflow_name / "work/1/run/payload.json"
        )
        assert payload_path.exists()
        assert payload_path.read_text() == '{"job_id":"job_id","data":{"id":3}}'
    finally:
        force_clean(workflow_name)


@pytest.mark.asyncio
async def test_cylc_integration_submitted(mocker) -> None:
    workflow_name = "test_submitted"
    force_clean(workflow_name)
    mocker.patch(
        "simrun.jobrunner.jobrunner.get_task_cmd",
        return_value={
            "cylc_vip": "true",
            "cylc_vr": "true",
            "cylc_ping": "true",
            "task_pool": "lsls",
            "clean": "true",
        },
    )
    install(workflow_name)
    job_src_dir = get_job_src_dir(workflow_name)
    job_src_dir.mkdir(parents=True, exist_ok=True)
    (job_src_dir / "flow.cylc").write_text("")
    play(workflow_name)

    for i in range(7):
        payload = JobPayload(job_id=str(i), data={"id": i})
        job_id = await trigger(workflow_name, payload)
    payload = JobPayload(job_id="test", data={"id": "test"})
    job_id = await trigger(workflow_name, payload)
    time.sleep(10)
    try:
        assert job_state(workflow_name, job_id) == JobState.SUBMITTED
    finally:
        force_clean(workflow_name)


def test_cylc_integration_unknown(mocker) -> None:
    workflow_name = "test_unknown"
    force_clean(workflow_name)
    mocker.patch(
        "simrun.jobrunner.jobrunner.get_task_cmd",
        return_value={
            "cylc_vip": "true",
            "cylc_vr": "true",
            "cylc_ping": "true",
            "task_pool": "lsls",
            "clean": "true",
        },
    )
    install(workflow_name)
    job_src_dir = get_job_src_dir(workflow_name)
    job_src_dir.mkdir(parents=True, exist_ok=True)
    (job_src_dir / "flow.cylc").write_text("")
    play(workflow_name)

    try:
        assert job_state(workflow_name, "some_id") == JobState.UNKNOWN
    finally:
        force_clean(workflow_name)
