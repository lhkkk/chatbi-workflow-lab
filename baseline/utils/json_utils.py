# -*- coding: utf-8 -*-

import ast
import json
from typing import Any, Optional


def safe_json_loads(text: str) -> Optional[Any]:
    """安全地解析结构化字符串，兼容 JSON 和 Python 字面量。"""
    if not text:
        return None

    t = text.strip()
    if not t:
        return None

    try:
        return json.loads(t)
    except Exception:
        pass

    if "{" not in t and "[" not in t:
        return None

    start_candidates = [idx for idx in (t.find("{"), t.find("[")) if idx != -1]
    if not start_candidates:
        return None

    start = min(start_candidates)
    balance = 0
    open_char = t[start]
    close_char = "}" if open_char == "{" else "]"

    for i in range(start, len(t)):
        ch = t[i]
        if ch == open_char:
            balance += 1
        elif ch == close_char:
            balance -= 1
            if balance == 0:
                cand = t[start:i + 1]
                try:
                    return json.loads(cand)
                except Exception:
                    try:
                        return ast.literal_eval(cand)
                    except Exception:
                        break

    try:
        return ast.literal_eval(t)
    except Exception:
        return None
