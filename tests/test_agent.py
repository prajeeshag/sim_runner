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
    return Agent(WORKFLOW, JOBS_URL, STATUS_URL, TOKEN)


# ---------------------------------------------------------------------------
# _get_job
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@respx.mock
async def test_get_job_returns_payload(agent):
    respx.get(JOBS_URL).mock(return_value=Response(200, json={"job_id": "j1", "data": {"x": 1}}))
    payload = await agent._get_job()
    assert payload == JobPayload(job_id="j1", data={"x": 1})


@pytest.mark.asyncio
@respx.mock
async def test_get_job_returns_none_on_204(agent):
    respx.get(JOBS_URL).mock(return_value=Response(204))
    assert await agent._get_job() is None


@pytest.mark.asyncio
@respx.mock
async def test_get_job_returns_none_on_error(agent):
    respx.get(JOBS_URL).mock(return_value=Response(500))
    assert await agent._get_job() is None


# ---------------------------------------------------------------------------
# _fetch_and_submit
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@respx.mock
async def test_fetch_and_submit_no_job(agent, mocker):
    respx.get(JOBS_URL).mock(return_value=Response(204))
    trigger = mocker.patch("sim_runner.agent._trigger")
    await agent._fetch_and_submit()
    trigger.assert_not_called()


@pytest.mark.asyncio
@respx.mock
async def test_fetch_and_submit_new_job(agent, mocker):
    respx.get(JOBS_URL).mock(return_value=Response(200, json={"job_id": "j1", "data": {}}))
    respx.post(f"{STATUS_URL}/j1").mock(return_value=Response(200))
    trigger = mocker.patch("sim_runner.agent._trigger", return_value="j1")

    await agent._fetch_and_submit()

    trigger.assert_awaited_once()
    assert agent.store.is_submitted("j1")


@pytest.mark.asyncio
@respx.mock
async def test_fetch_and_submit_skips_already_submitted(agent, mocker):
    respx.get(JOBS_URL).mock(return_value=Response(200, json={"job_id": "j1", "data": {}}))
    agent.store.mark_submitted("j1")
    trigger = mocker.patch("sim_runner.agent._trigger")

    await agent._fetch_and_submit()

    trigger.assert_not_called()


# ---------------------------------------------------------------------------
# _update_statuses
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_update_statuses(agent, mocker):
    agent.store.mark_submitted("j1")
    mocker.patch("sim_runner.agent._job_state", return_value=JobState.RUNNING)

    await agent._update_statuses()

    assert agent.store.get_to_report() == {"j1": "running"}


@pytest.mark.asyncio
async def test_update_statuses_no_jobs(agent, mocker):
    job_state = mocker.patch("sim_runner.agent._job_state")
    await agent._update_statuses()
    job_state.assert_not_called()


# ---------------------------------------------------------------------------
# _report_status
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@respx.mock
async def test_report_status_marks_reported(agent):
    agent.store.mark_submitted("j1")
    respx.post(f"{STATUS_URL}/j1").mock(return_value=Response(200))

    await agent._report_status("j1", "submitted")

    assert agent.store.get_to_report() == {}


@pytest.mark.asyncio
@respx.mock
async def test_report_status_error_does_not_raise(agent):
    agent.store.mark_submitted("j1")
    respx.post(f"{STATUS_URL}/j1").mock(side_effect=Exception("network error"))

    await agent._report_status("j1", "submitted")  # must not raise
    assert agent.store.get_to_report() == {"j1": "submitted"}


# ---------------------------------------------------------------------------
# _report_statuses
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@respx.mock
async def test_report_statuses_posts_pending(agent):
    agent.store.mark_submitted("j1")
    agent.store.set_status("j1", "running")
    post = respx.post(f"{STATUS_URL}/j1").mock(return_value=Response(200))

    await agent._report_statuses()

    assert post.called
    assert agent.store.get_to_report() == {}


@pytest.mark.asyncio
@respx.mock
async def test_report_statuses_skips_in_sync(agent, mocker):
    agent.store.mark_submitted("j1")
    agent.store.set_reported("j1", "submitted")
    post = respx.post(f"{STATUS_URL}/j1").mock(return_value=Response(200))

    await agent._report_statuses()

    assert not post.called


# ---------------------------------------------------------------------------
# Auth header
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@respx.mock
async def test_auth_header_sent(agent):
    route = respx.get(JOBS_URL).mock(return_value=Response(204))
    await agent._get_job()
    assert route.calls[0].request.headers["Authorization"] == f"Bearer {TOKEN}"
