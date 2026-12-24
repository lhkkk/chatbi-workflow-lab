"""Replay the frozen examples, including legacy payloads, without a model account."""

import json
import re
import socket
from copy import deepcopy
from pathlib import Path
from typing import Any
from unittest.mock import Mock, patch

import pytest

from workflow_lab.chatbi_algorithm import algorithm, synthetic
from workflow_lab.chatbi_eval import evaluate
from workflow_lab.chatbi_orchestrator import orchestrator
from workflow_lab.chatbi_protocol import DEGRADED, Binding, normalize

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
            (405, client.get(url, headers=headers)),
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


def clarification_reply(body: dict[str, Any], **changes: Any) -> dict[str, Any]:
    question = "何时？"
    reply = dict(
        normal,
        sessionId=body["sessionId"],
        requestId=body.get("requestId", ""),
        statusCode=202,
        analysisResult=question,
        isNewTask=False,
        intermediateResult={"attributes": {}, "missingAttributes": [], "keywords": []},
        results=[],
        questions=[],
        resultType="clarification",
        modelStatus="succeeded",
        modelError=None,
        degraded=False,
        candidateOnly=False,
        clarification={
            "needed": True,
            "question": question,
            "missingSlots": ["时间"],
            "preservedSlots": {"本端": "甲地"},
        },
        error=None,
    )
    reply.update(changes)
    return reply


def test_injected_clarification_and_recheck() -> None:
    def send(body: dict[str, Any], token: str) -> tuple[int, Any]:
        if body["userInput"] == A:
            return 200, dict(
                normal,
                requestId=body["requestId"],
                results=[synthetic("昨天甲地到丙地的流出流量")[1]],
            )
        return 200, clarification_reply(body)

    api = orchestrator(valid, send).test_client()
    r = api.post(path, json=legacy).get_json()
    assert (
        r["statusCode"] == 403 and not r["results"] and r["modelStatus"] == "succeeded"
    )
    reply = api.post(path, json=dict(legacy, user_input=B))
    assert reply.status_code == 200
    assert reply.get_json() == clarification_reply(
        normalize(dict(legacy, user_input=B)),
        requestId=reply.get_json()["requestId"],
    )
    assert reply.get_json()["clarification"]["missingSlots"] == ["时间"]


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: r.update(isNewTask="bogus"),
        lambda r: r.update(isNewTask=True),
        lambda r: r.update(unexpected="leak"),
        lambda r: r.update(modelStatus="failed", modelError="auth_failed"),
        lambda r: r.update(modelStatus="not_called", modelError="auth_failed"),
        lambda r: r.update(analysisResult="另一句"),
        lambda r: r["clarification"].update(unexpected="leak"),
        lambda r: r["clarification"].update(needed="true"),
        lambda r: r["clarification"].update(question=123),
        lambda r: r["clarification"].update(missingSlots="时间"),
        lambda r: r["clarification"].update(preservedSlots=["甲地"]),
    ],
)
def test_clarification_strict(mutate: Any) -> None:
    def send(body: dict[str, Any], token: str) -> tuple[int, Any]:
        reply = clarification_reply(body)
        mutate(reply)
        return 200, reply

    r = orchestrator(valid, send).test_client().post(path, json=legacy)
    assert r.status_code == 502
    body = r.get_json()
    assert (
        body["statusCode"] == 500
        and body["modelStatus"] is None
        and body["error"]["code"] == "INTERNAL"
        and body["isNewTask"] is False
        and not body["results"]
        and "unexpected" not in body
    )


def test_clarification_recheck() -> None:
    def send(body: dict[str, Any], token: str) -> tuple[int, Any]:
        return 200, clarification_reply(
            body, clarification=clarification_reply(body)["clarification"]
            | {"preservedSlots": {"本端": "丙地"}}
        )

    r = orchestrator(valid, send).test_client().post(path, json=legacy)
    assert r.status_code == 200 and r.get_json()["statusCode"] == 403
    assert not r.get_json()["results"] and r.get_json()["modelStatus"] == "succeeded"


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


@pytest.mark.parametrize(
    "fault,http",
    [
        (ConnectionRefusedError("refused"), 504),
        (OSError("network unreachable"), 504),
        (TimeoutError("timeout"), 504),
        (json.JSONDecodeError("bad", "{", 0), 502),
        (ValueError("corrupt"), 502),
    ],
)
def test_gateway_transport_vs_corrupt(fault: Exception, http: int) -> None:
    client = orchestrator(valid, Mock(side_effect=fault)).test_client()
    r = client.post(path, json=legacy)
    body = r.get_json()
    assert r.status_code == http
    assert body["statusCode"] == 500 and body["modelStatus"] is None
    assert body["error"]["code"] == "INTERNAL" and body["isNewTask"] is False
    assert not body["results"] and not body["questions"]


def test_real_connection_refused() -> None:
    from workflow_lab import chatbi_http

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    unused = sock.getsockname()[1]
    sock.close()
    client = orchestrator(valid, lambda body, token: chatbi_http.post(unused, internal, body, headers)).test_client()
    r = client.post(path, json=legacy)
    assert r.status_code == 504 and r.get_json()["modelStatus"] is None
    assert r.get_json()["error"]["code"] == "INTERNAL"


def test_is_new_task_semantics() -> None:

    with (
        orchestrator(valid, Mock()).test_client() as client,
        client.post(path, json=legacy) as r,
    ):
        assert r.get_json()["isNewTask"] is False
        assert r.get_json()["error"]["code"] == "INTERNAL"
    algo = algorithm(valid, [valid], []).test_client()
    r = algo.post(internal, json=legacy, headers=headers).get_json()
    assert r["isNewTask"] is False and r["modelStatus"] == "not_called"
    assert error["isNewTask"] is True and denied["isNewTask"] is False
    assert normal["isNewTask"] is True and degraded["isNewTask"] is True


def test_ac3_two_layer_service_path() -> None:
    drift = dict(
        normal["results"][0],
        attributes={**normal["results"][0]["attributes"], "时间": "前天"},
    )
    model = Mock(return_value=(200, drift))
    algo = algorithm(valid, [valid], [model]).test_client()

    def send(body: dict[str, Any], token: str) -> tuple[int, Any]:
        r = algo.post(internal, json=body, headers=headers)
        return r.status_code, r.get_json()

    api = orchestrator(valid, send).test_client()
    r = api.post(path, json=legacy)
    assert r.status_code == 200 and r.get_json()["statusCode"] == 203
    assert evaluate(r.status_code, r.get_json(), normal["results"][0]) == {
        "service_success": True,
        "model_success": True,
        "fields_match": False,
        "semantic_match": True,
    }
    assert r.get_json()["results"][0]["attributes"]["时间"] == "前天"
    assert r.get_json()["questions"][0] == normal["analysisResult"]
    assert model.call_count == 1


def test_legacy_excel_read_path() -> None:
    def legacy_read(payload: dict[str, Any]) -> tuple[int, dict[str, Any], str]:
        old = {re.sub(r"([A-Z])", r"_\1", k).lower(): v for k, v in payload.items()}
        questions = old["questions"]
        text = questions[0] if questions else old["analysis_result"]
        return old["status_code"], old["intermediate_result"]["attributes"], text

    events = [200, 401, TimeoutError(), 503]

    def send(body: dict[str, Any], token: str) -> tuple[int, Any]:
        event = events.pop(0)
        model = Mock(
            side_effect=event if isinstance(event, Exception) else None,
            return_value=(event, normal["results"][0]),
        )
        r = algorithm(valid, [valid], [model]).test_client().post(
            internal, json=body, headers=headers
        )
        return r.status_code, r.get_json()

    api = orchestrator(valid, send).test_client()
    code, attrs, text = legacy_read(api.post(path, json=legacy).get_json())
    assert code == 203 and attrs == normal["intermediateResult"]["attributes"]
    assert text == normal["analysisResult"]

    r = api.post(path, json=legacy)
    code, attrs, text = legacy_read(r.get_json())
    assert code == 203 and text.startswith(DEGRADED + "：")
    assert (
        r.get_json()["modelStatus"] == "failed"
        and attrs == degraded["intermediateResult"]["attributes"]
    )

    for message in ("模型请求超时", "模型服务异常"):
        r = api.post(path, json=dict(legacy, user_input=B))
        code, attrs, text = legacy_read(r.get_json())
        assert code == 500 and not attrs and text == message
        assert r.get_json()["modelStatus"] == "failed"
