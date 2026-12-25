"""V2 three-level scenario classification on the loopback-only synthetic lab.

All rules derive from the frozen contract's reference facts; stub directives are
test-control-plane only and never enter the HTTP payload.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from flask import g

from workflow_lab.chatbi_protocol import DEGRADED, ERRORS, FAILURES, Binding, Data

Model = Any

V2_ENDPOINTS = (
    "甲地",
    "乙地",
    "丙地",
    "甲省",
    "乙省",
    "示例客户A",
    "家宽账号",
    "192.0.2.4",
    "203.0.113网段",
    "外省网段",
)

SCENE_MAPPING: dict[str, dict[str, list[str]]] = {
    "流量流向分析": {
        "地域流量分析": ["地市", "省际"],
        "客户流量分析": ["客户", "账号"],
        "IP流量分析": ["IP", "端口", "网段"],
    },
    "流量成分分析": {"流量成分分析": ["终端用户"]},
    "异常流量分析": {
        "PCDN流量分析": ["账号"],
        "IP流量分析": ["IP"],
        "客户流量分析": ["客户"],
    },
}
PRIMARY_SCENES = tuple(SCENE_MAPPING)
DEFAULT_THIRD_SCENES = [
    "IP", "端口", "网段", "路由器", "CR路由器", "客户", "账号",
    "地市", "省际", "省外", "省内", "跨省",
]

ANOMALY_KEYWORDS = (
    "pcdn", "拉流", "被拉流", "cdntype", "访问域名", "域名数", "被拉流ip",
    "访问pcdn域名", "访问pcdn域名数", "外省拉流", "拉流ip", "被拉流ip",
    "域名数topip", "拉流ip明细", "拉流客户", "被外省拉流", "拉流查询",
    "pcdn查询", "被拉流topip", "拉流ip明细数据", "拉流客户名称",
    "被外省拉流ip", "被拉流topip及对应的cdntype", "访问pcdn域名数topip",
    "访问pcdn域名的清单", "被拉流ip对应拉流ip明细数据", "外省拉流某地ip",
    "拉流ip192.0.2.2", "江苏ip拉流外省", "江苏被外省拉流ip",
)
COMPOSITION_KEYWORDS = ("占比", "成分", "结构", "组成", "终端用户")
COMPOSITION_EXEMPT = ("结算详情", "结算数据")
FLOW_KEYWORDS = (
    "查询", "统计", "流量", "流速", "流入", "流出", "流向",
    "ip", "客户", "地域", "地市", "省份", "idc", "城域网", "man", "专线",
    "top", "top10", "top20", "top1000", "排名", "清单", "详情", "topip",
    "结算详情", "结算数据", "细分", "剔除", "对应", "经过", "下", "按",
)
CUSTOMER_SCENE_KEYWORDS = (
    "气象局", "公安局", "客户id", "客户ID", "示例家庭", "账号",
    "客户", "有限公司", "公司", "集团", "企业",
)
ACCOUNT_SCENE_KEYWORDS = (
    "账号", "家企宽账号", "企宽账号", "宽带账号", "账号id", "账号id:", "小明家", "示例家庭",
)
IP_RELAX_TERMS = (
    "广东ip", "浙江ip", "山东ip", "江苏ip", "单ip", "topip", "对应ip", "ip地址", "ip+username",
)
NON_IP_DETAIL_TERMS = ("客户", "账号", "示例家庭", "家企宽", "气象局", "公安局")
REGION_KEYWORDS = (
    "外省", "省内", "省外", "本省", "全国", "跨省", "省际", "国际", "海外",
    "各地市", "地市", "省份", "地域", "甲地", "乙地", "丙地", "甲省", "乙省",
)
PORT_KEYWORDS = ("端口", "下行口", "上行口", "端口详情", "流入ip路由、端口详情", "ip路由、端口详情")
CUSTOMER_KEYWORDS = ("客户", "idc客户", "客户id", "客户ID", "气象局", "公安局", "示例客户")
ACCOUNT_KEYWORDS = ("账号", "家宽账号", "企宽账号", "宽带账号", "账号id", "账号id:", "小明家", "示例家庭")
REGION_SCENE_KEYWORDS = ("地域", "地市", "省份", "省际", "家企宽", "结算详情", "各个地市")
ABNORMAL_SCENE_KEYWORDS = ("拉流", "PCDN", "pcdn")

FULL_IP_RE = re.compile(r"\b\d+\.\d+\.\d+\.\d+\b")
IP_PATTERN = re.compile(r"\d{1,3}(?:\.\d{1,3}){3}")
CIDR_RE = re.compile(r"/\d{1,2}")
SEGMENT_RE = re.compile(r"\d{1,3}(?:\.\d{1,3}){1,3}.*段")
TIME_WORDS = ("昨天", "前天", "今天")
LEFT_TRIMS = ("各地市", "端口详情")
RIGHT_TRIMS = ("省际流量", "省际", "流量")
DESCRIPTOR_MARKERS = (
    "拉流", "PCDN", "pcdn", "占比", "明细", "端口详情", "各地市",
    "省际", "流量", "流出", "流入", "省外", "网段",
)
ENDPOINT_SUFFIX = ("地", "省", "网段", "账号")
HTTP_KEYS = frozenset({"sessionId", "statusCode", "userInput", "auth",
                       "primaryScene", "secondaryScene", "thirdScene",
                       "primary_scene", "secondary_scene", "third_scene"})
DIRECTIVE_KEYS = frozenset({
    "injected_model_event", "injected_model_confidence", "injected_model_scenario",
    "injected_model_result_endpoints", "injected_completeness",
    "binding_endpoints", "internal_bearer", "prior_session_scenario",
})
RESULT_KEYS = frozenset({
    "standardQuestion", "physicalFlow", "view", "scenario", "attributes",
})


@dataclass(frozen=True)
class StubDirectives:
    injected_model_event: int | str | None = None
    injected_model_confidence: float | None = None
    injected_model_scenario: dict[str, str] | None = None
    injected_model_result_endpoints: tuple[str, ...] = ()
    injected_completeness: dict[str, Any] | None = None
    binding_endpoints: tuple[str, ...] | None = None
    internal_bearer: str | None = None
    prior_session_scenario: dict[str, str] | None = None


def parse_directives(payload: Data) -> tuple[Data, StubDirectives]:
    """Split real HTTP payload from test-control-plane stub directives."""
    body = {k: v for k, v in payload.items() if k in HTTP_KEYS}
    values = {k: v for k, v in payload.items() if k in DIRECTIVE_KEYS}
    if len(body) + len(values) != len(payload):
        raise ValueError("未识别的输入字段")
    directives = StubDirectives(
        injected_model_event=values.get("injected_model_event"),
        injected_model_confidence=values.get("injected_model_confidence"),
        injected_model_scenario=values.get("injected_model_scenario"),
        injected_model_result_endpoints=tuple(
            values.get("injected_model_result_endpoints", ())
        ),
        injected_completeness=values.get("injected_completeness"),
        binding_endpoints=(
            tuple(values["binding_endpoints"])
            if "binding_endpoints" in values
            else None
        ),
        internal_bearer=values.get("internal_bearer"),
        prior_session_scenario=values.get("prior_session_scenario"),
    )
    return body, directives


def _trim(text: str, words: tuple[str, ...]) -> str:
    for word in words:
        if text.endswith(word) and len(text) > len(word):
            return text[: -len(word)]
    return text


def _looks_like_endpoint(text: str) -> bool:
    return bool(
        FULL_IP_RE.fullmatch(text)
        or text.endswith(ENDPOINT_SUFFIX)
        or re.fullmatch(r"示例客户[A-Z]", text)
    )


def derive_attributes(text: str) -> Data:
    """Deterministic synthetic attribute subset from the frozen contract §2.5."""
    attrs: Data = {}
    for word in TIME_WORDS:
        if word in text:
            attrs["时间"] = word
            break
    body = text
    for word in TIME_WORDS:
        if body.startswith(word):
            body = body[len(word) :]
            break
    if "从" in body and "到" in body:
        left, right = body.split("从", 1)[1].split("到", 1)
    elif "到" in body:
        left, right = body.split("到", 1)
    elif "与" in body:
        left, right = body.split("与", 1)
    else:
        left, right = body, ""
        cutoff = [body.find(k) for k in DESCRIPTOR_MARKERS if k in body]
        if cutoff:
            candidate = body[: min(cutoff)]
            if _looks_like_endpoint(candidate):
                attrs["本端"] = candidate
            else:
                attrs["本端"] = ""
        elif _looks_like_endpoint(body):
            attrs["本端"] = body
        else:
            attrs["本端"] = ""
        if not attrs["本端"]:
            del attrs["本端"]
    if "到" in body or "与" in body or "从" in body:
        source = _trim(left.split("的", 1)[0].strip(), LEFT_TRIMS)
        target = _trim(right.split("的", 1)[0].strip(), RIGHT_TRIMS)
        if "从" in body and not source:
            source = ""
        if _looks_like_endpoint(source):
            attrs["本端"] = source
        if _looks_like_endpoint(target):
            attrs["对端"] = target
    if "流出" in text:
        attrs["流向"] = "流出"
    elif "流入" in text:
        attrs["流向"] = "流入"
    if "流量" in text:
        attrs["数据类型"] = "流量"
    return attrs


def classify_level1(text: str) -> str | None:
    """Reference PrimarySceneClassification.classify / _correct_scene keyword rules."""
    low = text.lower()
    if _contains(low, ANOMALY_KEYWORDS) or "pcdn" in low or "拉流" in low:
        return "异常流量分析"
    if "top20客户" in low and "终端用户" in low and "占比" in low:
        return "流量成分分析"
    if (
        not _contains(low, COMPOSITION_EXEMPT)
        and _contains(low, COMPOSITION_KEYWORDS)
    ):
        return "流量成分分析"
    has_flow = _contains(low, ("流入", "流出", "流向"))
    has_rank = _contains(low, ("top10", "top20", "top1000", "top", "排名"))
    if has_flow and has_rank and not _contains(low, COMPOSITION_KEYWORDS):
        return "流量流向分析"
    if _contains(low, FLOW_KEYWORDS):
        return "流量流向分析"
    return None


def _contains(text: str, words: Sequence[str]) -> bool:
    return any(word in text for word in words)


def classify_level2(text: str, primary: str) -> str:
    low = text.lower()
    has_ip = bool(IP_PATTERN.search(low))
    has_ip_keyword = _contains(low, ("ip", "地址", "网段", "端口", "路由器"))
    has_customer_keyword = _contains(low, CUSTOMER_SCENE_KEYWORDS)
    has_account = _contains(low, ACCOUNT_SCENE_KEYWORDS)
    has_region_keyword = _contains(low, REGION_SCENE_KEYWORDS)
    has_abnormal = _contains(low, ABNORMAL_SCENE_KEYWORDS)
    has_customer_name = bool(re.search(r"示例客户[A-Z]|【.*?】", text))

    if has_abnormal:
        if "pcdn" in low:
            secondary = "PCDN流量分析"
        elif has_customer_keyword or has_account:
            secondary = "客户流量分析"
        else:
            secondary = "IP流量分析"
    elif has_customer_keyword or has_customer_name or has_account:
        secondary = "IP流量分析" if "端口" in low else "客户流量分析"
    elif has_ip or has_ip_keyword:
        secondary = "IP流量分析"
    elif has_region_keyword:
        secondary = "地域流量分析"
    else:
        secondary = "地域流量分析"

    valid = tuple(SCENE_MAPPING[primary])
    if secondary in valid:
        return secondary
    if primary == "流量成分分析":
        return "流量成分分析"
    if primary == "异常流量分析":
        if "pcdn" in low:
            return "PCDN流量分析"
        if "拉流" in low and (has_customer_keyword or has_account):
            return "客户流量分析"
        return "IP流量分析"
    return "地域流量分析"


def validate_scene_mapping(
    primary: str, secondary: str, third: str
) -> bool:
    if primary not in SCENE_MAPPING or secondary not in SCENE_MAPPING[primary]:
        return False
    return third in SCENE_MAPPING[primary][secondary]


def score_by_rules(second: str, text: str, valid: Sequence[str]) -> list[dict[str, Any]]:
    low = text.lower()
    tokens = re.findall(r"[\w.]+", low)
    candidates: list[dict[str, Any]] = []
    for scene in valid:
        raw = 0
        if scene.lower() in low or scene.lower() in tokens:
            raw += 50
        if scene == "IP":
            if FULL_IP_RE.search(low):
                raw += 80
            elif any(FULL_IP_RE.search(token) for token in tokens):
                raw += 70
            elif re.search(r"\d+\.\d+\.\d+\.\d+", low):
                raw += 60
        elif scene == "端口":
            if _contains(low, PORT_KEYWORDS[:4]):
                raw += 60
            if "路由" in low and "详情" in low:
                raw += 50
        elif scene == "网段":
            if (
                "网段" in low
                or "ip段" in low
                or SEGMENT_RE.search(low)
                or any(CIDR_RE.search(token) for token in tokens)
            ):
                raw += 80
            if "客户id" in low or "客户ID" in low:
                raw = 0
        elif scene == "地市":
            if "地市" in low:
                raw += 40
        elif scene == "省际":
            if "省际" in low or "跨省" in low or ("省外" in low and "省内" in low):
                raw += 40
        elif scene == "客户":
            if _contains(low, CUSTOMER_KEYWORDS):
                raw += 80
            if "客户id" in low or "客户ID" in low or "气象局" in low or "公安局" in low:
                raw = 100
        elif scene == "账号" and _contains(low, ACCOUNT_KEYWORDS):
            raw += 60
        candidates.append({"name": scene, "raw": raw, "score": raw / 100.0})

    has_exact = False
    for item in candidates:
        if item["raw"] >= 90:
            item["raw"], item["score"] = 100, 1.0
            has_exact = True
    if not has_exact:
        boost = {
            "IP流量分析": ("IP", "端口", "网段", "路由器"),
            "客户流量分析": ("客户", "账号"),
            "地域流量分析": ("地市", "省际", "省外", "省内", "跨省"),
        }.get(second, ())
        for item in candidates:
            if item["name"] in boost:
                item["raw"] += 20
                item["score"] = min(1.0, item["raw"] / 100.0)
    return sorted(candidates, key=lambda item: item["score"], reverse=True)


def set_score(candidates: list[dict[str, Any]], name: str) -> None:
    for item in candidates:
        if item["name"] == name:
            item["raw"], item["score"] = 100, 1.0
            return


def adjust_score(
    candidates: list[dict[str, Any]], name: str, delta: float
) -> None:
    for item in candidates:
        if item["name"] == name:
            item["score"] = max(0.0, min(1.0, item["score"] + delta))
            item["raw"] = int(item["score"] * 100)
            return


def classify_level3(
    primary: str, second: str, text: str
) -> tuple[str | None, float, str]:
    low = text.lower()
    valid = SCENE_MAPPING[primary][second]
    candidates = score_by_rules(second, text, valid)
    has_segment = (
        "网段" in low or "ip段" in low
        or ("段" in low and bool(re.search(r"\d{1,3}\.\d{1,3}", low)))
        or bool(CIDR_RE.search(low))
    )
    has_port = _contains(low, PORT_KEYWORDS[:4])
    has_account = _contains(low, ACCOUNT_KEYWORDS)
    has_customer = _contains(low, CUSTOMER_KEYWORDS)
    ip_count = len(FULL_IP_RE.findall(low))

    if primary == "异常流量分析" and "拉流" in low:
        set_score(candidates, "客户" if has_customer else "账号" if has_account else "IP")
    elif "客户id" in low or "客户ID" in low:
        set_score(candidates, "客户")
        adjust_score(candidates, "网段", -0.5)
    elif _contains(low, PORT_KEYWORDS):
        set_score(candidates, "端口")
        adjust_score(candidates, "IP", -0.5)
    elif ip_count >= 2:
        set_score(candidates, "IP")
        adjust_score(candidates, "省际", -0.3)
    elif has_account:
        set_score(candidates, "账号")
    elif "as" in low or "地市路由" in low or "结算详情" in low or "结算数据" in low:
        set_score(candidates, "地市")

    if second == "IP流量分析":
        set_score(candidates, "端口" if has_port else "网段" if has_segment else "IP")
    if (ip_count >= 1 or "topip" in low) and not has_segment:
        set_score(candidates, "IP")
    if "网段" in low or "ip段" in low or "段" in low:
        set_score(candidates, "网段")
    if has_port and "端口" in valid:
        set_score(candidates, "端口")
    if second == "客户流量分析" and "客户" in valid and not has_account:
        set_score(candidates, "客户")
    if second == "地域流量分析" and (
        "省际" in low or "跨省" in low or ("省外" in low and "省内" in low)
    ):
        set_score(candidates, "省际")
    if second == "IP流量分析" and not has_port and not has_segment:
        set_score(candidates, "IP")
        adjust_score(candidates, "网段", -0.5)

    candidates = sorted(candidates, key=lambda item: item["score"], reverse=True)
    top = candidates[0]
    if top["score"] < 0.5:
        return None, top["score"], (
            "无法精确判断三级场景。请确认您是否关注以下之一："
            + ", ".join(valid)
            + "？"
        )
    chosen = top["name"]
    prompt = (
        f"已确认您关注的是{chosen}场景，请提供相关参数继续分析。"
        if top["score"] >= 0.8
        else f"初步判断您可能关注{chosen}场景，请确认或提供更多详细信息。"
    )
    return chosen, top["score"], prompt


def completeness_check(attrs: Data, text: str) -> tuple[int, str, list[str]]:
    """Endpoint completeness for the flow-analysis chain (P7/P8 V2 boundary)."""
    low = text.lower()
    source = attrs.get("本端", "")
    target = attrs.get("对端", "")
    endpoints = f"{source} {target}"
    if not source and not target:
        return 201, "请补充本端和对端信息。", ["本端", "对端"]
    if not source:
        return 201, "请补充本端信息。", ["本端"]
    if not target:
        return 201, "请补充对端信息。", ["对端"]
    if "ip" in low and not IP_PATTERN.search(endpoints):
        if (
            _contains(low, IP_RELAX_TERMS)
            or _contains(low, NON_IP_DETAIL_TERMS)
            or _contains(endpoints, REGION_KEYWORDS)
        ):
            return 200, "", []
        return 201, "请补充具体的IP地址。", ["具体IP"]
    if "网段" in low and not re.search(r"\d+", endpoints):
        if _contains(low, NON_IP_DETAIL_TERMS) or _contains(endpoints, REGION_KEYWORDS):
            return 200, "", []
        return 201, "请补充具体的网段信息。", ["具体网段"]
    return 200, "", []


def _blank_response(
    code: int,
    failure: str | None = None,
    problem: tuple[str, str] | None = None,
    state: str | None = "not_called",
) -> Data:
    key, message = problem or (
        FAILURES[failure] if failure and code == 500 else ERRORS.get(code, ERRORS[500])
    )
    return {
        "sessionId": g.session,
        "requestId": g.rid,
        "statusCode": code,
        "analysisResult": message,
        "primaryScene": "",
        "secondaryScene": "",
        "thirdScene": "",
        "thirdSceneConfidence": None,
        "isNewTask": False,
        "intermediateResult": {"attributes": {}, "missingAttributes": [], "keywords": []},
        "questions": [],
        "resultType": "error" if code != 403 else "rejected",
        "modelStatus": state,
        "modelError": failure,
        "degraded": False,
        "candidateOnly": False,
        "clarification": {
            "needed": False,
            "question": None,
            "missingSlots": [],
            "preservedSlots": {},
        },
        "results": [],
        "error": {"code": key, "message": message},
    }


def _clarification(
    code: int,
    question: str,
    missing: list[str],
    attrs: Data,
    primary: str,
    secondary: str,
    confidence: float | None = None,
) -> Data:
    preserved: Data = {}
    if primary:
        preserved["level1"] = primary
    if secondary:
        preserved["level2"] = secondary
    preserved.update(attrs)
    return {
        "sessionId": g.session,
        "requestId": g.rid,
        "statusCode": code,
        "analysisResult": question,
        "primaryScene": primary,
        "secondaryScene": secondary,
        "thirdScene": "",
        "thirdSceneConfidence": confidence,
        "isNewTask": False,
        "intermediateResult": {"attributes": dict(attrs), "missingAttributes": [], "keywords": []},
        "questions": [],
        "resultType": "clarification",
        "modelStatus": "succeeded",
        "modelError": None,
        "degraded": False,
        "candidateOnly": False,
        "clarification": {
            "needed": True,
            "question": question,
            "missingSlots": missing,
            "preservedSlots": preserved,
        },
        "results": [],
        "error": None,
    }


def _result_item(
    text: str,
    attrs: Data,
    primary: str,
    secondary: str,
    third: str,
    endpoints: tuple[str, ...] = (),
) -> Data:
    source = endpoints[0] if endpoints else attrs.get("本端", "")
    target = endpoints[1] if len(endpoints) > 1 else attrs.get("对端", "")
    return {
        "standardQuestion": "查询" + text,
        "physicalFlow": {"from": source, "to": target},
        "view": {
            "local": source,
            "remote": target,
            "direction": "outflow" if attrs.get("流向") == "流出" else None,
            "localType": None,
            "remoteType": None,
        },
        "scenario": {"level1": primary, "level2": secondary, "level3": third},
        "attributes": dict(attrs),
    }


def _normal_response(
    item: Data, confidence: float | None, degraded: bool, failure: str | None
) -> Data:
    scenario = item["scenario"]
    question = item["standardQuestion"]
    message = DEGRADED if degraded else question
    return {
        "sessionId": g.session,
        "requestId": g.rid,
        "statusCode": 203,
        "analysisResult": message,
        "primaryScene": scenario["level1"],
        "secondaryScene": scenario["level2"],
        "thirdScene": scenario["level3"],
        "thirdSceneConfidence": confidence,
        "isNewTask": True,
        "intermediateResult": {
            "attributes": dict(item["attributes"]),
            "missingAttributes": [],
            "keywords": [],
        },
        "questions": [DEGRADED + "：" + question if degraded else question],
        "resultType": "degraded_candidate" if degraded else "normal",
        "modelStatus": "failed" if degraded else "succeeded",
        "modelError": failure,
        "degraded": degraded,
        "candidateOnly": degraded,
        "clarification": {
            "needed": False,
            "question": None,
            "missingSlots": [],
            "preservedSlots": {},
        },
        "results": [item],
        "error": None,
    }


@dataclass
class ScenarioEngine:
    """Independent injectable V2 scenario adapter; V1 stays untouched when absent."""

    directives: StubDirectives = field(default_factory=StubDirectives)
    calls: int = 0
    rule_calls: int = 0
    forward_calls: int = 0
    sentinel: str | None = None
    session_scenarios: dict[str, dict[str, str]] = field(default_factory=dict)
    model_texts: list[str] = field(default_factory=list)

    def seed_session(self, session: str, scenario: dict[str, str]) -> None:
        """Pre-populate a prior session state for isolation negative tests."""
        self.session_scenarios[session] = dict(scenario)

    def model(self, text: str) -> tuple[int, Data]:
        self.calls += 1
        self.model_texts.append(text)
        event = self.directives.injected_model_event
        if event == "TimeoutError":
            raise TimeoutError(self.sentinel + text if self.sentinel else "timeout")
        if isinstance(event, int):
            return event, {"sentinel": self.sentinel} if self.sentinel else {}
        return 200, {"sentinel": self.sentinel} if self.sentinel else {}

    def allows(self, text: str, binding: Binding, cfg: StubDirectives) -> bool:
        if not binding.subject.strip() or not binding.token.strip():
            return False
        attrs = derive_attributes(text)
        endpoints = [attrs[k] for k in ("本端", "对端") if k in attrs]
        if not endpoints or (len(endpoints) == 2 and endpoints[0] == endpoints[1]):
            return False
        return all(ep in set(binding.endpoints) for ep in endpoints)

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

    def _chain(
        self, text: str, cfg: StubDirectives, *, ignore_stubs: bool = False
    ) -> Data:
        self.rule_calls += 1
        primary = classify_level1(text)
        attrs = derive_attributes(text)
        if primary is None:
            return _clarification(
                202,
                "无法精确判断一级场景。请确认您是否关注以下之一："
                + ", ".join(PRIMARY_SCENES)
                + "？",
                ["primaryScene"],
                attrs,
                "",
                "",
            )
        secondary = classify_level2(text, primary)
        if primary == "流量流向分析":
            if not ignore_stubs and cfg.injected_completeness is not None:
                stub = cfg.injected_completeness
                return _clarification(
                    int(stub["statusCode"]),
                    str(stub["question"]),
                    list(stub["missingSlots"]),
                    attrs,
                    primary,
                    secondary,
                )
            code, question, missing = completeness_check(attrs, text)
            if code == 201:
                return _clarification(code, question, missing, attrs, primary, secondary)
        if not ignore_stubs and cfg.injected_model_scenario is not None:
            injected = cfg.injected_model_scenario
            triple = (
                injected.get("level1", ""),
                injected.get("level2", ""),
                injected.get("level3", ""),
            )
            if not validate_scene_mapping(*triple):
                return _blank_response(
                    400,
                    problem=("INVALID_SCENE_MAPPING", "场景层级不匹配"),
                    state="succeeded",
                )
            return _normal_response(
                _result_item(text, attrs, *triple), None, False, None
            )
        third, confidence, question = classify_level3(primary, secondary, text)
        if not ignore_stubs and cfg.injected_model_confidence is not None:
            third, confidence = None, float(cfg.injected_model_confidence)
        if third is None:
            return _clarification(
                205, question, ["thirdScene"], attrs, primary, secondary, confidence
            )
        return _normal_response(
            _result_item(text, attrs, primary, secondary, third), confidence, False, None
        )

    def analyze(
        self,
        text: str,
        binding: Binding,
        models: Sequence[Model],
        cfg: StubDirectives | None = None,
    ) -> Data:
        config = cfg or self.directives
        failure = self._run_model(text, models)
        if failure:
            chain = self._chain(text, config, ignore_stubs=True)
            if chain["statusCode"] != 203:
                return _blank_response(500, failure, state="failed")
            item = chain["results"][0]
            return _normal_response(item, None, True, failure)
        decision = self._chain(text, config)
        if decision["statusCode"] == 203:
            extra = config.injected_model_result_endpoints
            if extra:
                target = decision["results"][0]["physicalFlow"]
                target["from"], target["to"] = extra[0], extra[1]
                view = decision["results"][0]["view"]
                view["local"], view["remote"] = extra[0], extra[1]
                if not set(extra) <= set(binding.endpoints):
                    return _blank_response(403, state="succeeded")
        return decision

    def adapt(self, binding: Binding, body: Data, reply: Data) -> Data:
        for key in ("sessionId", "requestId"):
            if body[key] != reply[key]:
                raise ValueError
        code = reply["statusCode"]
        if code in (400, 403, 500):
            if reply["results"] or not reply["error"]:
                raise ValueError
            return reply
        if code in (201, 202, 205):
            clarification = reply["clarification"]
            if (
                not clarification["needed"]
                or reply["results"]
                or reply["questions"]
                or reply["analysisResult"] != clarification["question"]
            ):
                raise ValueError
            state = reply["modelStatus"]
            for key in ("本端", "对端"):
                if key in clarification["preservedSlots"] and (
                    clarification["preservedSlots"][key] not in binding.endpoints
                ):
                    return _blank_response(403, state=state)
            return reply
        if code != 203 or not reply["results"]:
            raise ValueError
        state = reply["modelStatus"]
        for item in reply["results"]:
            if set(item) != RESULT_KEYS or not validate_scene_mapping(
                item["scenario"]["level1"],
                item["scenario"]["level2"],
                item["scenario"]["level3"],
            ):
                return _blank_response(403, state=state)
            endpoints = {
                value
                for value in (
                    item["physicalFlow"]["from"],
                    item["physicalFlow"]["to"],
                    item["view"]["local"],
                    item["view"]["remote"],
                    item["attributes"].get("本端", ""),
                    item["attributes"].get("对端", ""),
                )
                if value
            }
            if not endpoints <= set(binding.endpoints):
                return _blank_response(403, state=state)
        return reply
