"""
Integration test: Agent.run() full job lifecycle.

Runs all three loops concurrently against mocked HTTP endpoints and a mocked
Cylc backend, then asserts the status progression end-to-end.
"""
import asyncio
import json

import pytest
import respx
from httpx import Response

from sim_runner.agent import Agent
from sim_runner.jobrunner import JobPayload, JobState, get_src_dir

WORKFLOW = "wf1"
JOBS_URL = "http://server/jobs"
STATUS_URL = "http://server/status"
TOKEN = "tok"


@pytest.fixture
def agent():
    get_src_dir(WORKFLOW).mkdir(parents=True)
    return Agent(
        WORKFLOW,
        JOBS_URL,
        STATUS_URL,
        TOKEN,
        poll_interval=0.01,
        status_interval=0.01,
        report_interval=0.01,
    )


@pytest.mark.asyncio
@respx.mock
async def test_run_full_lifecycle(agent, mocker):
    """
    Sequence exercised:
      1. GET /jobs  → job j1 returned once, then 204 forever
      2. _trigger   → job submitted to Cylc
      3. POST /status/j1 "submitted"
      4. _job_state → running
      5. POST /status/j1 "running"
      6. _job_state → finished
      7. POST /status/j1 "finished"  ← sets done event
      8. job removed from store
    """
    done = asyncio.Event()
    reported: list[str] = []

    # --- job server ---
    job_call_count = 0

    def jobs_handler(request):
        nonlocal job_call_count
        job_call_count += 1
        if job_call_count == 1:
            return Response(200, json={"job_id": "j1", "data": {"x": 1}})
        return Response(204)

    respx.get(JOBS_URL).mock(side_effect=jobs_handler)

    # --- status server ---
    def status_handler(request):
        status = json.loads(request.content)["status"]
        reported.append(status)
        if status == "finished":
            done.set()
        return Response(200)

    respx.post(f"{STATUS_URL}/j1").mock(side_effect=status_handler)

    # --- Cylc backend ---
    mocker.patch("sim_runner.agent._trigger", return_value="j1")

    states = iter([JobState.RUNNING, JobState.FINISHED])
    mocker.patch("sim_runner.agent._job_state", side_effect=lambda *_: next(states))

    # --- run until "finished" is reported ---
    task = asyncio.create_task(agent.run())
    try:
        await asyncio.wait_for(done.wait(), timeout=5.0)
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    assert set(reported) == {"submitted", "running", "finished"}
    assert not agent.store.is_submitted("j1")
