import subprocess
from http.server import BaseHTTPRequestHandler, HTTPServer
import threading
import json


class Handler(BaseHTTPRequestHandler):
    received: list[dict] = []
    headers_received: list[dict] = []

    def do_POST(self) -> None:
        length = int(self.headers["Content-Length"])
        body = self.rfile.read(length)
        Handler.received.append(json.loads(body))
        Handler.headers_received.append(dict(self.headers))
        self.send_response(200)
        self.end_headers()


def start_server(port: int) -> HTTPServer:
    server = HTTPServer(("localhost", port), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


if __name__ == "__main__":
    server = start_server(8000)
    subprocess.run(
        [
            "curl",
            "http://localhost:8000",
            "-H",
            "Content-Type: application/json",
            "-H",
            "Authorization: Bearer token",
            "-d",
            "@/Users/prajeesh/cylc-run/test_simrun_integration/run1/share/1/start/submitted",
        ],
        check=True,
    )
    server.shutdown()
    print(Handler.received)
    assert Handler.received == [{"test": 1}]
