"""Drive the frozen V2 synthetic fixtures through both service layers."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from workflow_lab.chatbi_algorithm import algorithm
from workflow_lab.chatbi_orchestrator import orchestrator
from workflow_lab.chatbi_protocol import Binding, Data, normalize
from workflow_lab.chatbi_scenario import (
    V2_ENDPOINTS,
    ScenarioEngine,
    parse_directives,
)

CONTRACT = Path("specs/features/v2-scenario/04-contract.md")
BLOCKS = [
    json.loads(block)
    for block in re.findall(
        r"`{3}json\n(.*?)\n`{3}", CONTRACT.read_text(encoding="utf-8"), re.DOTALL
    )
]
BINDING = next(item for item in BLOCKS if isinstance(item.get("statusCode"), str))
CASES = [item for item in BLOCKS if "case_id" in item]
CASE_IDS = [case["case_id"] for case in CASES]
HEADERS = {"Authorization": "Bearer synthetic"}
PATH = "/task/process"
INTERNAL = "/algorithm/analyze"
SENTINEL = "FAKE_SECRET /synthetic/private/file"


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
    """Read the bound actual field paths without external JSONPath dependency."""
    return {
        name: resolve(reply, path.replace("[*]", ".*").split("."))
        for name, path in paths.items()
    }


def build_layers(
    case: Data, *, sentinel: str | None = None
) -> tuple[Any, ScenarioEngine, bool]:
    _payload, directives = parse_directives(case["input"])
    endpoints = directives.binding_endpoints or V2_ENDPOINTS
    binding = Binding("tester", endpoints, "synthetic")
    engine = ScenarioEngine(directives, sentinel=sentinel)
    if directives.prior_session_scenario is not None:
        engine.seed_session(_payload["sessionId"], directives.prior_session_scenario)
    bearer = directives.internal_bearer or "synthetic"
    internal_headers = {"Authorization": f"Bearer {bearer}"}

    def send(body: Data, token: str) -> tuple[int, Data]:
        engine.forward_calls += 1
        reply = algo.post(INTERNAL, json=body, headers=internal_headers)
        return reply.status_code, reply.get_json()

    algo = algorithm(binding, [binding], [engine.model], scenario=engine).test_client()
    api = orchestrator(binding, send, scenario=engine).test_client()
    return (algo, api), engine, bearer != "synthetic"


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_frozen_fixture_two_layers(
    case: Data,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    caplog.set_level("INFO")
    (algo, api), engine, bad_bearer = build_layers(case, sentinel=SENTINEL)
    payload, directives = parse_directives(case["input"])
    snake = any("_" in key for key in payload)
    body = payload if snake else normalize(payload)

    b = api.post(PATH, json=body)
    assert b.status_code == 200
    reply_b = b.get_json()
    rid = reply_b["requestId"]
    assert rid
    calls, rule_calls, forward_calls = engine.calls, engine.rule_calls, engine.forward_calls
    model_texts = list(engine.model_texts)
    engine.calls = engine.rule_calls = engine.forward_calls = 0
    engine.model_texts = []

    a = algo.post(
        INTERNAL,
        json={**body, "requestId": rid},
        headers={"Authorization": f"Bearer {'unknown' if bad_bearer else 'synthetic'}"},
    )
    assert a.status_code == (401 if bad_bearer else 200)
    reply_a = a.get_json()
    if reply_b["statusCode"] != 400 and not bad_bearer:
        assert reply_a["requestId"] == rid

    for reply in (reply_a, reply_b):
        assert project(reply, BINDING) == case["expected"]
        assert SENTINEL not in json.dumps(reply, ensure_ascii=False)

    if directives.prior_session_scenario is not None:
        prior = directives.prior_session_scenario
        assert prior == engine.session_scenarios[payload["sessionId"]]
        for reply in (reply_a, reply_b):
            serialized = json.dumps(reply, ensure_ascii=False)
            for value in prior.values():
                assert value not in serialized

    out, err = capsys.readouterr()
    assert SENTINEL not in caplog.text + out + err

    if case["expected"]["modelStatus"] == "not_called":
        assert calls == 0
        assert rule_calls == 0
        assert forward_calls == (1 if bad_bearer else 0)
    else:
        assert calls == 1
        assert forward_calls == 1
        assert model_texts == [payload["userInput"]]
