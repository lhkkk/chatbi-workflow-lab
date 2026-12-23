"""Replay the frozen examples, including legacy payloads, without a model account."""

import json
import re
from pathlib import Path
from typing import Any
from unittest.mock import Mock, patch

import pytest

from workflow_lab.chatbi_algorithm import algorithm
from workflow_lab.chatbi_orchestrator import orchestrator
from workflow_lab.chatbi_protocol import Binding, normalize

spec = Path("specs/features/basic-chat/04-contract.md").read_text()
legacy, normal, degraded, error, denied = [
    json.loads(block) for block in re.findall(r"`{3}json\n(.*?)\n`{3}", spec, re.DOTALL)
]
A = legacy["user_input"]
B = "昨天从甲地流向乙地的流量"
valid = Binding("tester", ("甲地", "乙地"), "synthetic")
headers = {"Authorization": "Bearer synthetic"}
path = "/task/process"
internal = "/algorithm/analyze"


@pytest.mark.parametrize("snake", [True, False])
@pytest.mark.parametrize(
    "question,event,expected",
    [(A, 200, normal), (A, 401, degraded), (B, 401, error), (A, 403, denied)],
)
def test_snapshots(
    snake: bool, question: str, event: int, expected: dict[str, Any]
) -> None:
    identity = valid if event != 403 else Binding("limited", ("甲地",), "synthetic")
    model = Mock(return_value=(event, normal["results"][0]))
    algo = algorithm(identity, [identity], [model]).test_client()
    seen = []

    def send(body: dict[str, Any], token: str) -> tuple[int, Any]:
        assert token == identity.token and "auth" not in body
        reply = algo.post(internal, json=body, headers=headers)
        seen.append(reply.get_json())
        return reply.status_code, reply.get_json()

    api = orchestrator(identity, send).test_client()
    body = dict(legacy, user_input=question)
    for client, url in [(algo, internal), (api, path)]:
        r = client.post(url, json=body if snake else normalize(body), headers=headers)
        assert r.status_code == 200
        assert r.get_json()["requestId"]
        assert r.get_json() == dict(expected, requestId=r.get_json()["requestId"])
    assert seen == ([] if event == 403 else [r.get_json()])
    assert model.call_count == (0 if event == 403 else 2)
    if event == 200:
        assert r.get_json()["questions"][0] == normal["analysisResult"]
        assert r.get_json()["intermediateResult"]["attributes"]["时间"] == "昨天"


def test_validation() -> None:
    model = Mock()
    send = Mock()
    for client, url in [
        (algorithm(valid, [valid], [model]).test_client(), internal),
        (orchestrator(valid, send).test_client(), path),
    ]:
        invalid: list[dict[str, Any]] = [
            {"userInput": "x"},
            {"user_input": " "},
            {"questions": [1]},
            {"historyChat": [{}]},
            {"sessionId": ""},
            {"status_code": True},
            {
                "intermediate_result": {
                    "missingAttributes": [],
                    "missing_attributes": ["时间"],
                }
            },
            *[{"status_code": i} for i in range(200, 206)],
        ]
        for bad in invalid:
            r = client.post(url, json={**legacy, **bad}, headers=headers)
            assert (r.status_code, r.get_json()["statusCode"]) == (200, 400)
        for code, reply in [
            (405, client.get(url)),
            (415, client.post(url, data="x", headers=headers)),
            (
                400,
                client.post(
                    url, data="{", content_type="application/json", headers=headers
                ),
            ),
        ]:
            assert (reply.status_code, reply.get_json()["statusCode"]) == (code, 400)
    model.assert_not_called()
    send.assert_not_called()


def test_identity() -> None:
    spy = Mock()
    other = Binding("other", valid.endpoints, valid.token)
    with patch("workflow_lab.chatbi_algorithm.candidate") as rule:
        for table, auth in [
            ([valid], {}),
            ([valid], {"Authorization": "Bearer unknown"}),
            ([valid, other], headers),
            ([other], headers),
            ([], headers),
        ]:
            api = algorithm(valid, table, [spy]).test_client()
            r = api.post(internal, json=legacy, headers=auth)
            assert (r.status_code, r.get_json()["statusCode"]) == (401, 403)
        for user in [Binding("", (), ""), Binding("x", ("乙地",), "x")]:
            r = (
                orchestrator(user, spy)
                .test_client()
                .post(path, json=dict(legacy, userId="tester"))
            )
            assert r.get_json()["statusCode"] == 403
        rule.assert_not_called()
        spy.assert_not_called()


@pytest.mark.parametrize(
    "event,category",
    [
        (401, "auth_failed"),
        (503, "upstream_5xx"),
        (TimeoutError(), "timeout"),
        (200, "unavailable"),
        (ValueError(), "unavailable"),
    ],
)
def test_failures(event: Any, category: str) -> None:
    first = Mock(
        return_value=(
            200,
            dict(
                normal["results"][0],
                attributes={**normal["results"][0]["attributes"], "时间": "前天"},
            ),
        )
    )
    fail = Mock(
        side_effect=event if isinstance(event, Exception) else None,
        return_value=(event, {}),
    )
    last = Mock()
    api = algorithm(valid, [valid], [first, fail, last]).test_client()
    for q, expected in [(A, degraded), (B, error)]:
        r = api.post(
            internal, headers=headers, json=dict(legacy, user_input=q)
        ).get_json()
        assert r["modelStatus"] == "failed" and r["modelError"] == category
        assert r["results"] == expected["results"]
        assert r["statusCode"] == expected["statusCode"]
    assert first.call_count == fail.call_count == 2
    last.assert_not_called()


def test_gateway_and_lists() -> None:
    for fault, http in [(TimeoutError(), 504), ((200, {}), 502), ((401, denied), 200)]:
        api = orchestrator(valid, Mock(side_effect=[fault])).test_client()
        r = api.post(path, json=legacy)
        assert r.status_code == http
        assert r.get_json()["modelStatus"] == ("not_called" if http == 200 else None)
        assert r.get_json()["statusCode"] == (403 if http == 200 else 500)

    from workflow_lab.chatbi_algorithm import synthetic

    reverse = synthetic("昨天乙地到甲地的流出流量")[1]

    def double(body: dict[str, Any], token: str) -> tuple[int, Any]:
        return 200, dict(
            normal,
            requestId=body["requestId"],
            results=[*normal["results"], reverse],
            questions=[*normal["questions"], reverse["standardQuestion"]],
        )

    client = orchestrator(valid, double).test_client()
    old = client.post(path, json=legacy).get_json()
    assert (
        old["error"]["code"] == "MULTI_RESULT_UNSUPPORTED"
        and not old["results"]
        and not old["questions"]
    )
    full = client.post(
        path, json=legacy, headers={"X-ChatBI-Results": "list"}
    ).get_json()
    assert full["results"] == [*normal["results"], reverse]
    assert full["questions"] == [*normal["questions"], reverse["standardQuestion"]]


def test_metrics() -> None:
    from copy import deepcopy

    from workflow_lab.chatbi_eval import evaluate

    actual = deepcopy(normal)
    actual["results"][0]["attributes"]["时间"] = "前天"
    record = evaluate(200, actual, normal["results"][0])
    assert record == {
        "service_success": True,
        "model_success": True,
        "fields_match": False,
        "semantic_match": True,
    }
    assert not evaluate(200, degraded, normal["results"][0])["model_success"]


def test_health_and_session_isolation() -> None:
    from workflow_lab.chatbi_algorithm import synthetic

    for offline in (True, False):
        client = orchestrator(valid, Mock(), disabled=offline).test_client()
        assert client.get("/task/health").get_json() == {"llmDisabled": offline}

    def send(body: dict[str, Any], token: str) -> tuple[int, Any]:
        assert not body["historyInput"] and not body["questions"]
        result = synthetic(body["userInput"])[1]
        return 200, dict(
            normal,
            requestId=body["requestId"],
            sessionId=body["sessionId"],
            analysisResult=result["standardQuestion"],
            results=[result],
            questions=[result["standardQuestion"]],
            intermediateResult=dict(
                normal["intermediateResult"], attributes=result["attributes"]
            ),
        )

    one = orchestrator(valid, send).test_client()
    two = orchestrator(Binding("second", ("甲地", "丙地"), "other"), send).test_client()
    ids = set()
    for client, sid, time in [
        (one, "s1", "昨天"),
        (one, "s2", "前天"),
        (two, "s1", "今天"),
        (one, "s1", "今天"),
    ]:
        body = dict(
            legacy,
            session_id=sid,
            user_input=A.replace("昨天", time),
            history_input=[{"role": "user", "content": "无关"}],
        )
        r = client.post(path, json=body).get_json()
        assert r["sessionId"] == sid
        assert (
            (time in r["analysisResult"]) if client is one else r["statusCode"] == 403
        )
        ids.add(r["requestId"])
    assert len(ids) == 4


def test_injected_clarification_and_recheck() -> None:
    from workflow_lab.chatbi_algorithm import synthetic

    def send(body: dict[str, Any], token: str) -> tuple[int, Any]:
        if body["userInput"] == A:
            return 200, dict(
                normal,
                requestId=body["requestId"],
                results=[synthetic("昨天甲地到丙地的流出流量")[1]],
            )
        return 200, dict(
            normal,
            requestId=body["requestId"],
            statusCode=202,
            resultType="clarification",
            analysisResult="何时？",
            results=[],
            questions=[],
            clarification={
                "needed": True,
                "question": "何时？",
                "missingSlots": ["时间"],
                "preservedSlots": {"本端": "甲地"},
            },
        )

    api = orchestrator(valid, send).test_client()
    r = api.post(path, json=legacy).get_json()
    assert (
        r["statusCode"] == 403 and not r["results"] and r["modelStatus"] == "succeeded"
    )
    assert api.post(path, json=dict(legacy, user_input=B)).get_json()["clarification"][
        "missingSlots"
    ] == ["时间"]


@pytest.mark.parametrize(
    "event,category,code,message",
    [
        (401, "auth_failed", "MODEL_AUTH_FAILED", "模型鉴权失败"),
        (TimeoutError(), "timeout", "MODEL_TIMEOUT", "模型请求超时"),
        (503, "upstream_5xx", "MODEL_UPSTREAM_5XX", "模型服务异常"),
        (200, "unavailable", "MODEL_UNAVAILABLE", "模型不可用"),
        (
            RuntimeError("fake-private"),
            "unavailable",
            "MODEL_UNAVAILABLE",
            "模型不可用",
        ),
    ],
)
def test_two_layer_failures(event: Any, category: str, code: str, message: str) -> None:
    fail = Mock(
        side_effect=event if isinstance(event, Exception) else None,
        return_value=(event, {}),
    )
    algo = algorithm(valid, [valid], [fail]).test_client()
    replies = []

    def send(body: dict[str, Any], token: str) -> tuple[int, Any]:
        r = algo.post(internal, json=body, headers=headers)
        replies.append(r.get_json())
        return r.status_code, r.get_json()

    api = orchestrator(valid, send).test_client()
    for q, expected in [(A, degraded), (B, error)]:
        r = api.post(path, json=dict(legacy, user_input=q))
        snapshot = dict(
            expected, requestId=r.get_json()["requestId"], modelError=category
        )
        if q == B:
            snapshot.update(
                analysisResult=message, error={"code": code, "message": message}
            )
        assert r.status_code == 200
        assert replies[-1] == r.get_json() == snapshot
    assert fail.call_count == 2


def test_defaults_disabled_and_aliases() -> None:
    api = algorithm(valid, [valid], []).test_client()
    body = {
        "userInput": A,
        "history_chat": [{"role": "user", "content": "合成"}],
        "primary_scene": None,
    }
    first = api.post(internal, json=body, headers=headers).get_json()
    second = api.post(internal, json=body, headers=headers).get_json()
    assert first["sessionId"] and first["sessionId"] != second["sessionId"]
    assert first["modelStatus"] == "not_called" and first["statusCode"] == 500
    assert first["error"]["code"] == "INTERNAL" and not first["results"]


@pytest.mark.parametrize("field", ["sessionId", "requestId"])
def test_bad_gateway_session(field: str) -> None:

    def send(body: dict[str, Any], token: str) -> tuple[int, Any]:
        result = dict(normal, requestId=body["requestId"])
        result[field] = "another"
        return 200, result

    reply = orchestrator(valid, send).test_client().post(path, json=legacy)
    assert reply.status_code == 502 and not reply.get_json()["results"]
