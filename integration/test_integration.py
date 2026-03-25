import asyncio
import subprocess
import time
from pathlib import Path
from typing import TypedDict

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


class CommandResult(TypedDict):
    stdout: str
    stderr: str
    return_code: int


@pytest.fixture
def mock_bin(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    return bin_dir  # test runs here


class MockBashCommand:
    def __init__(
        self,
        bin_dir: str,
        name: str,
        return_code: int = 0,
        stdout: str | None = None,
        stderr: str | None = None,
        side_effect: dict[str, CommandResult] | None = None,
    ):
        self.name = name
        self.return_code = return_code
        self.stdout = stdout
        self.stderr = stderr
        self.side_effect = side_effect
        self.args_file = str(Path(bin_dir) / f"__args_{name}")
        self.bin_dir = bin_dir
        self.path = self._activate()

    def call_count(self) -> int:
        text = Path(self.args_file).read_text()
        return len(text.splitlines())

    def args(self) -> list[str]:
        text = Path(self.args_file).read_text()
        return text.splitlines()

    def _activate(self) -> str:
        lines = ["#!/bin/bash"]
        lines.append(f'echo "$@" >> {self.args_file}')
        if self.side_effect is not None:
            for arg, result in self.side_effect.items():
                lines.append(f'if [[ "$@" == *"{arg}"* ]]; then')
                lines.extend(self._block_content(**result))
                lines.append("fi")
        lines.extend(self._block_content(self.return_code, self.stdout, self.stderr))
        (Path(self.bin_dir) / self.name).write_text("\n".join(lines))
        (Path(self.bin_dir) / self.name).chmod(0o755)
        return str(Path(self.bin_dir) / self.name)

    def _block_content(
        self,
        return_code: int = 0,
        stdout: str | None = None,
        stderr: str | None = None,
    ):
        lines = []
        if stdout is not None:
            lines.append(f"echo {stdout}")
        if stderr is not None:
            lines.append(f"echo {stderr} >&2")
        lines.append(f"exit {return_code}")
        return lines


@pytest.mark.asyncio
async def test_cylc_integration_finished(mocker, mock_bin) -> None:
    workflow_name = "test_finished"
    force_clean(workflow_name)

    mock_cylc_cmd = MockBashCommand(
        bin_dir=mock_bin,
        name="cylc",
        side_effect={
            "ping test_finished": {
                "return_code": 1,
                "stderr": "",
                "stdout": "",
            },
        },
    )
    mock_sqlite3_cmd = MockBashCommand(bin_dir=mock_bin, name="sqlite3")
    mocker.patch(
        "simrun.jobrunner.jobrunner.get_cylc_executable",
        return_value=mock_cylc_cmd.path,
    )
    mocker.patch(
        "simrun.jobrunner.jobrunner.get_sqlite3_executable",
        return_value=mock_sqlite3_cmd.path,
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
        assert mock_cylc_cmd.call_count() == 3
        assert mock_cylc_cmd.args() == [
            f"vip -n {workflow_name}_run1 --no-run-name .",
            f"ping {workflow_name}_run1",
            f"clean --yes {workflow_name}_run1",
        ]
        assert mock_sqlite3_cmd.call_count() == 1
        assert f"cylc-run/{workflow_name}_run1/log" in mock_sqlite3_cmd.args()[0]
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
