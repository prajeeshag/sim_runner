import asyncio
import subprocess
import time
from dataclasses import dataclass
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


@dataclass
class CommandResult:
    return_code: int = 0
    stdout: str = ""
    stderr: str = ""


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
        default: CommandResult = CommandResult(),
        when: dict[str, CommandResult] | None = None,
    ):
        self.name = name
        self._args_file = Path(bin_dir) / f"__args_{name}"
        self._args_file.touch()
        lines = ["#!/bin/bash"]
        lines.append(f'echo "$@" >> {str(self._args_file)}')
        if when is not None:
            for arg, result in when.items():
                lines.append(f'if [[ "$@" == *"{arg}"* ]]; then')
                lines.extend(self._block_content(result))
                lines.append("fi")
        lines.extend(self._block_content(default))
        (Path(bin_dir) / self.name).write_text("\n".join(lines))
        (Path(bin_dir) / self.name).chmod(0o755)
        self.path = str(Path(bin_dir) / self.name)

    def _block_content(self, v: CommandResult):
        lines = []
        if v.stdout is not None:
            lines.append(f"echo {v.stdout}")
        if v.stderr is not None:
            lines.append(f"echo {v.stderr} >&2")
        lines.append(f"exit {v.return_code}")
        return lines

    @property
    def call_count(self) -> int:
        return len(self.all_calls)

    @property
    def all_calls(self) -> list[str]:
        return self._args_file.read_text().splitlines()

    @property
    def last_call(self) -> str | None:
        return self.all_calls[-1] if self.all_calls else None


@pytest.fixture
def bash_command(mock_bin):
    def _make(name, default=CommandResult(), when=None):
        return MockBashCommand(mock_bin, name, default, when)

    return _make


@pytest.mark.asyncio
async def test_cylc_integration_finished(mocker, bash_command) -> None:
    workflow_name = "test_finished"
    force_clean(workflow_name)

    mock_cylc_cmd = bash_command(
        name="cylc",
        when={
            "ping test_finished_run1": CommandResult(
                return_code=1,
            )
        },
    )
    mock_sqlite3_cmd = bash_command(name="sqlite3")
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
        assert mock_cylc_cmd.call_count == 3
        assert mock_cylc_cmd.all_calls == [
            f"vip -n {workflow_name}_run1 --no-run-name .",
            f"ping {workflow_name}_run1",
            f"clean --yes {workflow_name}_run1",
        ]
        assert mock_sqlite3_cmd.call_count == 1
        assert f"cylc-run/{workflow_name}_run1/log" in mock_sqlite3_cmd.last_call
    finally:
        force_clean(workflow_name)


@pytest.mark.asyncio
async def test_cylc_integration_running(mocker, bash_command) -> None:
    workflow_name = "test_running"
    force_clean(workflow_name)
    mock_cylc_cmd = bash_command(
        name="cylc",
        when={
            f"ping {workflow_name}_run1": CommandResult(
                return_code=0,
            )
        },
    )
    mock_sqlite3_cmd = bash_command(name="sqlite3")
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
    await asyncio.sleep(4)
    try:
        assert job_state(workflow_name, job_id) == JobState.RUNNING
        payload_path = (
            Path.home() / "cylc-run" / workflow_name / "work/1/run/payload.json"
        )
        assert payload_path.exists()
        assert payload_path.read_text() == '{"job_id":"job_id","data":{"id":3}}'
        assert mock_cylc_cmd.call_count >= 2
        assert mock_cylc_cmd.all_calls[0:2] == [
            f"vip -n {workflow_name}_run1 --no-run-name .",
            f"ping {workflow_name}_run1",
        ]
        assert mock_sqlite3_cmd.call_count == 0
    finally:
        force_clean(workflow_name)


@pytest.mark.asyncio
async def test_cylc_integration_failed(mocker, bash_command) -> None:
    workflow_name = "test_failed"
    force_clean(workflow_name)
    mock_cylc_cmd = bash_command(
        name="cylc",
        when={
            f"ping {workflow_name}_run1": CommandResult(
                return_code=1,
            )
        },
    )
    mock_sqlite3_cmd = bash_command(name="sqlite3", default=CommandResult(stdout="lsl"))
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
    time.sleep(10)
    try:
        assert job_state(workflow_name, job_id) == JobState.FAILED
        assert get_job_cylc_job_id(workflow_name, job_id) == f"{workflow_name}_run1"
        payload_path = (
            Path.home() / "cylc-run" / workflow_name / "work/1/run/payload.json"
        )
        assert payload_path.exists()
        assert payload_path.read_text() == '{"job_id":"job_id","data":{"id":3}}'
        assert mock_cylc_cmd.call_count == 2
        assert mock_cylc_cmd.all_calls[0:2] == [
            f"vip -n {workflow_name}_run1 --no-run-name .",
            f"ping {workflow_name}_run1",
        ]
        assert mock_sqlite3_cmd.call_count == 1
        assert f"cylc-run/{workflow_name}_run1/log" in mock_sqlite3_cmd.last_call
    finally:
        force_clean(workflow_name)
        pass


@pytest.mark.asyncio
async def test_cylc_integration_submitted(mocker) -> None:
    workflow_name = "test_submitted"
    force_clean(workflow_name)
    mock_cylc_cmd = bash_command(
        name="cylc",
        when={
            f"ping {workflow_name}_run1": CommandResult(
                return_code=0,
            )
        },
    )
    mock_sqlite3_cmd = bash_command(name="sqlite3")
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
    install(workflow_name)
    job_src_dir = get_job_src_dir(workflow_name)
    job_src_dir.mkdir(parents=True, exist_ok=True)
    (job_src_dir / "flow.cylc").write_text("")
    play(workflow_name)
    try:
        assert job_state(workflow_name, "some_id") == JobState.UNKNOWN
    finally:
        force_clean(workflow_name)
