"""Drive the V3 synthetic fixtures through both Flask layers (contract §4.0)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from workflow_lab.chatbi_algorithm import algorithm
from workflow_lab.chatbi_orchestrator import orchestrator
from workflow_lab.chatbi_protocol import Binding, Data
from workflow_lab.chatbi_v3 import V3Engine, parse_v3_directives

SENTINEL = "FAKE_SECRET /synthetic/private/file"
HEADERS = {"X-ChatBI-Results": "list"}
INTERNAL = "/algorithm/analyze"
PATH = "/task/process"


def _contract_blocks() -> list[Data]:
    """Discover the active or archived V3 contract without a hardcoded path."""
    matches = sorted(Path("specs").glob("*/v3-attr-auth/04-contract.md"))
    assert matches, "v3-attr-auth 04-contract.md not found"
    text = matches[-1].read_text(encoding="utf-8")
    return [
        json.loads(block)
        for block in re.findall(r"```json\n(.*?)\n```", text, re.DOTALL)
    ]


BLOCKS = _contract_blocks()
BINDING: dict[str, str] = next(
    item for item in BLOCKS if isinstance(item.get("statusCode"), str)
)
CASES = [item for item in BLOCKS if "case_id" in item]
CASE_IDS = [case["case_id"] for case in CASES]


def resolve(node: Any, parts: list[str]) -> Any:
    if not parts:
        return node
    part, rest = parts[0], parts[1:]
    if part == "$":
        return resolve(node, rest)
    if part == "*":
        return [resolve(item, rest) for item in node]
    return resolve(node[part], rest)


def project(reply: Data, paths: dict[str, str]) -> Data:
    return {
        name: resolve(reply, path.replace("[*]", ".*").split("."))
        for name, path in paths.items()
    }


def build_layers(
    case_input: Data, *, sentinel: str | None = None
) -> tuple[Any, V3Engine, Data]:
    payload, directives = parse_v3_directives(case_input)
    binding = Binding("tester", directives.binding_endpoints, "synthetic")
    engine = V3Engine(directives, sentinel=sentinel)

    def send(body: Data, token: str) -> tuple[int, Data]:
        engine.forward_calls += 1
        reply = algo.post(
            INTERNAL, json=body, headers={"Authorization": f"Bearer {token}"}
        )
        return reply.status_code, reply.get_json()

    algo = algorithm(binding, [binding], [engine.model], v3=engine).test_client()
    api = orchestrator(binding, send, v3=engine).test_client()
    return (algo, api), engine, payload


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_frozen_fixture_two_layers(
    case: Data,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    caplog.set_level("INFO")
    (algo, api), engine, payload = build_layers(case["input"], sentinel=SENTINEL)

    b = api.post(PATH, json=payload, headers=HEADERS)
    assert b.status_code == 200
    reply_b = b.get_json()
    rid = reply_b["requestId"]
    assert rid
    calls, forward_calls = engine.calls, engine.forward_calls
    engine.calls = engine.forward_calls = 0

    a = algo.post(
        INTERNAL,
        json={**payload, "requestId": rid},
        headers={"Authorization": "Bearer synthetic"},
    )
    assert a.status_code == 200
    reply_a = a.get_json()
    assert reply_a["requestId"] == rid

    for reply in (reply_a, reply_b):
        assert project(reply, BINDING) == case["expected"], case["case_id"]
        assert reply["submitCalls"] == 0
        assert SENTINEL not in json.dumps(reply, ensure_ascii=False)

    out, err = capsys.readouterr()
    assert SENTINEL not in caplog.text + out + err

    expected = case["expected"]
    if expected["statusCode"] == 403:
        assert calls == 0
        assert forward_calls == (0 if expected["viewSwapCount"] == 0 else 1)
    else:
        assert calls == 1
        assert forward_calls == 1


def test_neg_auth_01_single_endpoint_not_approved_two_layers() -> None:
    case_input = {
        "sessionId": "s-neg-auth-01",
        "statusCode": 100,
        "userInput": "前天甲地到乙地的流出流量",
        "auth": {"province": "ALL", "city": "ALL"},
        "binding_endpoints": ["乙地"],
    }
    (algo, api), engine, payload = build_layers(case_input)
    reply_b = api.post(PATH, json=payload, headers=HEADERS).get_json()
    assert engine.forward_calls == 0
    assert engine.calls == 0
    reply_a = algo.post(
        INTERNAL,
        json={**payload, "requestId": reply_b["requestId"]},
        headers={"Authorization": "Bearer synthetic"},
    ).get_json()
    for reply in (reply_a, reply_b):
        assert reply["statusCode"] == 403
        assert reply["viewSwapCount"] == 0
        assert reply["timeRange"] is None
        assert reply["time_source"] is None
        assert reply["endpoints"] is None
        assert reply["intermediateResult"]["attributes"] == {}
        assert reply["results"] == []
        assert reply["error"] == {"code": "FORBIDDEN", "message": "权限不足"}


def test_multi_result_missing_header_returns_400() -> None:
    case = next(c for c in CASES if c["case_id"] == "V3-03")
    (_, api), _engine, payload = build_layers(case["input"])
    reply = api.post(PATH, json=payload).get_json()
    assert reply["statusCode"] == 400
    assert reply["error"]["code"] == "MULTI_RESULT_UNSUPPORTED"
    assert reply["timeRange"] is None
    assert reply["time_source"] is None
    assert reply["endpoints"] is None
    assert reply["results"] == []


def test_session_isolation_across_requests() -> None:
    case = next(c for c in CASES if c["case_id"] == "V3-01")
    (_, api), _engine, payload = build_layers(case["input"])
    first = api.post(PATH, json=payload, headers=HEADERS).get_json()
    second_payload = {**payload, "sessionId": "s-isolated-other"}
    second = api.post(PATH, json=second_payload, headers=HEADERS).get_json()
    assert first["sessionId"] == payload["sessionId"]
    assert second["sessionId"] == "s-isolated-other"
    assert first["requestId"] != second["requestId"]
