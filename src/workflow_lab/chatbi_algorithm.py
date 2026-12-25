"""V1 analysis. Only the explicit synthetic transport runs in this public lab."""

import logging
import os
from collections.abc import Callable, Sequence
from secrets import compare_digest

from flask import Flask, g, request

from workflow_lab.chatbi_protocol import (
    DIRECT,
    FLOW,
    Binding,
    Data,
    envelope,
    local_binding,
    read_input,
    result_for,
    service,
    valid_result,
)
from workflow_lab.chatbi_scenario import ScenarioEngine, _blank_response
from workflow_lab.chatbi_v3 import V3Engine, _envelope

Model = Callable[[str], tuple[int, Data]]


def candidate(text: str) -> Data | None:
    match = DIRECT.fullmatch(text)
    return result_for(*match.groups()) if match else None


def synthetic(text: str) -> tuple[int, Data]:
    match = DIRECT.fullmatch(text) or FLOW.fullmatch(text)
    return (200, result_for(*match.groups())) if match else (400, {})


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
    instance: Binding,
    table: Sequence[Binding],
    models: Sequence[Model],
    *,
    scenario: ScenarioEngine | None = None,
    v3: V3Engine | None = None,
) -> Flask:
    app = service(__name__)

    @app.before_request
    def authenticate() -> tuple[Data, int] | None:
        supplied = request.headers.get("Authorization", "").encode()
        matches = [
            b
            for b in table
            if b.token.strip()
            and compare_digest(supplied, ("Bearer " + b.token).encode())
        ]
        if matches != [instance]:
            if v3 is not None:
                return _envelope(v3.blank(403), v3.submit_calls), 401
            return envelope(403), 401
        g.binding = matches[0]
        return None

    @app.post("/algorithm/analyze")
    def analyze() -> tuple[Data, int]:
        try:
            body = read_input(internal=True)
        except (ValueError, TypeError):
            if v3 is not None:
                return _envelope(v3.blank(400), v3.submit_calls), 200
            return envelope(400), 200
        text = body["userInput"]
        if v3 is not None:
            if not v3.allows(text, g.binding, v3.directives):
                return _envelope(v3.blank(403), v3.submit_calls), 200
            if not models:
                return _envelope(v3.blank(500, state="not_called"), v3.submit_calls), 200
            return v3.analyze(text, g.binding, models), 200
        if scenario is not None:
            if not scenario.allows(text, g.binding, scenario.directives):
                return _blank_response(403), 200
            if not models:
                return _blank_response(500), 200
            return scenario.analyze(text, g.binding, models), 200
        if not g.binding.allows(text):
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
