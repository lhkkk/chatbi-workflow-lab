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
from workflow_lab.chatbi_v3 import V3Directives, V3Engine, parse_v3_directives

SENTINEL = "FAKE_SECRET /synthetic/private/file"
HEADERS = {"X-ChatBI-Results": "list"}
INTERNAL = "/algorithm/analyze"
PATH = "/task/process"
AUDIT_KEYS = frozenset(
    {
        "requestId",
        "statusCode",
        "resultType",
        "modelStatus",
        "modelError",
        "elapsedMs",
        "errorCode",
    }
)
V3_KEYS = frozenset(
    {"timeRange", "time_source", "endpoints", "viewSwapCount", "submitCalls"}
)


def assert_v3_blank_fields(reply: Data) -> None:
    assert reply["timeRange"] is None
    assert reply["time_source"] is None
    assert reply["endpoints"] is None
    assert reply["viewSwapCount"] == 0
    assert reply["submitCalls"] == 0
    assert reply["results"] == []
    assert reply["intermediateResult"]["attributes"] == {}


def assert_audit_whitelist(caplog: pytest.LogCaptureFixture) -> None:
    audit = [r for r in caplog.records if r.name == "chatbi"]
    assert audit
    for record in audit:
        assert isinstance(record.msg, dict)
        assert set(record.msg) == AUDIT_KEYS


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
    calls, rule_calls, forward_calls = (
        engine.calls,
        engine.rule_calls,
        engine.forward_calls,
    )
    engine.calls = engine.rule_calls = engine.forward_calls = 0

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
        assert V3_KEYS <= set(reply)
        assert SENTINEL not in json.dumps(reply, ensure_ascii=False)

    out, err = capsys.readouterr()
    assert SENTINEL not in caplog.text + out + err
    assert_audit_whitelist(caplog)

    expected = case["expected"]
    if expected["statusCode"] == 403:
        assert calls == 0
        assert forward_calls == (0 if expected["viewSwapCount"] == 0 else 1)
        if expected["viewSwapCount"] == 0:
            assert rule_calls == 0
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
    assert engine.rule_calls == 0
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


@pytest.mark.parametrize(
    ("allowed", "direction", "swap_count"),
    [
        (["甲地", "乙地"], "inflow", 0),
        (["甲地"], "inflow", 0),
        (["乙地"], "outflow", 1),
    ],
)
def test_inbound_two_layers_never_reverses_physical_flow(
    allowed: list[str], direction: str, swap_count: int
) -> None:
    case_input = {
        "sessionId": "s-inbound",
        "statusCode": 100,
        "userInput": "前天甲地从乙地流入的流量",
        "auth": {"province": "ALL", "city": "ALL"},
        "binding_endpoints": allowed,
        "query_approved": len(allowed) == 1,
        "endpoint_types": {"甲地": "城域网", "乙地": "IDC"},
    }
    (algo, api), _engine, payload = build_layers(case_input)
    reply_b = api.post(PATH, json=payload, headers=HEADERS).get_json()
    reply_a = algo.post(
        INTERNAL,
        json={**payload, "requestId": reply_b["requestId"]},
        headers={"Authorization": "Bearer synthetic"},
    ).get_json()
    for reply in (reply_a, reply_b):
        assert reply["statusCode"] == 203
        assert reply["viewSwapCount"] == swap_count
        assert reply["results"][0]["physicalFlow"] == {"from": "乙地", "to": "甲地"}
        assert reply["results"][0]["view"]["direction"] == direction
        assert reply["results"][0]["view"]["local"] in allowed


def test_outbound_single_endpoint_local_src_two_layers_zero_swaps() -> None:
    case_input = {
        "sessionId": "s-outbound-local",
        "statusCode": 100,
        "userInput": "前天甲地到乙地的流出流量",
        "auth": {"province": "ALL", "city": "ALL"},
        "binding_endpoints": ["甲地"],
        "query_approved": True,
        "endpoint_types": {"甲地": "城域网", "乙地": "IDC"},
    }
    (algo, api), _engine, payload = build_layers(case_input)
    reply_b = api.post(PATH, json=payload, headers=HEADERS).get_json()
    reply_a = algo.post(
        INTERNAL,
        json={**payload, "requestId": reply_b["requestId"]},
        headers={"Authorization": "Bearer synthetic"},
    ).get_json()
    for reply in (reply_a, reply_b):
        assert reply["viewSwapCount"] == 0
        assert reply["results"][0]["physicalFlow"] == {"from": "甲地", "to": "乙地"}
        assert reply["results"][0]["view"]["direction"] == "outflow"


def test_bidirectional_single_endpoint_p4_two_layers() -> None:
    case_input = {
        "sessionId": "s-p4",
        "statusCode": 100,
        "userInput": "前天甲地和乙地之间的流量",
        "auth": {"province": "ALL", "city": "ALL"},
        "binding_endpoints": ["乙地"],
        "query_approved": True,
        "endpoint_types": {"甲地": "城域网", "乙地": "IDC"},
    }
    (algo, api), _engine, payload = build_layers(case_input)
    reply_b = api.post(PATH, json=payload, headers=HEADERS).get_json()
    reply_a = algo.post(
        INTERNAL,
        json={**payload, "requestId": reply_b["requestId"]},
        headers={"Authorization": "Bearer synthetic"},
    ).get_json()
    for reply in (reply_a, reply_b):
        assert reply["statusCode"] == 203
        assert reply["viewSwapCount"] == 1
        assert len(reply["results"]) == 1
        assert reply["results"][0]["physicalFlow"] == {"from": "甲地", "to": "乙地"}
        assert reply["results"][0]["view"]["direction"] == "inflow"


@pytest.mark.parametrize(
    ("model_event", "model_error"),
    [(401, "auth_failed"), ("TimeoutError", "timeout"), (503, "upstream_5xx")],
)
def test_real_model_failure_drives_degraded(
    model_event: int | str, model_error: str
) -> None:
    case = next(c for c in CASES if c["case_id"] == "V3-01")
    payload, directives = parse_v3_directives(case["input"])
    binding = Binding("tester", directives.binding_endpoints, "synthetic")
    engine = V3Engine(
        V3Directives(
            binding_endpoints=directives.binding_endpoints,
            injected_model_event=model_event,
        ),
        sentinel=SENTINEL,
    )
    algo = algorithm(binding, [binding], [engine.model], v3=engine).test_client()
    reply = algo.post(
        INTERNAL,
        json=payload,
        headers={"Authorization": "Bearer synthetic"},
    ).get_json()
    assert engine.calls == 1
    assert reply["statusCode"] == 203
    assert reply["resultType"] == "degraded_candidate"
    assert reply["modelStatus"] == "failed"
    assert reply["modelError"] == model_error
    assert reply["degraded"] is True
    assert reply["candidateOnly"] is True
    assert reply["submitCalls"] == 0
    assert SENTINEL not in json.dumps(reply, ensure_ascii=False)


def test_custom_401_model_stub_without_directive_is_not_swallowed() -> None:
    case = next(c for c in CASES if c["case_id"] == "V3-01")
    payload, directives = parse_v3_directives(case["input"])
    binding = Binding("tester", directives.binding_endpoints, "synthetic")
    engine = V3Engine()
    calls: list[str] = []

    def stub(text: str) -> tuple[int, Data]:
        calls.append(text)
        return 401, {"sentinel": SENTINEL}

    algo = algorithm(binding, [binding], [stub], v3=engine).test_client()
    reply = algo.post(
        INTERNAL,
        json=payload,
        headers={"Authorization": "Bearer synthetic"},
    ).get_json()
    assert calls == [payload["userInput"]]
    assert reply["statusCode"] == 203
    assert reply["resultType"] == "degraded_candidate"
    assert reply["modelStatus"] == "failed"
    assert reply["modelError"] == "auth_failed"
    assert reply["degraded"] is True
    assert SENTINEL not in json.dumps(reply, ensure_ascii=False)


def test_empty_models_returns_500_not_called_v3_blank() -> None:
    case = next(c for c in CASES if c["case_id"] == "V3-01")
    payload, directives = parse_v3_directives(case["input"])
    binding = Binding("tester", directives.binding_endpoints, "synthetic")
    engine = V3Engine()
    algo = algorithm(binding, [binding], [], v3=engine).test_client()
    reply = algo.post(
        INTERNAL,
        json=payload,
        headers={"Authorization": "Bearer synthetic"},
    ).get_json()
    assert engine.calls == 0
    assert engine.rule_calls == 0
    assert reply["statusCode"] == 500
    assert reply["modelStatus"] == "not_called"
    assert reply["error"]["code"] == "INTERNAL"
    assert_v3_blank_fields(reply)


@pytest.mark.parametrize(
    ("send_result", "expected_http"),
    [
        ((502, {"corrupt": True}), 502),
        (TimeoutError(), 504),
    ],
)
def test_gateway_failure_http_status_and_v3_blank(
    send_result: Any, expected_http: int
) -> None:
    case = next(c for c in CASES if c["case_id"] == "V3-01")
    payload, directives = parse_v3_directives(case["input"])
    binding = Binding("tester", directives.binding_endpoints, "synthetic")
    engine = V3Engine()

    def send(body: Data, token: str) -> tuple[int, Data]:
        if isinstance(send_result, Exception):
            raise send_result
        return (int(send_result[0]), dict(send_result[1]))

    api = orchestrator(binding, send, v3=engine).test_client()
    resp = api.post(PATH, json=payload, headers=HEADERS)
    assert resp.status_code == expected_http
    reply = resp.get_json()
    assert reply["statusCode"] == 500
    assert reply["modelStatus"] is None
    assert reply["error"]["code"] == "INTERNAL"
    assert_v3_blank_fields(reply)


def test_invalid_input_and_bearer_return_v3_blank_fields(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("INFO")
    case = next(c for c in CASES if c["case_id"] == "V3-01")
    payload, directives = parse_v3_directives(case["input"])
    binding = Binding("tester", directives.binding_endpoints, "synthetic")
    engine = V3Engine(parse_v3_directives(case["input"])[1])
    algo = algorithm(binding, [binding], [engine.model], v3=engine).test_client()
    api = orchestrator(binding, lambda _b, _t: (200, {}), v3=engine).test_client()

    bad_input = {**payload, "statusCode": 999}
    for resp in (
        api.post(PATH, json=bad_input, headers=HEADERS),
        algo.post(
            INTERNAL,
            json=bad_input,
            headers={"Authorization": "Bearer synthetic"},
        ),
    ):
        assert resp.status_code == 200
        reply = resp.get_json()
        assert reply["statusCode"] == 400
        assert V3_KEYS <= set(reply)
        assert_v3_blank_fields(reply)

    auth_resp = algo.post(
        INTERNAL,
        json=payload,
        headers={"Authorization": "Bearer wrong"},
    )
    assert auth_resp.status_code == 401
    reply = auth_resp.get_json()
    assert reply["statusCode"] == 403
    assert reply["error"]["code"] == "FORBIDDEN"
    assert V3_KEYS <= set(reply)
    assert_v3_blank_fields(reply)
    assert_audit_whitelist(caplog)
