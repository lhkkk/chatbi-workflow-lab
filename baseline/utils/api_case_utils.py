# -*- coding: utf-8 -*-

import re
from typing import Any


_FIRST_CAP_RE = re.compile(r"(.)([A-Z][a-z]+)")
_ALL_CAP_RE = re.compile(r"([a-z0-9])([A-Z])")


def snake_to_camel_key(key: Any) -> Any:
    if not isinstance(key, str) or "_" not in key:
        return key

    parts = key.split("_")
    if not parts:
        return key

    head = parts[0]
    tail = "".join(part[:1].upper() + part[1:] for part in parts[1:] if part)
    return head + tail


def camel_to_snake_key(key: Any) -> Any:
    if not isinstance(key, str):
        return key

    converted = _FIRST_CAP_RE.sub(r"\1_\2", key)
    converted = _ALL_CAP_RE.sub(r"\1_\2", converted)
    return converted.lower()


def convert_keys_to_camel_case(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            snake_to_camel_key(key): convert_keys_to_camel_case(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [convert_keys_to_camel_case(item) for item in value]

    if isinstance(value, tuple):
        return tuple(convert_keys_to_camel_case(item) for item in value)

    return value


def convert_keys_to_snake_case(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            camel_to_snake_key(key): convert_keys_to_snake_case(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [convert_keys_to_snake_case(item) for item in value]

    if isinstance(value, tuple):
        return tuple(convert_keys_to_snake_case(item) for item in value)

    return value
