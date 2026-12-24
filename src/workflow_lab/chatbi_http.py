"""Fixed loopback destinations only. No proxies, redirects, retries or downstream."""

import json
from http.client import HTTPConnection

from workflow_lab.chatbi_protocol import Data


def post(port: int, path: str, body: Data, headers: dict[str, str]) -> tuple[int, Data]:
    conn = HTTPConnection("127.0.0.1", port, timeout=5 if port == 8002 else 7)
    try:
        conn.request(
            "POST",
            path,
            json.dumps(body).encode(),
            {"Content-Type": "application/json", **headers},
        )
        response = conn.getresponse()
        data = json.loads(response.read())
        if not isinstance(data, dict):
            raise TypeError
        return response.status, data
    finally:
        conn.close()


def analyze(body: Data, token: str) -> tuple[int, Data]:
    return post(8002, "/algorithm/analyze", body, {"Authorization": f"Bearer {token}"})


def process(body: Data) -> tuple[int, Data]:
    return post(8001, "/task/process", body, {"X-ChatBI-Results": "list"})
