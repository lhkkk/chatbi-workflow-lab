"""V1 analysis. Only the explicit synthetic transport runs in this public lab."""

import logging
import os
from collections.abc import Callable, Sequence
from secrets import compare_digest

from flask import Flask, request

from workflow_lab.chatbi_protocol import (
    DIRECT,
    FLOW,
    STANDARD,
    Binding,
    Data,
    envelope,
    local_binding,
    read_input,
    service,
)

Model = Callable[[str], tuple[int, Data]]


def result_for(time: str, source: str, target: str) -> Data:
    return {
        "standardQuestion": f"查询{time}从{source}流向{target}的流出流量",
        "physicalFlow": {"from": source, "to": target},
        "view": {
            "local": source,
            "remote": target,
            "direction": "outflow",
            "localType": None,
            "remoteType": None,
        },
        "scenario": {"level1": None, "level2": None, "level3": None},
        "attributes": {
            "时间": time,
            "本端": source,
            "对端": target,
            "流向": "流出",
            "数据类型": "流量",
        },
    }


def candidate(text: str) -> Data | None:
    match = DIRECT.fullmatch(text)
    return result_for(*match.groups()) if match else None


def synthetic(text: str) -> tuple[int, Data]:
    match = DIRECT.fullmatch(text) or FLOW.fullmatch(text)
    return (200, result_for(*match.groups())) if match else (400, {})


def valid_result(item: Data) -> bool:
    # Only known synthetic fields may cross the service boundary.
    try:
        match = STANDARD.fullmatch(item["standardQuestion"])
        if not match:
            return False
        expected = result_for(match[1], match[2], match[3])
        attrs = item["attributes"]
        if attrs["时间"] not in ("昨天", "今天", "前天"):
            return False
        expected["attributes"]["时间"] = attrs["时间"]
        return item == expected
    except (KeyError, TypeError):
        return False


def run_models(text: str, models: Sequence[Model]) -> tuple[Data | None, str | None]:
    result = None
    for call in models:
        try:
            code, item = call(text)
            if code == 401:
                return None, "auth_failed"
            if 500 <= code < 600:
                return None, "upstream_5xx"
            if code != 200 or not valid_result(item):
                return None, "unavailable"
            result = item
        except TimeoutError:
            return None, "timeout"
        except Exception:  # noqa: BLE001 - isolate arbitrary model SDK failures
            return None, "unavailable"
    return result, None


def algorithm(
    instance: Binding, table: Sequence[Binding], models: Sequence[Model]
) -> Flask:
    app = service(__name__)

    @app.post("/algorithm/analyze")
    def analyze() -> tuple[Data, int]:
        try:
            body = read_input(internal=True)
        except (ValueError, TypeError):
            return envelope(400), 200
        supplied = request.headers.get("Authorization", "").encode()
        matches = [
            b
            for b in table
            if b.token.strip()
            and compare_digest(supplied, ("Bearer " + b.token).encode())
        ]
        if matches != [instance]:
            return envelope(403), 401
        text = body["userInput"]
        if not matches[0].allows(text):
            return envelope(403), 200
        if not models:
            return envelope(500), 200
        result, failure = run_models(text, models)
        state = "failed" if failure else "succeeded"
        if failure:
            result = candidate(text)
        if not result:
            return envelope(500, state, failure), 200
        if not instance.permits(result):
            return envelope(403, state, failure), 200
        return envelope(203, state, failure, result), 200

    return app


if __name__ == "__main__":
    binding = local_binding()
    logging.getLogger("werkzeug").disabled = True
    algorithm(
        binding, [binding], [synthetic] if os.getenv("CHATBI_SIMULATE") == "1" else []
    ).run(host="127.0.0.1", port=8002)
