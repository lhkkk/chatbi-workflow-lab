"""Offline reference checks. No credentials or customer records required."""

from contextlib import ExitStack
from threading import Thread

import pytest
from streamlit.testing.v1 import AppTest
from werkzeug.serving import make_server

import backend_server
import main
from config import CommonConfig
from service.permission_service import check_permission, normalize_endpoint_perspective
from process_excel_questions import ChatBIClient

AUTH = {"province": "SH", "city": "ALL"}


def test_perspective():
    result = normalize_endpoint_perspective(
        {"本端": "南京", "对端": "上海", "流向": "流出"},
        "南京到上海", AUTH,
    )
    assert (result["本端"], result["对端"], result["流向"]) == ("上海", "南京", "流入")


def test_denied():
    assert not check_permission(AUTH, "江苏到广东", {"本端": "江苏", "对端": "广东"})["allowed"]


def test_unmapped_city_denied():
    assert not check_permission(AUTH, "南京到广州", {"本端": "南京", "对端": "广州"})["allowed"]


@pytest.fixture
def services(monkeypatch):
    assert not CommonConfig.LLM_ENABLED
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    with ExitStack() as stack:
        for app, key in [(main.app, "ALGO_PORT"), (backend_server.app, "BACKEND_PORT")]:
            server = stack.enter_context(make_server("127.0.0.1", 0, app, threaded=True))
            monkeypatch.setattr(CommonConfig, key, server.server_port)
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            stack.callback(worker.join, 3)
            stack.callback(server.shutdown)
        yield f"http://127.0.0.1:{CommonConfig.BACKEND_PORT}"


def test_excel_client(services):
    client = ChatBIClient(services)
    result = client.process_question("昨天南京到上海的流出流量", {}, 2)
    assert result.success
    assert "流向=流出" in result.response["questions"][0]
    client.reset_conversation()
    reply = client.send_request("南京到上海的流量")
    assert reply["status_code"] == 202 and "时间" in reply["analysis_result"]


def test_page(services):
    page = AppTest.from_file("web.py", default_timeout=30).run()
    assert not page.exception
    page.chat_input[0].set_value("昨天南京到上海的流出流量").run()
    assert not page.exception
    assert "流向=流出" in str(page.session_state["messages"][-1])
