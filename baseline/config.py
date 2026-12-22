"""Local-only settings. Never store provider credentials in the repository."""

import logging
import os


class CommonConfig:
    log = logging.getLogger("chatbi")
    log.addHandler(logging.NullHandler())
    log.propagate = False
    FULL_LOG_FLAG = False
    BACKEND_HOST = ALGO_HOST = "127.0.0.1"
    BACKEND_PORT = 8001
    ALGO_PORT = 8002
    BACKEND_URL = "http://127.0.0.1:8001"
    LLM_ENABLED = (
        os.getenv("CHATBI_ENABLE_LLM") == "1"
        and os.getenv("CHATBI_DISABLE_LLM", "").lower() not in {"1", "true", "yes"}
    )
    QWEN_MODEL = os.getenv("QWEN_MODEL", "qwen-max")
    QWEN_API_KEY = os.getenv("QWEN_API_KEY", "") if LLM_ENABLED else ""
    SILICONFLOW_URL = "https://api.siliconflow.cn/v1"
    SILICONFLOW_MODEL = os.getenv("SILICONFLOW_MODEL", "Qwen/Qwen2.5-72B-Instruct")
    SILICONFLOW_API_KEY = os.getenv("SILICONFLOW_API_KEY", "") if LLM_ENABLED else ""
