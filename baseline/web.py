# -*- coding: utf-8 -*-


import json
from datetime import datetime
import time
import uuid
from copy import deepcopy

import pytz
import streamlit as st

from config import CommonConfig
from data_source.data_source import DataSource
from utils.api_case_utils import convert_keys_to_camel_case, convert_keys_to_snake_case
from utils.json_utils import safe_json_loads


log = CommonConfig.log
ACTIVE_WORKFLOW_STATUSES = {100, 101, 200, 201, 202, 203, 204, 205}
CONVERSATION_STATE_DEFAULTS = {
    "status_code": 100,
    "primary_scene": "",
    "secondary_scene": "",
    "third_scene": "",
    "intermediate_result": {},
    "questions": [],
}


def _new_session_id():
    """生成一个新的前端会话 ID。"""
    return uuid.uuid4().hex


def _default_conversation_state():
    """返回前端侧默认的工作流状态。"""
    return deepcopy(CONVERSATION_STATE_DEFAULTS)


def _assistant_greeting_message():
    """生成页面初始欢迎消息。"""
    greeting = "有什么可以帮你的吗？"
    return {"role": "assistant", "content": greeting, "display": greeting}


def _current_beijing_time():
    """获取当前北京时间，用于页面展示。"""
    return datetime.now(tz=pytz.utc).astimezone(pytz.timezone("Asia/Shanghai"))


def _extract_workflow_state(payload):
    """从响应 payload 中提取可续接的工作流状态。"""
    if not isinstance(payload, dict):
        return None

    payload = convert_keys_to_snake_case(payload)
    status_code = payload.get("status_code")
    if status_code not in ACTIVE_WORKFLOW_STATUSES:
        return None

    state = _default_conversation_state()
    state["status_code"] = status_code
    state["primary_scene"] = payload.get("primary_scene", "") or ""
    state["secondary_scene"] = payload.get("secondary_scene", "") or ""
    state["third_scene"] = payload.get("third_scene", "") or ""
    state["intermediate_result"] = payload.get("intermediate_result", {}) or {}
    state["questions"] = payload.get("questions", []) or []
    return state


def _extract_payload_from_message(message):
    """从历史消息里提取结构化 payload。"""
    if not isinstance(message, dict):
        return None

    payload = message.get("payload")
    if isinstance(payload, dict):
        return convert_keys_to_snake_case(payload)

    content = message.get("content", "")
    parsed = safe_json_loads(content) if isinstance(content, str) else None
    if not isinstance(parsed, dict):
        return None
    return convert_keys_to_snake_case(parsed)


def _restore_conversation_state(messages):
    """根据历史 assistant 消息恢复前端当前会话状态。"""
    if not isinstance(messages, list):
        return _default_conversation_state()

    for message in reversed(messages):
        if not isinstance(message, dict) or message.get("role") != "assistant":
            continue
        state = _extract_workflow_state(_extract_payload_from_message(message))
        if state:
            return state
    return _default_conversation_state()


def _reset_conversation_session():
    """重置当前对话，会话号和消息列表一起重建。"""
    st.session_state.session_id = _new_session_id()
    st.session_state.conversation_state = _default_conversation_state()
    st.session_state.messages = [_assistant_greeting_message()]


def _get_current_conversation_state(messages):
    """优先使用已缓存状态，必要时再从历史消息恢复状态。"""
    restored_state = _restore_conversation_state(messages)
    current_state = st.session_state.get("conversation_state")
    if not isinstance(current_state, dict):
        st.session_state.conversation_state = restored_state
        return restored_state

    if current_state == _default_conversation_state() and restored_state != _default_conversation_state():
        st.session_state.conversation_state = restored_state
        return restored_state

    return current_state


def _build_request_data(user_input, conversation_state, messages, session_id):
    """组装发给后端的请求体，并转换成对外 camelCase。"""
    request_data = {
        "session_id": session_id,
        "status_code": conversation_state.get("status_code", 100),
        "user_input": user_input,
        "history_input": messages,
        "primary_scene": conversation_state.get("primary_scene", ""),
        "secondary_scene": conversation_state.get("secondary_scene", ""),
        "third_scene": conversation_state.get("third_scene", ""),
        "intermediate_result": conversation_state.get("intermediate_result", {}),
        "questions": conversation_state.get("questions", []),
        "auth": {"province": "JS", "city": "ALL"},
    }
    return convert_keys_to_camel_case(request_data)


def _format_assistant_display(response):
    """把后端响应格式化成适合聊天框展示的文本。"""
    if not isinstance(response, dict):
        return str(response)

    analysis_result = response.get("analysis_result", "") or "处理完成"
    questions = response.get("questions", []) or []
    if not questions:
        return analysis_result

    question_lines = "\n".join(f"{idx}. {question}" for idx, question in enumerate(questions, start=1))
    return f"{analysis_result}\n\n{question_lines}"


def _render_message(message):
    """在 Streamlit 聊天区域渲染一条消息。"""
    container = st.chat_message(message["role"])
    container.write(message.get("display", message["content"]))

    payload = message.get("api_payload") or message.get("payload")
    if message.get("role") == "assistant" and isinstance(payload, dict):
        container.code(json.dumps(payload, ensure_ascii=False, indent=2), language="json")


def _build_assistant_message(response):
    """把后端响应包装成前端内部统一的 assistant 消息对象。"""
    if not isinstance(response, dict):
        text = str(response)
        return {"role": "assistant", "content": text, "display": text}, text, None

    internal_response = convert_keys_to_snake_case(response)
    content = json.dumps(internal_response, ensure_ascii=False)
    display = _format_assistant_display(internal_response)
    message = {
        "role": "assistant",
        "content": content,
        "display": display,
        "payload": internal_response,
        "api_payload": response,
    }

    workflow_state = _extract_workflow_state(internal_response)
    if workflow_state:
        message.update(workflow_state)

    return message, display, workflow_state


def _store_assistant_response(response):
    """保存 assistant 消息，并同步更新前端侧工作流状态。"""
    assistant_message, _, workflow_state = _build_assistant_message(response)
    st.session_state.messages.append(assistant_message)
    if workflow_state:
        st.session_state.conversation_state = workflow_state
    return assistant_message


def _initialize_page_state():
    """初始化页面级状态，比如时间和首次访问标记。"""
    if "date_time" not in st.session_state:
        st.session_state.date_time = _current_beijing_time()

    if "first_visit" not in st.session_state:
        st.session_state.first_visit = True
        st.balloons()
    else:
        st.session_state.first_visit = False


def _initialize_conversation_state():
    """初始化对话级状态，比如消息列表、session_id 和工作流状态。"""
    if "messages" not in st.session_state:
        st.session_state.messages = [_assistant_greeting_message()]

    if "session_id" not in st.session_state:
        st.session_state.session_id = _new_session_id()

    if "conversation_state" not in st.session_state:
        st.session_state.conversation_state = _restore_conversation_state(st.session_state.messages)


def _render_chat_history():
    """把当前 session 中的历史消息重新渲染到页面。"""
    for message in st.session_state.messages:
        _render_message(message)


def _handle_refresh():
    """处理侧边栏刷新按钮，重置当前对话。"""
    st.write(
        """
        <script>
        window.location.reload();
        </script>
        """,
        unsafe_allow_html=True
    )
    _reset_conversation_session()


def _submit_user_message(user_message):
    """处理一次用户提问：渲染输入、请求后端、保存并展示回复。"""
    _render_message({"role": "user", "content": user_message, "display": user_message})
    conversation_state = _get_current_conversation_state(st.session_state.messages)
    api_request_data = _build_request_data(
        user_message,
        conversation_state,
        st.session_state.messages,
        st.session_state.session_id,
    )

    ds = DataSource()
    response = ds.get_web_data(api_request_data)
    st.session_state.messages.append({"role": "user", "content": user_message, "display": user_message})
    assistant_message = _store_assistant_response(response)
    _render_message(assistant_message)

st.set_page_config(
    page_title="ChatApp",
    page_icon=" ",
    layout="wide",
)

_initialize_page_state()
_initialize_conversation_state()


# model = st.sidebar.selectbox('模型选择', ('ChatBI based on LLM',), key="model")
st.sidebar.selectbox('角色选择', ('流量分析产品数据分析师',), key="user")
st.sidebar.subheader("我可以帮你解决以下问题：")
background = (
    "我是一个流量分析领域数据分析助手，帮你分析数据~"
)
st.sidebar.markdown(background)
# 导航栏显示日期
st.sidebar.date_input("当前日期：", st.session_state.date_time.date())
st.title('ChatBI Analysis For 流量分析')
# 显示按钮，并在按钮点击时刷新页面
if st.sidebar.button("刷新"):
    _handle_refresh()

_render_chat_history()

start_time = time.time()
user_message = st.chat_input('请输入')
if user_message:
    _submit_user_message(user_message)

log.info('前端页面交互耗时:%ss', time.time() - start_time)
