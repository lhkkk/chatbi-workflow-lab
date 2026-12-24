"""Drive Streamlit through real loopback HTTP with a synthetic model."""

import json
import logging
import socket
from collections.abc import Iterator
from contextlib import contextmanager
from http.client import HTTPException
from pathlib import Path
from threading import Thread
from typing import Any
from unittest.mock import patch

import pytest
from flask import Flask
from streamlit.testing.v1 import AppTest
from werkzeug.serving import make_server

from workflow_lab import chatbi_http
from workflow_lab.chatbi_algorithm import algorithm, synthetic
from workflow_lab.chatbi_orchestrator import orchestrator
from workflow_lab.chatbi_protocol import DEGRADED, Binding, Data, local_binding


@contextmanager
def serve(app: Flask) -> Iterator[int]:
    server = make_server("127.0.0.1", 0, app)
    thread = Thread(target=server.serve_forever)
    thread.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def test_page(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("CHATBI_ISOLATED", "1")
    monkeypatch.setenv("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")
    caplog.set_level(logging.INFO, logger="chatbi")
    identity = Binding("tester", ("甲地", "乙地"), "fake-bearer")
    a, b = "昨天甲地到乙地的流出流量", "昨天从甲地流向乙地的流量"
    sentinel = "FAKE_SECRET /synthetic/private/file"
    calls = []

    def model(text: str) -> tuple[int, Data]:
        calls.append(text)
        if len(calls) == 1:
            return synthetic(text)
        if len(calls) == 2:
            return 401, {}
        raise TimeoutError(sentinel + text)

    with (
        serve(algorithm(identity, [identity], [model])) as algo,
        serve(orchestrator(identity)) as task,
    ):
        ports = {8001: task, 8002: algo}
        routes = []
        original = chatbi_http.post
        connect = socket.socket.connect

        def local(sock: socket.socket, address: Any) -> None:
            assert address[0] == "127.0.0.1" and address[1] in ports.values()
            connect(sock, address)

        def trace(
            port: int, path: str, body: Data, headers: dict[str, str]
        ) -> tuple[int, Data]:
            routes.append(path)
            if port == 8001:
                assert headers["X-ChatBI-Results"] == "list"
            response = original(ports[port], path, body, headers)
            assert sentinel not in str(response) and b not in str(response)
            return response

        with (
            patch.object(socket.socket, "connect", local),
            patch.object(chatbi_http, "post", trace),
        ):
            page = AppTest.from_file(
                "../src/workflow_lab/chatbi_web.py", default_timeout=10
            ).run()
            page.chat_input[0].set_value(a).run()
            assert not page.exception and "模型成功" in page.success[0].value
            assert page.text[1].value == "查询昨天从甲地流向乙地的流出流量"
            assert "甲地→乙地" in page.text[0].value
            assert page.caption[1].value.endswith(
                [vars(r)["msg"] for r in caplog.records if r.name == "chatbi"][-1][
                    "requestId"
                ]
            )
            page.chat_input[0].set_value(a).run()
            assert (
                page.warning[0].value == DEGRADED
                and not page.button
                and not page.success
            )
            assert (
                "鉴权失败" in page.caption[-1].value
                and "重试" in page.caption[-1].value
            )
            assert len(page.text) == 2
            page.chat_input[0].set_value(b).run()
            assert (
                page.error[0].value == "模型请求超时"
                and not page.text
                and not page.warning
            )
            assert not page.exception and "请求编号" in page.caption[1].value
            page.chat_input[0].set_value("昨天甲地到丙地的流出流量").run()
            assert page.error[0].value == "权限不足" and not page.text
        assert routes == ["/task/process", "/algorithm/analyze"] * 3 + ["/task/process"]
        assert calls == [a, a, b]
    events: list[Any] = [r.msg for r in caplog.records if r.name == "chatbi"]
    assert len(events) == 7
    for event in events:
        assert set(event) == {
            "requestId",
            "statusCode",
            "resultType",
            "modelStatus",
            "modelError",
            "elapsedMs",
            "errorCode",
        }
    for idx in (0, 2, 4):
        assert events[idx]["requestId"] == events[idx + 1]["requestId"]
    out, err = capsys.readouterr()
    for marker in (
        "FAKE_SECRET",
        "/synthetic/private",
        "fake-bearer",
        a,
        b,
        "Traceback",
    ):
        assert marker not in out + err + caplog.text


@pytest.mark.parametrize(
    "payload,expected",
    [
        (
            {
                "requestId": "r1",
                "resultType": "error",
                "error": {"message": "模型鉴权失败"},
            },
            "模型鉴权失败",
        ),
        (
            {
                "requestId": "r1",
                "resultType": "rejected",
                "error": {"message": "权限不足"},
            },
            "权限不足",
        ),
        ({"requestId": "r1", "resultType": "unknown"}, "服务异常"),
    ],
)
def test_render_error_text(payload: Data, expected: str) -> None:
    script = (
        "import json\n"
        "from workflow_lab.chatbi_web import render\n"
        f"render(json.loads({json.dumps(payload, ensure_ascii=False)!r}))\n"
    )
    page = AppTest.from_string(script).run()
    assert not page.exception
    assert page.error[0].value == expected


@pytest.mark.parametrize(
    "fault",
    [HTTPException("401"), OSError("5xx"), TimeoutError("unavailable")],
)
def test_page_unavailable_text(
    monkeypatch: pytest.MonkeyPatch, fault: Exception
) -> None:
    monkeypatch.setenv("CHATBI_ISOLATED", "1")
    monkeypatch.setenv("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")
    with patch("workflow_lab.chatbi_web.process", side_effect=fault):
        page = AppTest.from_file("../src/workflow_lab/chatbi_web.py").run()
        assert not page.exception
        page.chat_input[0].set_value("昨天甲地到乙地的流出流量").run()
        assert not page.exception
        assert page.error[0].value == "服务异常，请稍后重试"


def test_page_isolation_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CHATBI_ISOLATED", raising=False)
    monkeypatch.setenv("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")
    page = AppTest.from_file("../src/workflow_lab/chatbi_web.py").run()
    assert not page.exception
    assert page.error[0].value == "请先确认本机单用户隔离"
    assert not page.chat_input


def test_loopback_startup_guards(monkeypatch: pytest.MonkeyPatch) -> None:
    src = Path("src/workflow_lab")
    assert 'host="127.0.0.1"' in (src / "chatbi_algorithm.py").read_text()
    assert 'host="127.0.0.1"' in (src / "chatbi_orchestrator.py").read_text()
    assert "127.0.0.1" in (src / "chatbi_web.py").read_text()
    assert "CHATBI_SIMULATE" in (src / "chatbi_algorithm.py").read_text()
    monkeypatch.delenv("CHATBI_ISOLATED", raising=False)
    with pytest.raises(RuntimeError):
        local_binding()
    monkeypatch.setenv("CHATBI_ISOLATED", "1")
    monkeypatch.setenv("CHATBI_SUBJECT", "tester")
    monkeypatch.setenv("CHATBI_ENDPOINTS", "甲地,乙地")
    monkeypatch.setenv("CHATBI_TOKEN", "fake-bearer")
    binding = local_binding()
    assert binding.subject == "tester"
    assert binding.endpoints == ("甲地", "乙地")
    assert binding.token == "fake-bearer"
    assert binding.allows("昨天甲地到乙地的流出流量")
