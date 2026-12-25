"""V3 core attribute extraction and permission-perspective unit tests.

Fixtures are discovered dynamically so archiving the capsule from
specs/features/ to specs/archive/ never breaks the tests.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from workflow_lab.chatbi_attributes import apply_perspective, extract, merge_slots

Data = dict[str, Any]
CORE_KEYS = (
    "statusCode",
    "resultType",
    "modelStatus",
    "timeRange",
    "time_source",
    "endpoints",
    "results",
    "intermediateResult_attributes",
    "viewSwapCount",
    "error",
)


def _contract_fixtures() -> dict[str, Data]:
    """Discover the active or archived V3 contract without a hardcoded path."""
    matches = sorted(Path("specs").glob("*/v3-attr-auth/04-contract.md"))
    assert matches, "v3-attr-auth 04-contract.md not found"
    text = matches[-1].read_text(encoding="utf-8")
    blocks = [json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", text, re.DOTALL)]
    return {item["case_id"]: item for item in blocks if "case_id" in item}


FIXTURES = _contract_fixtures()


def _failure(event: int | str | None) -> str | None:
    if event == 401:
        return "auth_failed"
    if event == "TimeoutError":
        return "timeout"
    if isinstance(event, int) and 500 <= event < 600:
        return "upstream_5xx"
    return None


def _run(case: Data) -> Data:
    control = case["input"]
    text = control["userInput"]
    extracted = extract(text)
    return apply_perspective(
        extracted,
        text,
        binding_endpoints=tuple(control["binding_endpoints"]),
        query_approved=bool(control.get("query_approved", False)),
        endpoint_types=control.get("endpoint_types"),
        injected_endpoint_swap=control.get("injected_endpoint_swap"),
        scenario=control.get("injected_scenario"),
        failure=_failure(control.get("injected_model_event")),
    )


@pytest.mark.parametrize("case_id", [f"V3-0{i}" for i in range(1, 9)])
def test_contract_fixtures_core_fields(case_id: str) -> None:
    case = FIXTURES[case_id]
    actual = _run(case)
    expected: Data = dict(case["expected"])
    for key in CORE_KEYS:
        assert actual[key] == expected[key], (case_id, key)
    if isinstance(expected["timeRange"], dict):
        assert expected["timeRange"]["time_source"] == expected["time_source"]
    else:
        assert expected["time_source"] is None


def test_neg_auth_01_single_endpoint_not_approved() -> None:
    text = "前天甲地到乙地的流出流量"
    actual = apply_perspective(
        extract(text), text, binding_endpoints=("乙地",)
    )
    assert actual["statusCode"] == 403
    assert actual["resultType"] == "rejected"
    assert actual["modelStatus"] == "not_called"
    assert actual["viewSwapCount"] == 0
    assert actual["timeRange"] is None and actual["endpoints"] is None
    assert actual["results"] == [] and actual["intermediateResult_attributes"] == {}


def test_perspective_invariant_physical_flow_and_scope_unchanged() -> None:
    for case_id in ("V3-05", "V3-08"):
        case = FIXTURES[case_id]
        actual = _run(case)
        expected = case["expected"]
        assert actual["results"][0]["physicalFlow"] == {"from": "甲地", "to": "乙地"}
        assert actual["results"][0]["physicalFlow"] == expected["results"][0]["physicalFlow"]
        assert actual["viewSwapCount"] == 1
        assert case["input"]["binding_endpoints"] == ["乙地"]


def test_bidirectional_split_not_summed() -> None:
    actual = _run(FIXTURES["V3-03"])
    assert len(actual["results"]) == 2
    assert [r["physicalFlow"] for r in actual["results"]] == [
        {"from": "甲地", "to": "乙地"},
        {"from": "乙地", "to": "甲地"},
    ]
    assert [r["view"]["direction"] for r in actual["results"]] == [
        "outflow",
        "inflow",
    ]


def test_change_default_yesterday_keeps_single_endpoint_invariant() -> None:
    text = "甲地到乙地的流出流量"
    actual = apply_perspective(
        extract(text),
        text,
        binding_endpoints=("乙地",),
        query_approved=True,
        endpoint_types={"甲地": "城域网", "乙地": "IDC"},
    )
    assert actual["statusCode"] == 203
    assert actual["resultType"] == "normal"
    assert actual["time_source"] == "default_yesterday"
    assert actual["viewSwapCount"] == 1
    assert actual["results"][0]["standardQuestion"] == "查询昨天乙地从甲地流入的流量"
    assert actual["results"][0]["physicalFlow"] == {"from": "甲地", "to": "乙地"}
    assert actual["results"][0]["view"] == {
        "local": "乙地",
        "remote": "甲地",
        "direction": "inflow",
        "localType": "IDC",
        "remoteType": "城域网",
    }


def test_change_other_missing_params_still_ask() -> None:
    text = "前天流量"
    actual = apply_perspective(extract(text), text, binding_endpoints=("甲地", "乙地"))
    assert actual["statusCode"] == 202
    assert actual["resultType"] == "clarification"
    assert actual["clarification"]["needed"] is True
    assert actual["clarification"]["missingSlots"] == ["endpoints"]
    assert actual["timeRange"] == {"value": "前天", "missing": False, "time_source": "explicit"}
    assert actual["results"] == []
    assert actual["viewSwapCount"] == 0


def test_merge_slots_still_available_for_explicit_time_protocols() -> None:
    merged = merge_slots(
        {
            "sourceEndpoint": "甲地",
            "targetEndpoint": "乙地",
            "direction": "outbound",
        },
        "昨天",
    )
    assert merged["timeRange"] == {"value": "昨天", "missing": False}
    assert merged["questions"] == ["查询昨天从甲地流向乙地的流出流量"]


def test_inbound_both_allowed_keeps_canonical_flow_and_inflow_view() -> None:
    text = "前天甲地从乙地流入的流量"
    actual = apply_perspective(
        extract(text), text, binding_endpoints=("甲地", "乙地")
    )
    assert actual["statusCode"] == 203
    assert actual["viewSwapCount"] == 0
    assert actual["results"][0]["physicalFlow"] == {"from": "乙地", "to": "甲地"}
    assert actual["results"][0]["view"]["direction"] == "inflow"
    assert actual["results"][0]["standardQuestion"] == "查询前天甲地从乙地流入的流量"


@pytest.mark.parametrize(
    ("allowed", "direction", "swap_count"),
    [
        (("甲地",), "inflow", 0),
        (("乙地",), "outflow", 1),
    ],
)
def test_inbound_single_endpoint_never_reverses_physical_flow(
    allowed: tuple[str, ...], direction: str, swap_count: int
) -> None:
    text = "前天甲地从乙地流入的流量"
    actual = apply_perspective(
        extract(text),
        text,
        binding_endpoints=allowed,
        query_approved=True,
        endpoint_types={"甲地": "城域网", "乙地": "IDC"},
    )
    assert actual["statusCode"] == 203
    assert actual["viewSwapCount"] == swap_count
    assert actual["results"][0]["physicalFlow"] == {"from": "乙地", "to": "甲地"}
    assert actual["results"][0]["view"]["direction"] == direction
    assert actual["results"][0]["view"]["local"] == allowed[0]


def test_outbound_single_endpoint_local_src_has_zero_swaps() -> None:
    text = "前天甲地到乙地的流出流量"
    actual = apply_perspective(
        extract(text),
        text,
        binding_endpoints=("甲地",),
        query_approved=True,
        endpoint_types={"甲地": "城域网", "乙地": "IDC"},
    )
    assert actual["statusCode"] == 203
    assert actual["viewSwapCount"] == 0
    assert actual["results"][0]["physicalFlow"] == {"from": "甲地", "to": "乙地"}
    assert actual["results"][0]["view"] == {
        "local": "甲地",
        "remote": "乙地",
        "direction": "outflow",
        "localType": "城域网",
        "remoteType": "IDC",
    }


def test_bidirectional_single_endpoint_p4_keeps_only_inflow_item() -> None:
    text = "前天甲地和乙地之间的流量"
    actual = apply_perspective(
        extract(text),
        text,
        binding_endpoints=("乙地",),
        query_approved=True,
        endpoint_types={"甲地": "城域网", "乙地": "IDC"},
    )
    assert actual["statusCode"] == 203
    assert len(actual["results"]) == 1
    assert actual["viewSwapCount"] == 1
    assert actual["results"][0]["physicalFlow"] == {"from": "甲地", "to": "乙地"}
    assert actual["results"][0]["view"]["direction"] == "inflow"
    assert actual["results"][0]["standardQuestion"] == "查询前天乙地从甲地流入的流量"
