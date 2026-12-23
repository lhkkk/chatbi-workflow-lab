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
