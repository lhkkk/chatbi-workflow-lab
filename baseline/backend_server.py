# -*- coding: utf-8 -*-

import os
import threading
import time
import re
from copy import deepcopy

from flask import Flask, request

from config import CommonConfig
from core.session_manager.context_builder import ContextBuilder
from data_source.data_source import DataSource
from service.permission_service import build_permission_denied_response, check_permission
from utils.api_case_utils import convert_keys_to_camel_case, convert_keys_to_snake_case
from utils.json_utils import safe_json_loads


log = CommonConfig.log
app = Flask(__name__)

SESSION_LOCK = threading.Lock()
SESSION_STATE_BY_ID = {}
WORKFLOW_STATE_DEFAULTS = {
    'status_code': 100,
    'primary_scene': '',
    'secondary_scene': '',
    'third_scene': '',
    'intermediate_result': {},
    'questions': [],
}
DEFAULT_SESSION_STATE = {
    **WORKFLOW_STATE_DEFAULTS,
    'is_new_task': False,
}
CONTINUATION_STATUS_CODES = {200, 201, 202, 203, 204, 205}


def _looks_like_system_prompt_echo(text):
    """识别前端误把系统补问文案回灌为用户输入的情况。"""
    compact = re.sub(r"\s+", "", text or "")
    if not compact:
        return False
    prompt_starts = (
        "麻烦补充下",
        "请补充",
        "请输入",
        "需要补充",
        "请确认当前属性",
    )
    prompt_markers = (
        "对端信息",
        "本端信息",
        "时间范围",
        "具体月份",
        "具体年份",
        "属性和最终问题",
    )
    return compact.startswith(prompt_starts) and any(marker in compact for marker in prompt_markers)


def _build_prompt_echo_response(session_id):
    return {
        "session_id": session_id,
        "status_code": 400,
        "analysis_result": "检测到输入内容像系统补问提示，请直接输入原始查询问题或补充具体值。",
        "primary_scene": "",
        "secondary_scene": "",
        "third_scene": "",
        "intermediate_result": {},
        "is_new_task": True,
        "questions": [],
    }


def _copy_session_state(state=None):
    """复制一份完整的 session 状态，避免原地修改共享对象。"""
    merged = deepcopy(DEFAULT_SESSION_STATE)
    if isinstance(state, dict):
        for key in DEFAULT_SESSION_STATE:
            value = state.get(key)
            if value is not None:
                merged[key] = deepcopy(value)
    return merged


def _is_missing_state_value(value):
    """判断某个状态字段是否可以视为“缺失”。"""
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (dict, list, tuple, set)):
        return len(value) == 0
    return False


def _normalize_history(history):
    """清洗前端传来的历史消息，只保留可用字段。"""
    if not isinstance(history, list):
        return []

    normalized = []
    for item in history:
        if not isinstance(item, dict):
            continue
        role = item.get('role')
        content = item.get('content', '')
        if role not in {'user', 'assistant', 'system'} or not isinstance(content, str):
            continue
        normalized_item = {'role': role, 'content': content}
        for key in DEFAULT_SESSION_STATE:
            if key in item:
                normalized_item[key] = deepcopy(item[key])
        if 'payload' in item and isinstance(item['payload'], dict):
            normalized_item['payload'] = deepcopy(item['payload'])
        normalized.append(normalized_item)
    return normalized


def _normalize_request_payload(payload):
    """把外部请求体统一转换成内部 snake_case 结构。"""
    if not isinstance(payload, dict):
        return {}
    return convert_keys_to_snake_case(payload)


def _extract_request_context(raw_req_data):
    """从原始请求里提取 session、输入文本和标准化历史记录。"""
    req_data = _normalize_request_payload(raw_req_data)
    session_id = req_data.get('session_id', 'default-session')
    user_input = req_data.get('user_input', '')
    history_chat = _normalize_history(req_data.get('history_input', req_data.get('history_chat', [])))
    return req_data, session_id, user_input, history_chat


def _extract_state_from_history(history_chat):
    """从历史 assistant 消息里恢复最近一次结构化工作流状态。"""
    for item in reversed(history_chat):
        if not isinstance(item, dict) or item.get('role') != 'assistant':
            continue

        payload = item.get('payload')
        if not isinstance(payload, dict):
            payload = safe_json_loads(item.get('content', ''))
        if not isinstance(payload, dict):
            payload = {}
        else:
            payload = convert_keys_to_snake_case(payload)

        extracted = {}
        for key in DEFAULT_SESSION_STATE:
            value = item.get(key, payload.get(key))
            if key == 'status_code':
                if isinstance(value, int):
                    extracted[key] = value
            elif not _is_missing_state_value(value):
                extracted[key] = deepcopy(value)

        if extracted:
            return extracted
    return {}


def _get_session_state(session_id):
    """读取当前会话缓存中的状态快照。"""
    with SESSION_LOCK:
        return _copy_session_state(SESSION_STATE_BY_ID.get(session_id))


def _update_session_state(session_id, result):
    """把算法返回里的关键状态写回会话缓存。"""
    session_payload = {
        key: deepcopy(result.get(key))
        for key in DEFAULT_SESSION_STATE
        if key in result
    }
    with SESSION_LOCK:
        SESSION_STATE_BY_ID[session_id] = _copy_session_state(session_payload)


def _resolve_state_value(field_name, explicit_value, session_state, history_state, default_value):
    """按 request -> session -> history -> default 的优先级恢复单个字段。"""
    if field_name == 'status_code':
        if isinstance(explicit_value, int):
            return explicit_value, 'request'
        session_value = session_state.get(field_name)
        if isinstance(session_value, int):
            return session_value, 'session'
        history_value = history_state.get(field_name)
        if isinstance(history_value, int):
            return history_value, 'history'
        return default_value, 'default'

    if not _is_missing_state_value(explicit_value):
        return deepcopy(explicit_value), 'request'

    session_value = session_state.get(field_name)
    if not _is_missing_state_value(session_value):
        return deepcopy(session_value), 'session'

    history_value = history_state.get(field_name)
    if not _is_missing_state_value(history_value):
        return deepcopy(history_value), 'history'

    return deepcopy(default_value), 'default'


def _resolve_workflow_state(req_data, session_state, history_state):
    """一次性恢复本轮请求需要的完整工作流状态。"""
    workflow_state = {}
    state_sources = {}
    for field_name, default_value in WORKFLOW_STATE_DEFAULTS.items():
        value, source = _resolve_state_value(
            field_name,
            req_data.get(field_name),
            session_state,
            history_state,
            default_value,
        )
        workflow_state[field_name] = value
        state_sources[field_name] = source
    return workflow_state, state_sources


def _log_state_sources(state_sources):
    """记录每个工作流字段最终是从哪里恢复出来的。"""
    log.info(
        '状态恢复来源：status_code=%s, primary_scene=%s, secondary_scene=%s, '
        'third_scene=%s, intermediate_result=%s, questions=%s',
        state_sources.get('status_code'),
        state_sources.get('primary_scene'),
        state_sources.get('secondary_scene'),
        state_sources.get('third_scene'),
        state_sources.get('intermediate_result'),
        state_sources.get('questions'),
    )


def _clear_workflow_context(status_code=100):
    """清空场景和补参上下文，只保留新的状态码。"""
    cleared = deepcopy(WORKFLOW_STATE_DEFAULTS)
    cleared['status_code'] = status_code
    return cleared


def _should_reset_workflow_state(status_code):
    """判断当前状态是否应该强制重置上下文。"""
    return status_code in {100, 101}


def _has_structured_intermediate(intermediate_result):
    """判断中间结果里是否还保留了可用于续接的结构化信息。"""
    if not isinstance(intermediate_result, dict):
        return False
    return bool(
        intermediate_result.get('attributes') or
        intermediate_result.get('missing_attributes') or
        intermediate_result.get('keywords')
    )


def _has_sufficient_context(status_code, primary_scene, secondary_scene, intermediate_result, questions):
    """按状态码校验当前上下文是否足以安全续接。"""
    if status_code not in CONTINUATION_STATUS_CODES:
        return True

    if status_code in {200, 201}:
        return bool(primary_scene)

    if status_code == 202:
        return bool(primary_scene and secondary_scene and _has_structured_intermediate(intermediate_result))

    if status_code == 203:
        return bool(primary_scene and secondary_scene and questions)

    if status_code == 204:
        return bool(primary_scene and secondary_scene and (_has_structured_intermediate(intermediate_result) or questions))

    if status_code == 205:
        return bool(primary_scene and secondary_scene)

    return False


def _has_sufficient_workflow_state(workflow_state):
    """包装后的上下文完整性检查入口。"""
    return _has_sufficient_context(
        workflow_state['status_code'],
        workflow_state['primary_scene'],
        workflow_state['secondary_scene'],
        workflow_state['intermediate_result'],
        workflow_state['questions'],
    )


def _build_algorithm_request(session_id, user_input, history, workflow_state, auth):
    """组装发给算法服务的标准请求体。"""
    request_data = {
        "session_id": session_id,
        "status_code": workflow_state['status_code'],
        "user_input": user_input,
        "history_input": history,
        "auth": auth,
        "primary_scene": workflow_state['primary_scene'],
        "secondary_scene": workflow_state['secondary_scene'],
        "third_scene": workflow_state['third_scene'],
        "intermediate_result": workflow_state['intermediate_result'],
        "questions": workflow_state['questions'],
        "time": "",
    }
    return convert_keys_to_camel_case(request_data)


def _should_persist_session(result):
    """判断这次算法结果是否值得写回 session。"""
    return isinstance(result, dict) and result.get('status_code') not in {400, 403, 500}


def _is_terminal_error_result(result):
    return isinstance(result, dict) and result.get('status_code') in {400, 403, 500}


def _looks_like_full_query(text):
    compact = str(text or "").strip()
    if len(compact) < 8:
        return False
    return any(keyword in compact for keyword in ["查询", "统计", "分析"]) and any(
        keyword in compact.lower()
        for keyword in ["流量", "流速", "结算", "ip", "客户", "账号", "idc", "man"]
    )


def _normalize_algorithm_result(result):
    """兜底规范化算法返回，避免后端直接拿到非法结构。"""
    if isinstance(result, dict):
        return convert_keys_to_snake_case(result)

    return {
        'status_code': 500,
        'analysis_result': '算法返回结果格式异常',
        'error_message': str(result),
        'success': False,
    }


@app.route("/task/health", methods=["GET"])
def task_health():
    """暴露本地验收所需的离线状态，不返回配置或密钥。"""
    llm_disabled = os.getenv("CHATBI_DISABLE_LLM", "").strip().lower() in {"1", "true", "yes"}
    return {"llmDisabled": llm_disabled}


@app.route("/task/process",methods=["POST"])
def analyze():
    """后端 mock 入口，负责续接上下文并转调算法服务。"""
    start_time = time.time()
    raw_req_data = request.json or {}
    log.info('请求体：{}'.format(raw_req_data))
    req_data, session_id, user_input, history_chat = _extract_request_context(raw_req_data)
    auth = req_data.get("auth") or {"province": "ALL", "city": "ALL"}
    session_state = _get_session_state(session_id)
    history_state = _extract_state_from_history(history_chat)

    if _looks_like_system_prompt_echo(user_input):
        log.warning("检测到系统补问文案被作为用户输入提交：%s", user_input)
        _update_session_state(session_id, _clear_workflow_context(status_code=100))
        return convert_keys_to_camel_case(_build_prompt_echo_response(session_id))

    workflow_state, state_sources = _resolve_workflow_state(req_data, session_state, history_state)
    _log_state_sources(state_sources)

    if _should_reset_workflow_state(workflow_state['status_code']):
        workflow_state = _clear_workflow_context(status_code=workflow_state['status_code'])

    if workflow_state['status_code'] in CONTINUATION_STATUS_CODES and not _has_sufficient_workflow_state(workflow_state):
        log.warning(
            '检测到历史上下文不完整，无法安全续接 status_code=%s，降级为新会话重跑',
            workflow_state['status_code'],
        )
        workflow_state = _clear_workflow_context(status_code=100)

    request_attributes = {}
    if isinstance(workflow_state.get('intermediate_result'), dict):
        request_attributes = workflow_state['intermediate_result'].get('attributes') or {}
    skip_request_permission_check = (
        workflow_state['status_code'] in CONTINUATION_STATUS_CODES
        and _looks_like_full_query(user_input)
    )
    if not skip_request_permission_check:
        permission_result = check_permission(auth, user_input, request_attributes)
        if not permission_result.get("allowed", True):
            log.warning('权限校验失败：%s', permission_result)
            result = build_permission_denied_response(session_id, permission_result["analysis_result"])
            _update_session_state(session_id, _clear_workflow_context(status_code=100))
            return convert_keys_to_camel_case(result)

    context_builder = ContextBuilder()
    algorithm_history = [] if workflow_state['status_code'] in {100, 101} else history_chat
    history = context_builder.build_context(user_input, algorithm_history)
    request_data = _build_algorithm_request(session_id, user_input, history, workflow_state, auth)
    ds = DataSource()
    result = _normalize_algorithm_result(ds.get_data_analyze(request_data))
    log.info('算法返回值：{}'.format(result))
    end_time = time.time()
    log.info('后端处理用户问题耗时:{:.2f}s'.format(end_time-start_time))

    if _should_persist_session(result):
        _update_session_state(session_id, result)
    elif _is_terminal_error_result(result):
        _update_session_state(session_id, _clear_workflow_context(status_code=100))

    return convert_keys_to_camel_case(result)


if __name__ == '__main__':
    app.run(debug=False, host=CommonConfig.BACKEND_HOST, port=CommonConfig.BACKEND_PORT)
