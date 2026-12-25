"""V2 Drive verification via Streamlit AppTest on frozen V2 responses."""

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
from workflow_lab.chatbi_scenario import (
    V2_ENDPOINTS,
    ScenarioEngine,
    parse_directives,
)

CONTRACT = Path("specs/features/v2-scenario/04-contract.md")
CASES = {
    item["case_id"]: item
    for item in (
        json.loads(block)
        for block in re.findall(
            r"`{3}json\n(.*?)\n`{3}", CONTRACT.read_text(encoding="utf-8"), re.DOTALL
        )
    )
    if "case_id" in item
}
SENTINEL = "FAKE_SECRET /synthetic/private/file"


def run_v2(case_id: str, *, sentinel: str | None = None) -> tuple[Data, ScenarioEngine]:
    case = CASES[case_id]
    payload, directives = parse_directives(case["input"])
    endpoints = directives.binding_endpoints or V2_ENDPOINTS
    binding = Binding("tester", endpoints, "synthetic")
    engine = ScenarioEngine(directives, sentinel=sentinel)
    bearer = directives.internal_bearer or "synthetic"
    internal_headers = {"Authorization": f"Bearer {bearer}"}

    def send(body: Data, token: str) -> tuple[int, Data]:
        res = algo.post("/algorithm/analyze", json=body, headers=internal_headers)
        return res.status_code, res.get_json()

    algo = algorithm(binding, [binding], [engine.model], scenario=engine).test_client()
    api = orchestrator(binding, send, scenario=engine).test_client()
    reply = api.post("/task/process", json=payload).get_json()
    return reply, engine


def v2_page(reply: Data, monkeypatch: pytest.MonkeyPatch) -> AppTest:
    monkeypatch.setenv("CHATBI_ISOLATED", "1")
    monkeypatch.setenv("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")
    with patch("workflow_lab.chatbi_http.process", return_value=(200, reply)):
        page = AppTest.from_file(
            "../src/workflow_lab/chatbi_web.py", default_timeout=10
        ).run()
        page.chat_input[0].set_value("昨天甲地各地市到乙地的流出流量").run()
        return page


def test_v2_page_three_level_scene(monkeypatch: pytest.MonkeyPatch) -> None:
    reply, _ = run_v2("L3-EX-01")
    page = v2_page(reply, monkeypatch)
    assert not page.exception
    assert page.success[0].value == "正常 · 模型成功"
    assert any(
        "一级=流量流向分析 / 二级=地域流量分析 / 三级=地市" in item.value
        and "三级置信度=1.00" in item.value
        for item in page.markdown
    )
    assert not page.button


@pytest.mark.parametrize(
    "case_id,confidence",
    [
        ("L1-EX-02", "0.50"),
        ("L1-EX-03", "1.00"),
        ("L2-EX-02", "1.00"),
        ("L3-EX-02", "1.00"),
        ("L3-EX-05", "1.00"),
    ],
)
def test_v2_page_partial_attributes_safe(
    case_id: str, confidence: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    reply, _ = run_v2(case_id)
    page = v2_page(reply, monkeypatch)
    assert not page.exception
    assert not any("服务异常" in item.value for item in page.error)
    assert any(
        "场景 ·" in item.value and f"三级置信度={confidence}" in item.value
        for item in page.markdown
    )
    assert len(page.text) == 2


@pytest.mark.parametrize("case_id", ["AMB-01", "AMB-02", "UNK-01"])
def test_v2_page_clarification_preserves_slots(
    case_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    reply, _ = run_v2(case_id)
    page = v2_page(reply, monkeypatch)
    assert not page.exception
    assert page.info[0].value == reply["clarification"]["question"]
    assert any("已知条件 ·" in item.value for item in page.markdown)
    assert not page.button and not page.text


def test_v2_page_degraded_readonly(monkeypatch: pytest.MonkeyPatch) -> None:
    reply, _ = run_v2("MF-01")
    page = v2_page(reply, monkeypatch)
    assert not page.exception
    assert page.warning[0].value == DEGRADED
    assert not page.button and not page.success
    assert any("三级置信度=待确认" in item.value for item in page.markdown)
    assert any("鉴权失败" in item.value for item in page.caption)


def test_v2_drive_sentinel_scan(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    caplog.set_level(logging.INFO, logger="chatbi")
    reply, _ = run_v2("MF-02", sentinel=SENTINEL)
    assert SENTINEL not in json.dumps(reply, ensure_ascii=False)
    page = v2_page(reply, monkeypatch)
    assert not page.exception
    rendered = "\n".join(
        [item.value for item in page.text]
        + [item.value for item in page.markdown]
        + [item.value for item in page.caption]
        + [item.value for item in page.warning]
        + [item.value for item in page.error]
    )
    out, err = capsys.readouterr()
    assert SENTINEL not in rendered + caplog.text + out + err
    events: list[Any] = [record.msg for record in caplog.records if record.name == "chatbi"]
    assert events and all(
        set(event)
        == {
            "requestId",
            "statusCode",
            "resultType",
            "modelStatus",
            "modelError",
            "elapsedMs",
            "errorCode",
        }
        for event in events
    )
