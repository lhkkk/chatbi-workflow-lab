# -*- coding: utf-8 -*-
"""统一管理 Qwen 和 SiliconFlow 两类模型接入。"""

import os
from functools import lru_cache
from typing import Any, Dict, List, Optional

from openai import OpenAI
from config import CommonConfig

try:
    from langchain_community.chat_models import ChatTongyi
except ImportError:
    ChatTongyi = None

try:
    from langchain_classic.chains import LLMChain
except ImportError:
    from langchain.chains import LLMChain

try:
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
except ImportError:
    from langchain.schema import AIMessage, HumanMessage, SystemMessage


log = CommonConfig.log

ROLE_TO_MESSAGE = {
    "assistant": AIMessage,
    "system": SystemMessage,
    "user": HumanMessage,
}


def _normalize_content(content: Any) -> str:
    """把字符串或分段 content 统一转换为纯文本。"""
    if isinstance(content, str):
        return content

    if isinstance(content, list):
        fragments = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text") or item.get("content") or ""
                if text:
                    fragments.append(str(text))
            elif item:
                fragments.append(str(item))
        return "\n".join(fragment for fragment in fragments if fragment).strip()

    return str(content or "").strip()


def _to_langchain_messages(messages: List[Dict[str, Any]]):
    """把 OpenAI 风格 messages 转成 LangChain message 对象。"""
    normalized_messages = []
    for item in messages or []:
        if not isinstance(item, dict):
            continue

        role = str(item.get("role") or "user").lower()
        message_cls = ROLE_TO_MESSAGE.get(role, HumanMessage)
        content = _normalize_content(item.get("content"))
        if content:
            normalized_messages.append(message_cls(content=content))
    return normalized_messages


def build_qwen_chat_model(
    api_key: Optional[str] = None,
    model_name: Optional[str] = None,
    temperature: float = 0,
):
    """创建统一的 Qwen ChatTongyi 实例。"""
    if not CommonConfig.LLM_ENABLED or not (api_key or CommonConfig.QWEN_API_KEY):
        raise RuntimeError("CHATBI_DISABLE_LLM 已启用，跳过外部模型调用。")
    if ChatTongyi is None:
        raise ImportError("当前环境缺少 ChatTongyi 依赖，无法调用 qwen-max。")

    resolved_api_key = api_key or CommonConfig.QWEN_API_KEY
    resolved_model_name = model_name or CommonConfig.QWEN_MODEL
    return ChatTongyi(
        temperature=temperature,
        model_name=resolved_model_name,
        dashscope_api_key=resolved_api_key,
    )


def build_qwen_chain(
    prompt,
    api_key: Optional[str] = None,
    model_name: Optional[str] = None,
    temperature: float = 0,
) -> LLMChain:
    """基于统一的 Qwen 配置构建 LangChain 链。"""
    llm = build_qwen_chat_model(api_key=api_key, model_name=model_name, temperature=temperature)
    return LLMChain(llm=llm, prompt=prompt)


@lru_cache(maxsize=1024)
def _invoke_qwen_cached(
    message_items,
    model_name: Optional[str],
    api_key: Optional[str],
    temperature: float,
) -> str:
    llm = build_qwen_chat_model(
        api_key=api_key,
        model_name=model_name,
        temperature=temperature,
    )
    normalized_messages = _to_langchain_messages(
        [{"role": role, "content": content} for role, content in message_items]
    )
    result = llm.invoke(normalized_messages)
    return getattr(result, "content", str(result))


def chat_with_qwen(
    messages: List[Dict[str, Any]],
    use_stream: bool = False,
    model_name: Optional[str] = None,
    api_key: Optional[str] = None,
    temperature: float = 0,
) -> str:
    """使用 Qwen 统一完成简单对话请求。"""
    message_items = tuple(
        (
            str(item.get("role") or "user").lower(),
            _normalize_content(item.get("content")),
        )
        for item in messages or []
        if isinstance(item, dict) and _normalize_content(item.get("content"))
    )
    normalized_messages = _to_langchain_messages(
        [{"role": role, "content": content} for role, content in message_items]
    )
    if not normalized_messages:
        return ""

    if not use_stream and temperature == 0:
        return _invoke_qwen_cached(message_items, model_name, api_key, temperature)

    llm = build_qwen_chat_model(api_key=api_key, model_name=model_name, temperature=temperature)
    if use_stream:
        chunks = []
        for chunk in llm.stream(normalized_messages):
            content = getattr(chunk, "content", "")
            if content:
                chunks.append(str(content))
        return "".join(chunks)

    result = llm.invoke(normalized_messages)
    return getattr(result, "content", str(result))


def build_siliconflow_client(
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
) -> OpenAI:
    """创建 SiliconFlow 的 OpenAI 兼容客户端。"""
    if not CommonConfig.LLM_ENABLED or not (api_key or CommonConfig.SILICONFLOW_API_KEY):
        raise RuntimeError("SiliconFlow disabled or key missing")
    resolved_api_key = api_key or CommonConfig.SILICONFLOW_API_KEY
    resolved_base_url = base_url or CommonConfig.SILICONFLOW_URL
    return OpenAI(api_key=resolved_api_key, base_url=resolved_base_url)


def chat_with_siliconflow(
    messages: List[Dict[str, Any]],
    use_stream: bool = False,
    model_name: Optional[str] = None,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
) -> str:
    """保留 SiliconFlow 接入能力，供需要时切换使用。"""
    client = build_siliconflow_client(api_key=api_key, base_url=base_url)
    response = client.chat.completions.create(
        model=model_name or CommonConfig.SILICONFLOW_MODEL,
        messages=messages,
        stream=use_stream,
    )
    if not use_stream:
        return response.choices[0].message.content

    chunks = []
    for chunk in response:
        delta = getattr(chunk.choices[0], "delta", None)
        content = getattr(delta, "content", "")
        if content:
            chunks.append(str(content))
    return "".join(chunks)
