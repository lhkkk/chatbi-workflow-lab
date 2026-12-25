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
        model_event=control.get("injected_model_event"),
    )


# 真实业务变更演练（负责人 2026-12-25T07:18:13Z 授权）：
# 缺时间不再追问，默认补齐“昨天”并标注 time_source="default_yesterday"；其余缺参仍追问。
# 冻结契约 04-contract.md 不改写；变更预期在此显式覆盖并由 05-evidence.md 记录待再冻结。
CHANGE_OVERRIDES: dict[str, Data] = {
    "V3-02": {
        "statusCode": 203,
        "resultType": "normal",
        "modelStatus": "succeeded",
        "timeRange": {"value": "昨天", "missing": False, "time_source": "default_yesterday"},
        "time_source": "default_yesterday",
        "endpoints": {"sourceEndpoint": "甲地", "targetEndpoint": "乙地", "direction": "outbound"},
        "results": [
            {
                "standardQuestion": "查询昨天从甲地流向乙地的流出流量",
                "physicalFlow": {"from": "甲地", "to": "乙地"},
                "view": {
                    "local": "甲地",
                    "remote": "乙地",
                    "direction": "outflow",
                    "localType": "城域网",
                    "remoteType": "IDC",
                },
                "scenario": {"level1": None, "level2": None, "level3": None},
                "attributes": {
                    "时间": "昨天",
                    "本端": "甲地",
                    "对端": "乙地",
                    "流向": "流出",
                    "数据类型": "流量",
                },
            }
        ],
        "intermediateResult_attributes": {
            "时间": "昨天",
            "本端": "甲地",
            "对端": "乙地",
            "流向": "流出",
            "数据类型": "流量",
        },
        "viewSwapCount": 0,
        "error": None,
    }
}


@pytest.mark.parametrize("case_id", [f"V3-0{i}" for i in range(1, 9)])
def test_contract_fixtures_core_fields(case_id: str) -> None:
    case = FIXTURES[case_id]
    actual = _run(case)
    expected: Data = dict(CHANGE_OVERRIDES.get(case_id) or case["expected"])
    for key in CORE_KEYS:
        left, right = actual[key], expected[key]
        if (
            key == "timeRange"
            and isinstance(left, dict)
            and isinstance(right, dict)
            and "time_source" not in right
        ):
            left = {k: v for k, v in left.items() if k != "time_source"}
        assert left == right, (case_id, key)
    if case_id in CHANGE_OVERRIDES:
        assert actual["time_source"] == "default_yesterday"
        assert actual.get("clarification", {}).get("needed") is not True
    elif expected["timeRange"] is None:
        assert actual["time_source"] is None
    else:
        assert actual["time_source"] == "explicit"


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
