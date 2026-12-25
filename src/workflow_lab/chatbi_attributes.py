"""V3 core query attribute extraction and permission-perspective conversion.

Pure, injectable algorithm helpers. No Flask/service wiring; V1/V2 paths stay untouched.
Synthetic-only placeholders (e.g. 甲地/乙地) and RFC 5737 text are used in tests.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

Data = dict[str, Any]

PLACE = r"[一-龥]{1,8}地"
TIME_VALUES = ("今天", "昨天", "前天")
TIME_RE = re.compile(r"(今天|昨天|前天)")
DIRECT_OUT = re.compile(rf"(?:{TIME_RE.pattern})?({PLACE})到({PLACE})的流出流量")
FLOW_OUT = re.compile(rf"(?:{TIME_RE.pattern})?从({PLACE})流向({PLACE})的流量")
BETWEEN = re.compile(rf"(?:{TIME_RE.pattern})?({PLACE})和({PLACE})之间的流量")
INFLOW = re.compile(rf"(?:{TIME_RE.pattern})?({PLACE})从({PLACE})流入的流量")
FORBIDDEN = {"code": "FORBIDDEN", "message": "权限不足"}
CLARIFICATION_QUESTION = "请问您想查询哪个时间段？"
DEFAULT_TIME = "昨天"
DEFAULT_TIME_SOURCE = "default_yesterday"
EXPLICIT_TIME_SOURCE = "explicit"


def _time(text: str) -> dict[str, Any]:
    match = TIME_RE.search(text)
    return (
        {"value": match[1], "missing": False, "time_source": EXPLICIT_TIME_SOURCE}
        if match
        else {"value": None, "missing": True, "time_source": None}
    )


def extract(text: str) -> Data:
    """Extract the two core attributes: timeRange and endpoints."""
    value = _time(text)
    for pattern, direction in (
        (DIRECT_OUT, "outbound"),
        (FLOW_OUT, "outbound"),
        (BETWEEN, "bidirectional"),
        (INFLOW, "inbound"),
    ):
        match = pattern.fullmatch(text.strip())
        if match:
            groups = match.groups()
            last_two = groups[-2:]
            return {
                "timeRange": value,
                "endpoints": {
                    "sourceEndpoint": last_two[0],
                    "targetEndpoint": last_two[1],
                    "direction": direction,
                },
            }
    return {"timeRange": value, "endpoints": None}


def derive_attributes(
    text: str,
    *,
    time_value: str | None = None,
    local: str | None = None,
    remote: str | None = None,
    flow_label: str | None = None,
) -> Data:
    """Derive Chinese attribute keys per contract §2.2.1."""
    attrs: Data = {}
    if time_value:
        attrs["时间"] = time_value
    if local:
        attrs["本端"] = local
    if remote:
        attrs["对端"] = remote
    if flow_label:
        attrs["流向"] = flow_label
    if "流量" in text:
        attrs["数据类型"] = "流量"
    return attrs


def merge_slots(preserved: Data, time_value: str) -> Data:
    """Restore endpoints and direction after a time-only clarification reply."""
    if time_value not in TIME_VALUES:
        raise ValueError("unsupported time value")
    endpoints = {
        "sourceEndpoint": preserved["sourceEndpoint"],
        "targetEndpoint": preserved["targetEndpoint"],
        "direction": preserved["direction"],
    }
    return {
        "timeRange": {"value": time_value, "missing": False},
        "endpoints": endpoints,
        "questions": _questions(time_value, endpoints),
    }


def _questions(time_value: str, endpoints: Data) -> list[str]:
    src, tgt = endpoints["sourceEndpoint"], endpoints["targetEndpoint"]
    direction = endpoints["direction"]
    if direction == "bidirectional":
        return [
            f"查询{time_value}从{src}流向{tgt}的流出流量",
            f"查询{time_value}{src}从{tgt}流入的流量",
        ]
    if direction == "inbound":
        return [f"查询{time_value}{src}从{tgt}流入的流量"]
    return [f"查询{time_value}从{src}流向{tgt}的流出流量"]


def _view(
    local: str,
    remote: str,
    direction: str,
    endpoint_types: Mapping[str, str],
) -> Data:
    return {
        "local": local,
        "remote": remote,
        "direction": direction,
        "localType": endpoint_types.get(local),
        "remoteType": endpoint_types.get(remote),
    }


def _canonical_flows(endpoints: Data) -> list[Data]:
    """Derive canonical physical flows from query intent, never from perspective."""
    src, tgt = endpoints["sourceEndpoint"], endpoints["targetEndpoint"]
    direction = endpoints["direction"]
    if direction == "inbound":
        return [{"from": tgt, "to": src}]
    if direction == "bidirectional":
        return [{"from": src, "to": tgt}, {"from": tgt, "to": src}]
    return [{"from": src, "to": tgt}]


def _item_for_flow(
    flow: Data,
    local: str,
    *,
    time_value: str,
    text: str,
    endpoint_types: Mapping[str, str],
    scenario: Mapping[str, Any],
) -> Data:
    """Derive a user-visible view from a canonical flow without altering it."""
    direction = "outflow" if local == flow["from"] else "inflow"
    remote = flow["to"] if direction == "outflow" else flow["from"]
    view = _view(local, remote, direction, endpoint_types)
    question = (
        f"查询{time_value}{local}从{remote}流入的流量"
        if direction == "inflow"
        else f"查询{time_value}从{local}流向{remote}的流出流量"
    )
    return {
        "standardQuestion": question,
        "physicalFlow": dict(flow),
        "view": view,
        "scenario": dict(scenario),
        "attributes": derive_attributes(
            text,
            time_value=time_value,
            local=local,
            remote=remote,
            flow_label="流入" if direction == "inflow" else "流出",
        ),
    }


def _reject(*, view_swap_count: int) -> Data:
    return {
        "statusCode": 403,
        "resultType": "rejected",
        "modelStatus": "not_called",
        "modelError": None,
        "degraded": False,
        "candidateOnly": False,
        "timeRange": None,
        "time_source": None,
        "endpoints": None,
        "results": [],
        "intermediateResult_attributes": {},
        "viewSwapCount": view_swap_count,
        "error": dict(FORBIDDEN),
    }


def apply_perspective(
    extracted: Data,
    text: str,
    *,
    binding_endpoints: Sequence[str],
    query_approved: bool = False,
    endpoint_types: Mapping[str, str] | None = None,
    injected_endpoint_swap: Sequence[str] | None = None,
    scenario: Mapping[str, Any] | None = None,
    failure: str | None = None,
) -> Data:
    """Apply permission-first perspective conversion per contract §2.2.

    Authorized business change (2026-12-25T07:18:13Z): when time is missing but
    endpoints and direction are available, default to 昨天 with
    time_source="default_yesterday" instead of asking; other missing params still ask.
    Canonical physicalFlow comes from query intent only; perspective changes never
    mutate it.
    """
    time_range = dict(extracted["timeRange"])
    endpoints = extracted["endpoints"]
    if not binding_endpoints or not set(binding_endpoints):
        return _reject(view_swap_count=0)
    types = dict(endpoint_types or {})
    scene = dict(scenario or {"level1": None, "level2": None, "level3": None})
    degraded = failure is not None
    model_error = failure
    result_type = "degraded_candidate" if degraded else "normal"
    model_status = "failed" if degraded else "succeeded"

    if endpoints is None:
        time_value = time_range["value"]
        attrs = derive_attributes(text, time_value=time_value)
        return {
            "statusCode": 202,
            "resultType": "clarification",
            "modelStatus": "succeeded",
            "modelError": None,
            "degraded": False,
            "candidateOnly": False,
            "timeRange": time_range,
            "time_source": time_range["time_source"],
            "endpoints": None,
            "results": [],
            "intermediateResult_attributes": attrs,
            "viewSwapCount": 0,
            "clarification": {
                "needed": True,
                "question": "请补充本端和对端信息。",
                "missingSlots": ["endpoints"],
                "preservedSlots": {**attrs, "time_source": time_range["time_source"]},
            },
            "error": None,
        }

    src, tgt = endpoints["sourceEndpoint"], endpoints["targetEndpoint"]
    direction = endpoints["direction"]
    if src == tgt:
        return _reject(view_swap_count=0)
    allowed = set(binding_endpoints)
    both_allowed = src in allowed and tgt in allowed
    single_allowed = (src in allowed) ^ (tgt in allowed)
    if not both_allowed and not (single_allowed and query_approved):
        return _reject(view_swap_count=0)

    if time_range["missing"]:
        time_range = {
            "value": DEFAULT_TIME,
            "missing": False,
            "time_source": DEFAULT_TIME_SOURCE,
        }
    time_source = str(time_range["time_source"])
    time_value = str(time_range["value"])
    flows = _canonical_flows(endpoints)

    if both_allowed:
        items = [
            _item_for_flow(
                flow,
                src,
                time_value=time_value,
                text=text,
                endpoint_types=types,
                scenario=scene,
            )
            for flow in flows
        ]
        intermediate = (
            derive_attributes(text, time_value=time_value, local=src, remote=tgt)
            if direction == "bidirectional"
            else dict(items[0]["attributes"])
        )
        return {
            "statusCode": 203,
            "resultType": result_type,
            "modelStatus": model_status,
            "modelError": model_error,
            "degraded": degraded,
            "candidateOnly": degraded,
            "timeRange": dict(time_range),
            "time_source": time_source,
            "endpoints": dict(endpoints),
            "results": items,
            "intermediateResult_attributes": intermediate,
            "viewSwapCount": 0,
            "error": None,
        }

    local = tgt if tgt in allowed else src
    if injected_endpoint_swap and injected_endpoint_swap[0] not in allowed:
        return _reject(view_swap_count=1)
    if direction == "bidirectional":
        # P4: keep only the approved direction item flowing into the authorized endpoint.
        flow = next(f for f in flows if f["to"] == local)
    else:
        flow = flows[0]
        if local not in (flow["from"], flow["to"]):
            return _reject(view_swap_count=0)
    item = _item_for_flow(
        flow,
        local,
        time_value=time_value,
        text=text,
        endpoint_types=types,
        scenario=scene,
    )
    return {
        "statusCode": 203,
        "resultType": result_type,
        "modelStatus": model_status,
        "modelError": model_error,
        "degraded": degraded,
        "candidateOnly": degraded,
        "timeRange": dict(time_range),
        "time_source": time_source,
        "endpoints": dict(endpoints),
        "results": [item],
        "intermediateResult_attributes": dict(item["attributes"]),
        "viewSwapCount": 1 if local != src else 0,
        "error": None,
    }
