import subprocess
import time
from pathlib import Path

from test_server import start_server, Handler

from simrun.jobrunner.jobrunner import (
    install,
    uninstall,
    trigger,
    stop,
    play,
    get_messenger_workflow_name,
)


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def test_cylc_integration(tmp_path: Path) -> None:
    workflow_name = "test_simrun_integration"
    input_dir = tmp_path
    flow_file = input_dir / "workflow.cylc"
    flow_file.write_text("""
    [scheduling]
        [[graph]]
            P1 = start => end
    """)

    port: int = 8000
    status_url = f"http://localhost:{port}"
    token = "token0000"

    uninstall(workflow_name)
    server = start_server(port)
    install(workflow_name, input_dir, status_url, token)
    play(workflow_name)

    job_id = "test123"
    payload = {"job_id": job_id}
    trigger(workflow_name, job_id, payload)  # type: ignore

    # Wait for propagation
    time.sleep(5)

    stop(workflow_name)
    while True:
        result = subprocess.run(
            ["cylc", "scan", "--state", "stopped"], capture_output=True, text=True
        )
        if (
            workflow_name in result.stdout
            and get_messenger_workflow_name(workflow_name) in result.stdout
        ):
            time.sleep(1)
            break
        time.sleep(0.5)
    server.shutdown()
    uninstall(workflow_name)

    # Assertions
    assert len(Handler.received) > 0
    payload = Handler.received[0]

    headers = Handler.headers_received[0]

    assert "event" in payload
    assert "job_id" in payload
    assert "task" in payload
    assert "submit_time" in payload
    assert "start_time" in payload
    assert "finish_time" in payload

    assert payload["job_id"] == "test123"
    assert payload["event"] in {"started", "succeeded", "submitted"}

    assert headers["Content-Type"] == "application/json"
    assert headers["Authorization"] == f"Bearer {token}"
