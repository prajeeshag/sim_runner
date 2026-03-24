import asyncio
import threading
import time
from typing import Any

from .jobrunner import trigger
from pydantic import BaseModel
from .types import JSONDict
import httpx


import logging
logger = logging.getLogger(__name__)

class Payload(BaseModel):
    job_id: str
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


async def _submit_job(
    payload: Payload,
    workflow_name: str,
) -> None:
    job_id = payload.job_id
    await asyncio.to_thread(
        trigger,
        workflow_name,
        job_id,
        payload.data,
    )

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
        await _submit_job(payload, workflow_name)
    except Exception as e:
        await client.post(
            f"{status_url}/{payload.job_id}/status",
            json={"status": "submit failed"},
        )
        raise e
    await client.post(
        f"{status_url}/{payload.job_id}/status",
        json={"status": "submitted"},
    )
