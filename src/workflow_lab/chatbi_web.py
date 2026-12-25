"""Run with Streamlit on 127.0.0.1 only in an isolated lab."""

import os
from http.client import HTTPException
from uuid import uuid4

import streamlit as st

from workflow_lab.chatbi_http import process
from workflow_lab.chatbi_protocol import DEGRADED, FAILURES, Data

ATTR_KEYS = ("时间", "本端", "对端", "流向", "数据类型")


def render(data: Data) -> None:
    st.caption("请求编号 · " + data["requestId"])
    kind = data["resultType"]
    if kind in ("error", "rejected"):
        st.error(data["error"]["message"])
        return
    if kind == "clarification":
        clarification = data["clarification"]
        st.info(clarification["question"])
        preserved = clarification.get("preservedSlots", {})
        if preserved:
            known = "、".join(f"{key}={value}" for key, value in preserved.items())
            st.markdown(f"已知条件 · {known}")
        return
    if kind == "degraded_candidate":
        st.warning(DEGRADED)
        st.caption(FAILURES[data["modelError"]][1] + "，请稍后重试")
    elif kind == "normal":
        st.success("正常 · 模型成功")
    else:
        st.error("服务异常")
        return
    primary = data.get("primaryScene") or ""
    secondary = data.get("secondaryScene") or ""
    third = data.get("thirdScene") or ""
    if primary or secondary or third:
        confidence = data.get("thirdSceneConfidence")
        display = f"{confidence:.2f}" if isinstance(confidence, (int, float)) else "待确认"
        st.markdown(
            f"场景 · 一级={primary or '未识别'} / 二级={secondary or '未识别'} / "
            f"三级={third or '未识别'} · 三级置信度={display}"
        )
    if data.get("time_source") == "default_yesterday":
        st.caption("时间来源 · 缺时间默认补齐昨天（time_source=default_yesterday）")
    for item in data["results"]:
        if "time_source" in data and "view" in item:
            view, flow = item["view"], item["physicalFlow"]
            st.caption(
                f"视角 · 本端={view['local']} / 对端={view['remote']} / "
                f"物理流向={flow['from']}→{flow['to']}"
            )
        attrs = item.get("attributes", {})
        if all(key in attrs for key in ATTR_KEYS):
            st.text(
                f"{attrs['时间']} · {attrs['本端']}→{attrs['对端']} · "
                f"{attrs['流向']}{attrs['数据类型']}"
            )
        else:
            parts = [f"{key}={attrs[key]}" for key in ATTR_KEYS if key in attrs]
            st.text(" · ".join(parts) if parts else "无属性")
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
