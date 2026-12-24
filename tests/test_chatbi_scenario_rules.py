"""Rule-level invariants: no fixture memorization, no V1 regression, no leakage."""

import re
from pathlib import Path

import pytest

from workflow_lab.chatbi_protocol import Binding
from workflow_lab.chatbi_scenario import (
    ANOMALY_KEYWORDS,
    FLOW_KEYWORDS,
    SCENE_MAPPING,
    ScenarioEngine,
    StubDirectives,
    classify_level1,
    classify_level2,
    classify_level3,
    completeness_check,
    derive_attributes,
    validate_scene_mapping,
)

SOURCE = Path("src/workflow_lab/chatbi_scenario.py").read_text(encoding="utf-8")


def test_rules_do_not_lookup_fixtures() -> None:
    assert "case_id" not in SOURCE
    assert "s-v2-" not in SOURCE
    assert "expected" not in SOURCE
    assert "昨天甲地各地市到乙地的流出流量" not in SOURCE
    assert "昨天192.0.2.4端口详情到乙地的流量" not in SOURCE


@pytest.mark.parametrize(
    "text,primary,secondary,third",
    [
        ("前天甲地各地市到乙地的流出流量", "流量流向分析", "地域流量分析", "地市"),
        ("今天乙地各地市到丙地的流出流量", "流量流向分析", "地域流量分析", "地市"),
        ("昨天甲省与乙省省际流量", "流量流向分析", "地域流量分析", "省际"),
        ("昨天192.0.2.4到乙地的流出流量", "流量流向分析", "IP流量分析", "IP"),
        ("昨天192.0.2.4端口详情到乙地的流量", "流量流向分析", "IP流量分析", "端口"),
        ("昨天203.0.113网段到乙地的流出流量", "流量流向分析", "IP流量分析", "网段"),
        ("昨天示例客户A到乙地的流出流量", "流量流向分析", "客户流量分析", "客户"),
        ("昨天家宽账号到乙地的流出流量", "流量流向分析", "客户流量分析", "账号"),
        ("昨天甲地到乙地的终端用户占比", "流量成分分析", "流量成分分析", "终端用户"),
        ("昨天甲地拉流IP明细", "异常流量分析", "IP流量分析", "IP"),
        ("昨天甲地PCDN账号流量", "异常流量分析", "PCDN流量分析", "账号"),
    ],
)
def test_generic_three_level_chain(
    text: str, primary: str, secondary: str, third: str
) -> None:
    assert classify_level1(text) == primary
    assert classify_level2(text, primary) == secondary
    assert validate_scene_mapping(primary, secondary, third)
    chosen, confidence, _ = classify_level3(primary, secondary, text)
    assert chosen == third
    assert confidence >= 0.5


def test_deterministic_scores_and_thresholds() -> None:
    _, city, _ = classify_level3("流量流向分析", "地域流量分析", "昨天甲地各地市到乙地的流出流量")
    _, province, _ = classify_level3("流量流向分析", "地域流量分析", "昨天甲省与乙省省际流量")
    _, tentative, _ = classify_level3("流量成分分析", "流量成分分析", "昨天甲地到乙地的终端用户占比")
    chosen, ambiguous, _ = classify_level3("流量流向分析", "地域流量分析", "昨天甲地到乙地的交互流量")
    assert city == 1.0 and province == 1.0 and tentative == 0.5
    assert chosen is None and ambiguous < 0.5


def test_completeness_exemption_and_missing_slots() -> None:
    assert derive_attributes("昨天外省网段到乙地的流出流量") == {
        "时间": "昨天", "本端": "外省网段", "对端": "乙地", "流向": "流出", "数据类型": "流量",
    }
    assert completeness_check(
        derive_attributes("昨天外省网段到乙地的流出流量"), "昨天外省网段到乙地的流出流量"
    ) == (200, "", [])
    assert completeness_check(
        derive_attributes("昨天到乙地的流出流量"), "昨天到乙地的流出流量"
    ) == (201, "请补充本端信息。", ["本端"])


def test_mapping_covers_all_branches() -> None:
    assert set(SCENE_MAPPING) == {"流量流向分析", "流量成分分析", "异常流量分析"}
    for primary, seconds in SCENE_MAPPING.items():
        for secondary, thirds in seconds.items():
            assert thirds
            for third in thirds:
                assert validate_scene_mapping(primary, secondary, third)
    assert not validate_scene_mapping("流量流向分析", "地域流量分析", "终端用户")
    assert not validate_scene_mapping("异常流量分析", "地域流量分析", "地市")


def test_reference_keyword_sets_complete() -> None:
    for word in (
        "客户", "地域", "省份", "idc", "城域网", "man", "专线", "top", "top10",
        "top20", "top1000", "排名", "清单", "详情", "topip", "结算详情",
        "结算数据", "细分", "剔除", "对应", "经过",
    ):
        assert word in FLOW_KEYWORDS
    assert "cdntype" in ANOMALY_KEYWORDS


@pytest.mark.parametrize(
    "text,primary",
    [
        ("昨天甲地到乙地客户top10", "流量流向分析"),
        ("昨天甲地到乙地区域清单", "流量流向分析"),
        ("昨天甲地结算详情数据", "流量流向分析"),
        ("昨天甲地idc专线排名top1000", "流量流向分析"),
        ("昨天甲地城域网man细分剔除", "流量流向分析"),
        ("昨天甲地cdntype统计", "异常流量分析"),
        ("昨天甲地访问PCDN域名数TOPIP", "异常流量分析"),
        ("昨天甲地到乙地终端用户成分占比", "流量成分分析"),
        ("昨天甲地top20客户终端用户占比", "流量成分分析"),
        ("昨天甲地", None),
    ],
)
def test_non_fixture_keyword_counterexamples(text: str, primary: str | None) -> None:
    assert classify_level1(text) == primary


@pytest.mark.parametrize(
    "binding",
    [
        Binding("", ("甲地", "乙地"), "synthetic"),
        Binding("   ", ("甲地", "乙地"), "synthetic"),
        Binding("tester", ("甲地", "乙地"), ""),
        Binding("tester", (), "synthetic"),
    ],
)
def test_allows_rejects_incomplete_binding(binding: Binding) -> None:
    engine = ScenarioEngine(StubDirectives())
    assert not engine.allows("前天甲地各地市到乙地的流出流量", binding, engine.directives)


def test_allows_accepts_complete_binding() -> None:
    engine = ScenarioEngine(StubDirectives())
    binding = Binding("tester", ("甲地", "乙地"), "synthetic")
    assert engine.allows("前天甲地各地市到乙地的流出流量", binding, engine.directives)
    assert not engine.allows("前天甲地到丙地的流出流量", binding, engine.directives)


def test_audit_log_stays_whitelisted() -> None:
    audit = Path("src/workflow_lab/chatbi_protocol.py").read_text(encoding="utf-8")
    block = audit.split("def audit(reply: Response) -> Response:")[1].split("return reply")[0]
    keys = set(re.findall(r'"([A-Za-z]+)"', block)) | set(
        re.findall(r"\b([A-Za-z]+)=", block)
    )
    assert {
        "requestId", "statusCode", "resultType", "modelStatus",
        "modelError", "elapsedMs", "errorCode",
    } <= keys
