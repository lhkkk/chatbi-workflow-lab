from typing import Any
from unittest.mock import Mock

import pytest

from workflow_lab.chatbi_algorithm import algorithm, candidate, run_models, synthetic
from workflow_lab.chatbi_protocol import Binding


def test_no_partial_output() -> None:
    a = "昨天甲地到乙地的流出流量"
    b = "昨天从甲地流向乙地的流量"
    assert candidate(a) == synthetic(a)[1] and candidate(b) is None
    assert run_models(b, [synthetic, Mock(return_value=(401, {}))]) == (
        None,
        "auth_failed",
    )


@pytest.mark.parametrize(
    "event,expected",
    [(401, "auth_failed"), (503, "upstream_5xx"), (429, "unavailable")],
)
def test_failure(event: int, expected: str) -> None:
    user = Binding("user", ("甲地", "乙地"), "test")
    client = algorithm(user, [user], [Mock(return_value=(event, {}))]).test_client()
    r = client.post(
        "/algorithm/analyze",
        json={"userInput": "昨天甲地到乙地的流出流量"},
        headers={"Authorization": "Bearer test"},
    )
    assert r.get_json()["modelError"] == expected and r.get_json()["candidateOnly"]


def test_denied_after_generation() -> None:
    user = Binding("user", ("甲地", "乙地"), "test")
    client = algorithm(
        user, [user], [lambda _: synthetic("昨天甲地到丙地的流出流量")]
    ).test_client()
    r = client.post(
        "/algorithm/analyze",
        json={"userInput": "昨天甲地到乙地的流出流量"},
        headers={"Authorization": "Bearer test"},
    )
    assert (
        r.get_json()["modelStatus"] == "succeeded" and r.get_json()["statusCode"] == 403
    )
    assert not r.get_json()["results"] and not r.get_json()["questions"]


@pytest.mark.parametrize("auth", [{}, {"Authorization": "Bearer wrong"}])
@pytest.mark.parametrize(
    "payload",
    [
        {"json": {}},
        {"json": {"userInput": ""}},
        {"json": {"status_code": 200}},
        {"data": "{", "content_type": "application/json"},
        {"data": "x", "content_type": "text/plain"},
    ],
)
def test_auth_before_body_validation(
    auth: dict[str, str], payload: dict[str, Any]
) -> None:
    user = Binding("user", ("甲地", "乙地"), "test")
    model = Mock()
    client = algorithm(user, [user], [model]).test_client()
    r = client.post("/algorithm/analyze", headers=auth, **payload)
    assert (r.status_code, r.get_json()["statusCode"]) == (401, 403)
    assert (
        r.get_json()["modelStatus"] == "not_called" and r.get_json()["sessionId"] == ""
    )
    r = client.get("/algorithm/analyze", headers=auth)
    assert (r.status_code, r.get_json()["statusCode"]) == (401, 403)
    model.assert_not_called()


def test_valid_auth_body_validation() -> None:
    user = Binding("user", ("甲地", "乙地"), "test")
    model = Mock()
    client = algorithm(user, [user], [model]).test_client()
    auth = {"Authorization": "Bearer test"}
    cases: list[tuple[dict[str, Any], int]] = [
        ({"json": {}}, 200),
        ({"json": {"userInput": ""}}, 200),
        ({"data": "{", "content_type": "application/json"}, 400),
        ({"data": "x", "content_type": "text/plain"}, 415),
    ]
    for request, http in cases:
        r = client.post("/algorithm/analyze", headers=auth, **request)
        assert r.status_code == http
        assert r.get_json()["statusCode"] == 400
    assert client.get("/algorithm/analyze", headers=auth).status_code == 405
    model.assert_not_called()
