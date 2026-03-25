import shelve

import httpx

from .jobrunner import JobPayload, get_src_dir, trigger


class JobAgentStore:
    def __init__(self, workflow_name):
        self.path = get_src_dir(workflow_name) / ".agent_store"

    def mark_submitted(self, job_id):
        with shelve.open(self.path) as db:
            db[job_id] = {"status": "submitted", "reported": False}

    def mark_reported(self, job_id):
        with shelve.open(self.path) as db:
            if job_id in db:
                entry = db[job_id]
                entry["reported"] = True
                db[job_id] = entry

    def is_submitted(self, job_id):
        with shelve.open(self.path) as db:
            return job_id in db

    def get_unreported(self):
        with shelve.open(self.path) as db:
            return [k for k, v in db.items() if not v["reported"]]


async def get_job(
    client: httpx.AsyncClient,
    jobs_url: str,
) -> JobPayload | None:
    r = await client.get(jobs_url, timeout=10)
    if r.status_code == 204:
        return None
    r.raise_for_status()
    return JobPayload.model_validate(r.json())


async def submit_job(
    client: httpx.AsyncClient,
    jobs_url: str,
    workflow_name: str,
    status_url: str,
) -> None:
    payload = await get_job(client, jobs_url)

    if payload is None:
        return
    try:
        await trigger(workflow_name, payload)

    except Exception as e:
        await client.post(
            f"{status_url}/{payload.job_id}",
            json={"status": "submit failed"},
        )
        raise e

    await client.post(
        f"{status_url}/{payload.job_id}",
        json={"status": "submitted"},
    )
