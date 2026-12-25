"""V3 Drive (Streamlit AppTest) and Observe (sentinel + audit whitelist) checks."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from workflow_lab.chatbi_algorithm import algorithm
from workflow_lab.chatbi_orchestrator import orchestrator
from workflow_lab.chatbi_protocol import DEGRADED, Binding, Data
from workflow_lab.chatbi_v3 import V3Directives, V3Engine, parse_v3_directives

SENTINEL = "FAKE_SECRET /synthetic/private/file"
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


def _contract_cases() -> dict[str, Data]:
    matches = sorted(Path("specs").glob("*/v3-attr-auth/04-contract.md"))
    assert matches, "v3-attr-auth 04-contract.md not found"
    text = matches[-1].read_text(encoding="utf-8")
    blocks = [
        json.loads(block)
        for block in re.findall(r"```json\n(.*?)\n```", text, re.DOTALL)
    ]
    return {item["case_id"]: item for item in blocks if "case_id" in item}


CASES = _contract_cases()


def run_v3(case_id: str, *, sentinel: str | None = None) -> tuple[Data, V3Engine]:
    payload, directives = parse_v3_directives(CASES[case_id]["input"])
    binding = Binding("tester", directives.binding_endpoints, "synthetic")
    engine = V3Engine(directives, sentinel=sentinel)

    def send(body: Data, token: str) -> tuple[int, Data]:
        res = algo.post(
            "/algorithm/analyze", json=body, headers={"Authorization": f"Bearer {token}"}
        )
        return res.status_code, res.get_json()

    algo = algorithm(binding, [binding], [engine.model], v3=engine).test_client()
    api = orchestrator(binding, send, v3=engine).test_client()
    reply = api.post("/task/process", json=payload, headers={"X-ChatBI-Results": "list"}).get_json()
    return reply, engine


def v3_page(
    reply: Data, monkeypatch: pytest.MonkeyPatch, text: str = "甲地到乙地的流出流量"
) -> AppTest:
    monkeypatch.setenv("CHATBI_ISOLATED", "1")
    monkeypatch.setenv("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")
    with patch("workflow_lab.chatbi_http.process", return_value=(200, reply)):
        page = AppTest.from_file(
            "../src/workflow_lab/chatbi_web.py", default_timeout=10
        ).run()
        page.chat_input[0].set_value(text).run()
        return page


def test_v3_page_default_yesterday_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    reply, _ = run_v3("V3-02")
    assert reply["time_source"] == "default_yesterday"
    page = v3_page(reply, monkeypatch)
    assert not page.exception
    assert page.success[0].value == "正常 · 模型成功"
    assert any("time_source=default_yesterday" in c.value for c in page.caption)
    assert any("查询昨天从甲地流向乙地的流出流量" in t.value for t in page.text)
    assert not page.button


def test_v3_page_bidirectional_two_items(monkeypatch: pytest.MonkeyPatch) -> None:
    reply, _ = run_v3("V3-03")
    assert len(reply["results"]) == 2
    page = v3_page(reply, monkeypatch)
    assert not page.exception
    assert len(page.text) == 4
    assert "查询前天从甲地流向乙地的流出流量" in [t.value for t in page.text]
    assert "查询前天甲地从乙地流入的流量" in [t.value for t in page.text]
    assert not page.button


def test_v3_page_perspective_conversion(monkeypatch: pytest.MonkeyPatch) -> None:
    reply, _ = run_v3("V3-05")
    assert reply["viewSwapCount"] == 1
    page = v3_page(reply, monkeypatch)
    assert not page.exception
    assert any("物理流向=甲地→乙地" in c.value for c in page.caption)
    assert "查询前天乙地从甲地流入的流量" in [t.value for t in page.text]
    assert not page.button


def test_v3_page_other_missing_param_still_asks(monkeypatch: pytest.MonkeyPatch) -> None:
    reply, _ = run_v3("V3-01")
    clarification = {
        **reply,
        "statusCode": 202,
        "resultType": "clarification",
        "clarification": {
            "needed": True,
            "question": "请补充本端和对端信息。",
            "missingSlots": ["endpoints"],
            "preservedSlots": {"时间": "前天", "数据类型": "流量"},
        },
        "results": [],
        "questions": [],
    }
    page = v3_page(clarification, monkeypatch)
    assert not page.exception
    assert page.info[0].value == "请补充本端和对端信息。"
    assert any("已知条件" in m.value for m in page.markdown)
    assert not page.button


def test_v3_page_degraded_read_only_and_permission_rejection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    degraded, _ = run_v3("V3-08")
    page = v3_page(degraded, monkeypatch)
    assert not page.exception
    assert page.warning[0].value == DEGRADED
    assert not page.button and not page.success
    assert any("鉴权失败" in c.value for c in page.caption)

    rejected, _ = run_v3("V3-07")
    page = v3_page(rejected, monkeypatch)
    assert not page.exception
    assert page.error[0].value == "权限不足"
    assert not page.text and not page.button


def test_v3_observe_sentinel_and_audit_whitelist(
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    caplog.set_level(logging.INFO, logger="chatbi")
    case = CASES["V3-08"]
    payload, _ = parse_v3_directives(case["input"])
    binding = Binding("tester", ("乙地",), "synthetic")
    engine = V3Engine(
        V3Directives(binding_endpoints=("乙地",), query_approved=True, injected_scenario={
            "level1": "流量流向分析",
            "level2": "地域流量分析",
            "level3": "地市",
        }),
        sentinel=SENTINEL,
    )

    def fault(text: str) -> tuple[int, Data]:
        return 401, {"sentinel": SENTINEL}

    algo = algorithm(binding, [binding], [fault], v3=engine).test_client()

    def send(body: Data, token: str) -> tuple[int, Data]:
        res = algo.post(
            "/algorithm/analyze", json=body, headers={"Authorization": f"Bearer {token}"}
        )
        return res.status_code, res.get_json()

    api = orchestrator(binding, send, v3=engine).test_client()
    reply = api.post("/task/process", json=payload, headers={"X-ChatBI-Results": "list"}).get_json()
    assert reply["degraded"] is True
    assert reply["modelError"] == "auth_failed"
    assert reply["submitCalls"] == 0
    assert SENTINEL not in json.dumps(reply, ensure_ascii=False)

    page = v3_page(reply, monkeypatch)
    assert not page.exception
    assert not page.button
    page_dump = json.dumps(
        {
            "error": [x.value for x in page.error],
            "warning": [x.value for x in page.warning],
            "caption": [x.value for x in page.caption],
            "text": [x.value for x in page.text],
            "markdown": [x.value for x in page.markdown],
        },
        ensure_ascii=False,
    )
    assert SENTINEL not in page_dump

    events: list[Any] = [r.msg for r in caplog.records if r.name == "chatbi"]
    assert events
    for event in events:
        assert set(event) == AUDIT_KEYS
    out, err = capsys.readouterr()
    assert SENTINEL not in caplog.text + out + err + page_dump
