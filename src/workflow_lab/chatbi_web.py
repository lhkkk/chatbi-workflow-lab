"""Run with Streamlit on 127.0.0.1 only in an isolated lab."""

import os
from http.client import HTTPException
from uuid import uuid4

import streamlit as st

from workflow_lab.chatbi_http import process
from workflow_lab.chatbi_protocol import DEGRADED, FAILURES, Data


def render(data: Data) -> None:
    st.caption("请求编号 · " + data["requestId"])
    kind = data["resultType"]
    if kind in ("error", "rejected"):
        st.error(data["error"]["message"])
        return
    if kind == "clarification":
        st.info(data["clarification"]["question"])
        return
    if kind == "degraded_candidate":
        st.warning(DEGRADED)
        st.caption(FAILURES[data["modelError"]][1] + "，请稍后重试")
    elif kind == "normal":
        st.success("正常 · 模型成功")
    else:
        st.error("服务异常")
        return
    for item in data["results"]:
        attrs = item["attributes"]
        st.text(
            f"{attrs['时间']} · {attrs['本端']}→{attrs['对端']} · {attrs['流向']}{attrs['数据类型']}"
        )
        st.text(item["standardQuestion"])


def main() -> None:
    st.set_page_config(page_title="流量问题核对", page_icon="↗")
    st.title("流量问题核对")
    st.caption("本机合成演练 · 仅核对问题，不执行查询")
    if os.getenv("CHATBI_ISOLATED") != "1":
        st.error("请先确认本机单用户隔离")
        return
    session = st.session_state.setdefault("session_id", uuid4().hex)
    text = st.chat_input("例如，昨天甲地到乙地的流出流量")
    if text:
        try:
            _, reply = process({"sessionId": session, "userInput": text})
            render(reply)
        except (OSError, HTTPException, KeyError, TypeError, ValueError):
            st.error("服务异常，请稍后重试")


if __name__ == "__main__":
    main()
