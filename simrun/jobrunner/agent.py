
from .jobrunner import trigger
from pydantic import BaseModel
from .types import JSONDict
import httpx

import logging

logger = logging.getLogger(__name__)

class Payload(BaseModel):
    id: str
    data: JSONDict

async def get_job(
    client: httpx.AsyncClient,
    jobs_url: str,
) -> Payload | None:
    r = await client.get(jobs_url, timeout=10)
    if r.status_code == 204:
        return None
    r.raise_for_status()
    return Payload.model_validate(r.json())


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
        job_id = await trigger(workflow_name, payload.data)
    except Exception as e:
        await client.post(
            f"{status_url}/{payload.id}",
            json={"status": "submit failed"},
        )
        raise e

    await client.post(
        f"{status_url}/{payload.id}",
        json={"status": "submitted", "job_id": job_id},
    )
