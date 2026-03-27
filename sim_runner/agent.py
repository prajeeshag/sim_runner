import asyncio
import shelve

import httpx
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_fixed

from .jobrunner import JobPayload, get_src_dir, job_state, trigger

_retry = retry(stop=stop_after_attempt(3), wait=wait_fixed(1))
_trigger = _retry(trigger)
_job_state = _retry(job_state)


class AgentStore:
    def __init__(self, workflow_name):
        self._path = get_src_dir(workflow_name) / ".agent_store"
        self._default = {"status": "unknown", "reported": "unknown"}

    def mark_submitted(self, job_id) -> None:
        with shelve.open(self._path) as db:
            table = db.get(job_id, self._default)
            if table != self._default:
                raise ValueError(f"Job {job_id} already submitted")
            table["status"] = "submitted"
            db[job_id] = table

    def set_status(self, job_id, status: str) -> None:
        with shelve.open(self._path) as db:
            table = db[job_id]
            table["status"] = status
            db[job_id] = table

    def set_reported(self, job_id, status: str) -> None:
        with shelve.open(self._path) as db:
            if status == "finished":
                del db[job_id]
                return
            table = db[job_id]
            table["reported"] = status
            db[job_id] = table

    def is_submitted(self, job_id) -> bool:
        with shelve.open(self._path) as db:
            return job_id in db

    def status(self, job_id) -> str:
        with shelve.open(self._path) as db:
            table = db.get(job_id, self._default)
            return table["status"]

    def reported(self, job_id) -> str:
        with shelve.open(self._path) as db:
            table = db.get(job_id, self._default)
            return table["reported"]

    def get_all_ids(self) -> list[str]:
        with shelve.open(self._path) as db:
            return list(db.keys())

    def get_to_report(self) -> dict[str, str]:
        with shelve.open(self._path) as db:
            return {
                job_id: table["status"]
                for job_id, table in db.items()
                if table["reported"] != table["status"]
            }


class Agent:
    def __init__(
        self,
        workflow_name: str,
        jobs_url: str,
        status_url: str,
        token: str,
        poll_interval: float = 5.0,
        status_interval: float = 5.0,
        report_interval: float = 1.0,
    ) -> None:
        self.workflow_name = workflow_name
        self.jobs_url = jobs_url.rstrip("/")
        self.status_url = status_url.rstrip("/")
        self.store = AgentStore(workflow_name)
        self.client = httpx.AsyncClient(
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }
        )
        self.poll_interval = poll_interval
        self.status_interval = status_interval
        self.report_interval = report_interval

    async def run(self) -> None:
        await asyncio.gather(
            self._submit_loop(),
            self._update_loop(),
            self._report_loop(),
        )

    async def _submit_loop(self) -> None:
        while True:
            await self._fetch_and_submit()
            await asyncio.sleep(self.poll_interval)

    async def _update_loop(self) -> None:
        while True:
            await self._update_statuses()
            await asyncio.sleep(self.status_interval)

    async def _report_loop(self) -> None:
        while True:
            await self._report_statuses()
            await asyncio.sleep(self.report_interval)

    async def _fetch_and_submit(self) -> None:
        payload = await self._get_job()
        if payload is None:
            return
        job_id = payload.job_id
        if self.store.is_submitted(job_id):
            logger.info("Job {} already submitted", job_id)
            return
        await _trigger(self.workflow_name, payload)
        self.store.mark_submitted(job_id)
        logger.info("Job {} submitted", job_id)
        await self._report_status(job_id, "submitted")

    async def _update_statuses(self) -> None:
        for job_id in self.store.get_all_ids():
            state = await asyncio.to_thread(_job_state, self.workflow_name, job_id)
            self.store.set_status(job_id, str(state))

    async def _report_statuses(self) -> None:
        for job_id, status in self.store.get_to_report().items():
            await self._report_status(job_id, status)

    async def _report_status(self, job_id: str, status: str) -> None:
        try:
            await self.client.post(
                f"{self.status_url}/{job_id}",
                json={"status": status},
                timeout=10,
            )
            self.store.set_reported(job_id, status)
        except Exception as e:
            logger.error("Report failed for {}: {}", job_id, e)

    async def _get_job(self) -> JobPayload | None:
        try:
            r = await self.client.get(self.jobs_url, timeout=10)
            r.raise_for_status()
        except Exception as e:
            logger.error("Get job failed: {}", e)
            return None

        if r.status_code == 204:
            logger.info("No job available")
            return None

        return JobPayload.model_validate(r.json())
