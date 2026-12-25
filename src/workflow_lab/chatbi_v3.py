"""V3 two-layer Flask adapter: deterministic attributes and permission-perspective.

Injected only when a caller opts into V3; V1/V2 service paths stay untouched.
Test-control-plane stub directives never become part of the HTTP request body.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from flask import g, request

from workflow_lab.chatbi_attributes import apply_perspective, extract
from workflow_lab.chatbi_protocol import DEGRADED, ERRORS, FAILURES, Binding, Data

Model = Callable[[str], tuple[int, Data]]

HTTP_KEYS = frozenset({"sessionId", "statusCode", "userInput", "auth"})
DIRECTIVE_KEYS = frozenset(
    {
        "binding_endpoints",
        "query_approved",
        "endpoint_types",
        "injected_endpoint_swap",
        "injected_model_event",
        "injected_scenario",
    }
)
RESULT_KEYS = frozenset(
    {"standardQuestion", "physicalFlow", "view", "scenario", "attributes"}
)
EMPTY_CLARIFICATION: Data = {
    "needed": False,
    "question": None,
    "missingSlots": [],
    "preservedSlots": {},
}


@dataclass(frozen=True)
class V3Directives:
    binding_endpoints: tuple[str, ...] = ()
    query_approved: bool = False
    endpoint_types: dict[str, str] = field(default_factory=dict)
    injected_endpoint_swap: tuple[str, ...] = ()
    injected_model_event: int | str | None = None
    injected_scenario: dict[str, Any] | None = None


def parse_v3_directives(payload: Data) -> tuple[Data, V3Directives]:
    """Split real HTTP payload from test-control-plane stub directives."""
    body = {k: v for k, v in payload.items() if k in HTTP_KEYS}
    values = {k: v for k, v in payload.items() if k in DIRECTIVE_KEYS}
    if len(body) + len(values) != len(payload):
        raise ValueError("未识别的输入字段")
    return body, V3Directives(
        binding_endpoints=tuple(values.get("binding_endpoints") or ()),
        query_approved=bool(values.get("query_approved", False)),
        endpoint_types=dict(values.get("endpoint_types") or {}),
        injected_endpoint_swap=tuple(values.get("injected_endpoint_swap") or ()),
        injected_model_event=values.get("injected_model_event"),
        injected_scenario=values.get("injected_scenario"),
    )


def _envelope(core: Data, submit_calls: int = 0) -> Data:
    """Complete the protocol envelope while preserving V3 core fields verbatim."""
    items = core["results"]
    code = core["statusCode"]
    failure = core["modelError"]
    clarification = core.get("clarification") or dict(EMPTY_CLARIFICATION)
    if code in (400, 403, 500) or clarification["needed"]:
        message = (
            clarification["question"]
            if clarification["needed"]
            else (core["error"] or {}).get("message", "")
        )
        questions: list[str] = []
        analysis_result = message
    else:
        questions = [
            (DEGRADED + "：" if failure else "") + item["standardQuestion"]
            for item in items
        ]
        analysis_result = DEGRADED if failure else (questions[0] if questions else "")
    scenario = (
        items[0]["scenario"]
        if items
        else {"level1": None, "level2": None, "level3": None}
    )
    return {
        "sessionId": g.session,
        "requestId": g.rid,
        "statusCode": code,
        "analysisResult": analysis_result,
        "primaryScene": scenario["level1"],
        "secondaryScene": scenario["level2"],
        "thirdScene": scenario["level3"],
        "thirdSceneConfidence": None,
        "isNewTask": code == 203 and core["modelStatus"] in ("succeeded", "failed"),
        "intermediateResult": {
            "attributes": dict(core["intermediateResult_attributes"]),
            "missingAttributes": [],
            "keywords": [],
        },
        "questions": questions,
        "resultType": core["resultType"],
        "modelStatus": core["modelStatus"],
        "modelError": failure,
        "degraded": core["degraded"],
        "candidateOnly": core["candidateOnly"],
        "clarification": clarification,
        "timeRange": core["timeRange"],
        "time_source": core["time_source"],
        "endpoints": core["endpoints"],
        "results": items,
        "viewSwapCount": core["viewSwapCount"],
        "submitCalls": submit_calls,
        "error": core["error"],
    }


@dataclass
class V3Engine:
    """Independent injectable V3 adapter; V1/V2 stay untouched when absent."""

    directives: V3Directives = field(default_factory=V3Directives)
    sentinel: str | None = None
    calls: int = 0
    rule_calls: int = 0
    forward_calls: int = 0
    submit_calls: int = 0
    model_texts: list[str] = field(default_factory=list)

    def model(self, text: str) -> tuple[int, Data]:
        """Count model calls without ever echoing sentinel text into a response."""
        self.calls += 1
        self.model_texts.append(text)
        event = self.directives.injected_model_event
        if event == "TimeoutError":
            raise TimeoutError("timeout")
        if isinstance(event, int):
            return event, {}
        return 200, {}

    def blank(
        self,
        code: int,
        *,
        failure: str | None = None,
        state: str | None = "not_called",
        problem: tuple[str, str] | None = None,
        view_swap_count: int = 0,
    ) -> Data:
        """Error/rejection response with cleared V3 attributes (contract §3)."""
        key, message = problem or (
            FAILURES[failure] if failure and code == 500 else ERRORS[code]
        )
        return {
            "statusCode": code,
            "resultType": "rejected" if code == 403 else "error",
            "modelStatus": state,
            "modelError": failure,
            "degraded": False,
            "candidateOnly": False,
            "clarification": dict(EMPTY_CLARIFICATION),
            "timeRange": None,
            "time_source": None,
            "endpoints": None,
            "results": [],
            "intermediateResult_attributes": {},
            "viewSwapCount": view_swap_count,
            "error": {"code": key, "message": message},
        }

    def allows(self, text: str, binding: Binding, cfg: V3Directives) -> bool:
        """Orchestrator pre-auth: both endpoints allowed, or single + approved."""
        if not binding.subject.strip() or not binding.token.strip():
            return False
        endpoints = extract(text)["endpoints"]
        if endpoints is None:
            return True
        src, tgt = endpoints["sourceEndpoint"], endpoints["targetEndpoint"]
        if src == tgt:
            return False
        allowed = set(binding.endpoints)
        both = src in allowed and tgt in allowed
        single = (src in allowed) ^ (tgt in allowed)
        return both or (single and cfg.query_approved)

    def _run_model(self, text: str, models: Sequence[Model]) -> str | None:
        for call in models:
            try:
                code, _ = call(text)
                if code == 401:
                    return "auth_failed"
                if 500 <= code < 600:
                    return "upstream_5xx"
                if code != 200:
                    return "unavailable"
            except TimeoutError:
                return "timeout"
            except Exception:  # noqa: BLE001 - isolate arbitrary model SDK failures
                return "unavailable"
        return None

    def analyze(
        self,
        text: str,
        binding: Binding,
        models: Sequence[Model],
        cfg: V3Directives | None = None,
    ) -> Data:
        """Execute extraction + permission-first perspective conversion."""
        config = cfg or self.directives
        self.rule_calls += 1
        decision = apply_perspective(
            extract(text),
            text,
            binding_endpoints=binding.endpoints,
            query_approved=config.query_approved,
            endpoint_types=config.endpoint_types,
            injected_endpoint_swap=config.injected_endpoint_swap,
            scenario=config.injected_scenario,
            model_event=config.injected_model_event,
        )
        # Both 403 classes terminate before any model call (contract §2.2 item 4).
        if decision["statusCode"] == 403:
            return _envelope(decision, self.submit_calls)
        failure = self._run_model(text, models)
        if failure and failure != "auth_failed":
            return _envelope(
                self.blank(
                    500,
                    failure=failure,
                    state="failed",
                    view_swap_count=decision["viewSwapCount"],
                ),
                self.submit_calls,
            )
        return _envelope(decision, self.submit_calls)

    def adapt(self, binding: Binding, body: Data, reply: Data) -> Data:
        """Orchestrator-side validation; pass through algorithm 403/swap count."""
        for key in ("sessionId", "requestId"):
            if body[key] != reply[key]:
                raise ValueError
        code = reply["statusCode"]
        state = reply["modelStatus"]
        swap_count = reply["viewSwapCount"]
        if code in (400, 403, 500):
            if reply["results"] or not reply["error"]:
                raise ValueError
            if (
                reply["timeRange"] is not None
                or reply["time_source"] is not None
                or reply["endpoints"] is not None
            ):
                return _envelope(
                    self.blank(403, state=state, view_swap_count=swap_count),
                    self.submit_calls,
                )
            return reply
        if code == 202:
            clarification = reply["clarification"]
            if (
                not clarification["needed"]
                or reply["results"]
                or reply["questions"]
                or reply["analysisResult"] != clarification["question"]
            ):
                raise ValueError
            for key in ("本端", "对端"):
                if (
                    key in clarification["preservedSlots"]
                    and clarification["preservedSlots"][key] not in binding.endpoints
                ):
                    return _envelope(
                        self.blank(403, state=state), self.submit_calls
                    )
            return reply
        if code != 203 or not reply["results"]:
            raise ValueError
        for item in reply["results"]:
            if set(item) != RESULT_KEYS:
                raise ValueError
            view, attrs, flow = item["view"], item["attributes"], item["physicalFlow"]
            expected_flow = (
                {"from": view["remote"], "to": view["local"]}
                if view["direction"] == "inflow"
                else {"from": view["local"], "to": view["remote"]}
            )
            if (
                view["local"] not in binding.endpoints
                or flow != expected_flow
                or attrs.get("本端") != view["local"]
                or attrs.get("对端") != view["remote"]
            ):
                return _envelope(
                    self.blank(403, state=state, view_swap_count=swap_count),
                    self.submit_calls,
                )
        if len(reply["results"]) > 1 and request.headers.get("X-ChatBI-Results") != "list":
            return _envelope(
                self.blank(
                    400,
                    state=state,
                    problem=("MULTI_RESULT_UNSUPPORTED", "请使用支持多结果的客户端"),
                    view_swap_count=swap_count,
                ),
                self.submit_calls,
            )
        return reply
