"""Single-turn compatibility boundary. No history store or downstream actions."""

import logging
from collections.abc import Callable
from http.client import HTTPException

from flask import Flask, request

from workflow_lab.chatbi_http import analyze
from workflow_lab.chatbi_protocol import (
    DEGRADED,
    FAILURES,
    Binding,
    Data,
    envelope,
    local_binding,
    read_input,
    service,
    valid_result,
)
from workflow_lab.chatbi_scenario import ScenarioEngine, _blank_response
from workflow_lab.chatbi_v3 import V3Engine, _envelope

Sender = Callable[[Data, str], tuple[int, Data]]


def adapt(binding: Binding, body: Data, reply: Data) -> Data:
    for key in ("sessionId", "requestId"):
        if body[key] != reply[key]:
            raise ValueError
    code, state, failure = (
        reply["statusCode"],
        reply["modelStatus"],
        reply["modelError"],
    )
    if state not in ("failed", "succeeded", "not_called") or (
        failure not in FAILURES if state == "failed" else failure is not None
    ):
        raise ValueError
    if code in (400, 403, 500):
        expected = envelope(code, state, failure)
        if expected != reply:
            raise ValueError
        return expected
    if code == 202:
        if state not in ("not_called", "succeeded") or failure is not None:
            raise ValueError
        clarification = reply.get("clarification")
        if (
            not isinstance(clarification, dict)
            or set(clarification)
            != {"needed", "question", "missingSlots", "preservedSlots"}
            or clarification["needed"] is not True
            or not isinstance(clarification["question"], str)
            or not clarification["question"]
            or not isinstance(clarification["missingSlots"], list)
            or not all(
                isinstance(slot, str) and slot for slot in clarification["missingSlots"]
            )
            or not isinstance(clarification["preservedSlots"], dict)
            or not all(
                isinstance(key, str) and isinstance(value, str)
                for key, value in clarification["preservedSlots"].items()
            )
        ):
            raise ValueError
        expected = envelope(202, state, failure, clarification=clarification)
        for slots in (
            clarification["preservedSlots"],
            expected["intermediateResult"]["attributes"],
        ):
            if any(
                slots[k] not in binding.endpoints
                for k in ("本端", "对端")
                if k in slots
            ):
                return envelope(403, state, failure)
        if reply != expected:
            raise ValueError
        return expected
    items = reply["results"]
    if code != 203 or state == "not_called" or not isinstance(items, list) or not items:
        raise ValueError
    for item in items:
        if not binding.permits(item):
            return envelope(403, state, failure)
        if not valid_result(item):
            raise ValueError
    expected = envelope(203, state, failure, items[0])
    expected["results"] = items
    expected["questions"] = [
        (DEGRADED + "：" if failure else "") + item["standardQuestion"]
        for item in items
    ]
    if reply != expected:
        raise ValueError
    if len(items) > 1 and request.headers.get("X-ChatBI-Results") != "list":
        return envelope(
            400,
            state,
            failure,
            problem=("MULTI_RESULT_UNSUPPORTED", "请使用支持多结果的客户端"),
        )
    return expected


def orchestrator(
    binding: Binding,
    send: Sender = analyze,
    *,
    disabled: bool = True,
    scenario: ScenarioEngine | None = None,
    v3: V3Engine | None = None,
) -> Flask:

    app = service(__name__)

    @app.get("/task/health")
    def health() -> Data:
        return {"llmDisabled": disabled}

    @app.post("/task/process")
    def process() -> tuple[Data, int]:
        try:
            body = read_input(internal=False)
        except (ValueError, TypeError):
            if v3 is not None:
                return _envelope(v3.blank(400), v3.submit_calls), 200
            return (_blank_response(400) if scenario else envelope(400)), 200
        if v3 is not None:
            if not v3.allows(body["userInput"], binding, v3.directives):
                return _envelope(v3.blank(403), v3.submit_calls), 200
            try:
                http, reply = send(body, binding.token)
                if http == 401:
                    return _envelope(v3.blank(403), v3.submit_calls), 200
                if http != 200:
                    return _envelope(v3.blank(500, state=None), v3.submit_calls), 502
                return v3.adapt(binding, body, reply), 200
            except (TimeoutError, OSError, HTTPException):
                return _envelope(v3.blank(500, state=None), v3.submit_calls), 504
            except (KeyError, ValueError, TypeError, IndexError, AttributeError):
                return _envelope(v3.blank(500, state=None), v3.submit_calls), 502
        if scenario is not None:
            if not scenario.allows(body["userInput"], binding, scenario.directives):
                return _blank_response(403), 200
        elif not binding.allows(body["userInput"]):
            return envelope(403), 200
        try:
            http, reply = send(body, binding.token)
            if http == 401:
                return (_blank_response(403) if scenario else envelope(403)), 200
            if http != 200:
                return (_blank_response(500, state=None) if scenario else envelope(500, None)), 502
            return (scenario.adapt(binding, body, reply) if scenario else adapt(binding, body, reply)), 200
        except (TimeoutError, OSError, HTTPException):
            return envelope(500, None), 504
        except (KeyError, ValueError, TypeError, IndexError, AttributeError):
            return envelope(500, None), 502

    return app


if __name__ == "__main__":
    logging.getLogger("werkzeug").disabled = True
    orchestrator(local_binding()).run(host="127.0.0.1", port=8001)
