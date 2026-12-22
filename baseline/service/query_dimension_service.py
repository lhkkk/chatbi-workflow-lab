# -*- coding: utf-8 -*-
"""Endpoint labels and whole-query grouping inference for the final DSL."""

import json
import re
from typing import Any, Callable, Dict, List, Optional

from config import CommonConfig
from models import chat_with_qwen
from utils.json_utils import safe_json_loads


log = CommonConfig.log

PROVINCE_NAMES = {
    "北京", "天津", "河北", "山西", "内蒙古", "辽宁", "吉林", "黑龙江", "上海", "江苏",
    "浙江", "安徽", "福建", "江西", "山东", "河南", "湖北", "湖南", "广东", "广西",
    "海南", "重庆", "四川", "贵州", "云南", "西藏", "陕西", "甘肃", "青海", "宁夏",
    "新疆", "台湾", "香港", "澳门",
}
CITY_NAMES = {
    "南京", "杭州", "苏州", "无锡", "常州", "镇江", "扬州", "南通", "泰州", "徐州",
    "淮安", "盐城", "连云港", "宿迁", "宁波", "温州", "嘉兴", "湖州", "绍兴",
    "金华", "衢州", "舟山", "台州", "丽水", "广州", "深圳", "佛山", "东莞",
}
MULTI_SCOPE_MARKERS = {
    "各地市", "各个地市", "全部地市", "各省", "全国各省", "多省", "多个", "所有",
    "每个",
}
SCOPE_FILTER_ENDPOINTS = {"省外", "外省", "省内", "本省", "省际", "跨省"}
BUSINESS_TYPE_PATTERN = re.compile(r"(IDC\+MAN|IDC|MAN|城域网)", re.IGNORECASE)
UNKNOWN_ENDPOINT_NOISE = {
    "查询", "统计", "分析", "流量", "流速", "数据", "情况", "均值", "峰值",
    "月均", "日均", "小时均", "单位", "gbps", "mbps", "kbps", "bps",
    "IDC", "MAN", "IDC+MAN", "城域网",
}
CUSTOMER_NAME_PATTERN = re.compile(
    r"[\u4e00-\u9fa5A-Za-z0-9（）()·]{2,}?(?:股份有限公司|有限责任公司|有限公司|集团公司|"
    r"网络科技公司|科技公司|信息技术公司|集团|公司|企业|学校|医院|银行|大学|学院|"
    r"研究院|研究所|委员会|管理局|公安局|气象局|司法局|财政局|税务局|交通局|教育局|中心|协会)"
)


def _text(value: Any) -> str:
    if isinstance(value, (list, tuple, set)):
        return "、".join(str(item).strip() for item in value if str(item).strip())
    return str(value or "").strip()


def _looks_like_unknown_customer_endpoint(endpoint: str) -> bool:
    candidate = BUSINESS_TYPE_PATTERN.sub("", endpoint or "").strip()
    if not candidate or len(candidate) < 2:
        return False
    if candidate in UNKNOWN_ENDPOINT_NOISE:
        return False
    if candidate in SCOPE_FILTER_ENDPOINTS or candidate in PROVINCE_NAMES or candidate in CITY_NAMES:
        return False
    if any(marker in candidate for marker in ["各地市", "各个地市", "地市", "各省", "省内", "省外", "外省", "本省", "全国", "跨省", "省际"]):
        return False
    lowered = candidate.lower()
    if any(marker in lowered for marker in ["ip", "ipv4", "ipv6", "账号", "账户", "端口", "路由", "as"]):
        return False
    if re.search(r"\d{1,3}(?:\.\d{1,3}){1,3}", candidate):
        return False
    if re.search(r"^\d+$", candidate):
        return False
    return True


def classify_endpoint_dimension(value: Any) -> str:
    """Return the business dimension name used in final endpoint labels."""
    endpoint = _text(value)
    endpoint_lower = endpoint.lower()
    if not endpoint:
        return ""
    if re.search(r"(?:路由设备|路由器|设备)\s*IP.*(?:客户|用户)", endpoint, flags=re.IGNORECASE):
        return "客户"
    if "端口" in endpoint_lower or "下行口" in endpoint_lower or "上行口" in endpoint_lower:
        return "端口"
    if "网段" in endpoint_lower or "ip段" in endpoint_lower or re.search(r"/\d{1,2}\b", endpoint):
        return "网段"
    if "ip" in endpoint_lower or re.search(r"\d{1,3}(?:\.\d{1,3}){1,3}", endpoint):
        return "IP"
    if any(
        keyword in endpoint
        for keyword in [
            "客户", "气象局", "公安局", "司法局", "家宽", "企宽", "宽带", "自定义",
            "有限公司", "有限责任公司", "公司", "集团", "企业", "学校", "医院",
            "银行", "大学", "学院", "研究院", "研究所", "委员会", "管理局", "中心", "协会",
        ]
    ):
        return "客户"
    if CUSTOMER_NAME_PATTERN.search(endpoint):
        return "客户"
    if "账号" in endpoint or "账户" in endpoint:
        return "账号"
    if "AS" in endpoint.upper() or "地市路由" in endpoint or "路由器" in endpoint:
        return "路由"
    if "各地市" in endpoint or "各个地市" in endpoint or "地市" in endpoint:
        return "地市"
    if endpoint in CITY_NAMES or any(endpoint.endswith(city) for city in CITY_NAMES):
        return "地市"
    if any(marker in endpoint for marker in ["省内", "省外", "外省", "本省", "省际", "跨省", "各省"]):
        return "省份"
    if endpoint.endswith("省") or endpoint in PROVINCE_NAMES:
        return "省份"
    if any(marker in endpoint for marker in ["国际", "海外", "全国", "全网", "异网"]):
        return ""
    if _looks_like_unknown_customer_endpoint(endpoint):
        return "客户"
    return ""


def endpoint_field_label(role: str, value: Any) -> str:
    dimension = classify_endpoint_dimension(value)
    return f"{role}{dimension}" if dimension else role


def endpoint_has_multiple_values(value: Any) -> bool:
    endpoint = _text(value)
    if not endpoint:
        return False
    if any(marker in endpoint for marker in MULTI_SCOPE_MARKERS):
        return True
    if len(re.findall(r"\d{1,3}(?:\.\d{1,3}){3}", endpoint)) > 1:
        return True
    return bool(re.search(r"[、,，/]|以及|还有|和多个|与多个", endpoint))


def _split_endpoint_values(value: Any) -> List[str]:
    endpoint = _text(value)
    if not endpoint:
        return []
    return [
        item.strip()
        for item in re.split(r"[、,，/]|以及|还有|和", endpoint)
        if item.strip()
    ]


def _is_scope_filter_endpoint(value: Any) -> bool:
    endpoint = _text(value)
    if not endpoint:
        return False
    return endpoint in SCOPE_FILTER_ENDPOINTS


def _is_scope_filter_collection(value: Any) -> bool:
    parts = _split_endpoint_values(value)
    return bool(parts) and all(_is_scope_filter_endpoint(part) for part in parts)


def _combination_grouping_dimensions(combinations: Any) -> List[str]:
    if not isinstance(combinations, list) or len(combinations) <= 1:
        return []

    dimensions = []
    source_types = {
        _text(item.get("本端业务类型"))
        for item in combinations
        if isinstance(item, dict) and _text(item.get("本端业务类型"))
    }
    if len(source_types) > 1:
        dimensions.append("本端业务类型")

    destination_items = [
        item for item in combinations
        if isinstance(item, dict) and _text(item.get("对端"))
    ]
    destinations = {_text(item.get("对端")) for item in destination_items}
    if len(destinations) > 1 and not all(
        _is_scope_filter_endpoint(destination) for destination in destinations
    ):
        destination_labels = {
            endpoint_field_label("对端", destination)
            for destination in destinations
        }
        dimensions.append(
            next(iter(destination_labels))
            if len(destination_labels) == 1
            else "对端"
        )

    destination_types_by_endpoint = {}
    for item in destination_items:
        destination = _text(item.get("对端"))
        destination_type = _text(item.get("对端业务类型"))
        if destination_type:
            destination_types_by_endpoint.setdefault(destination, set()).add(
                destination_type
            )
    if any(len(types) > 1 for types in destination_types_by_endpoint.values()):
        dimensions.append("对端业务类型")

    return dimensions


def build_grouping_candidates(attributes: Dict[str, Any]) -> List[str]:
    candidates = []
    source = attributes.get("本端")
    destination = attributes.get("对端")
    if endpoint_has_multiple_values(source):
        candidates.append(endpoint_field_label("本端", source))
    if endpoint_has_multiple_values(destination) and not _is_scope_filter_collection(destination):
        candidates.append(endpoint_field_label("对端", destination))

    combinations = attributes.get("流量组合") or []
    candidates.extend(_combination_grouping_dimensions(combinations))

    return list(dict.fromkeys(candidates))


GROUPING_PROMPT = """
你是 流量分析 流量分析查询的分组维度判断器。
请结合完整用户问题和已抽取属性，判断最终查询需要按哪些候选维度分组。

规则：
1. 只能从候选维度中选择，不能创造新字段。
2. “各地市/各省/多个IP/多个客户”等明确要求拆分对象的表达，通常需要按对应对象维度分组。
3. 用户要求“对比、分别、逐个、每个”时，应保留用于对比的候选维度。
4. 流向只作为过滤条件使用。即使同时包含流入和流出，也不得按“流向”分组；底层数据表已分别提供流入和流出指标。
5. “省外/省内/外省/全国/跨省”本身是范围过滤条件，不代表要按其中每个省份或地区拆分。
6. “月均/日均/小时均”表示时间粒度，不是业务分组方式，不得选择为分组维度。
7. 不要把过滤条件误判为分组。
8. 如果用户只是查询集合的汇总值且明确不要拆分，可以不选对应维度。

用户问题：
{user_input}

当前属性：
{attributes}

候选维度：
{candidates}

严格输出 JSON：
{{
  "dimensions": ["候选维度"],
  "reason": "理由",
  "confidence": 0.0
}}
""".strip()


class GroupingInferenceService:
    def __init__(
        self,
        api_key: str = "",
        model_name: str = "",
        llm_call: Optional[Callable[..., str]] = None,
    ):
        self.api_key = api_key
        self.model_name = model_name
        self.llm_call = llm_call or chat_with_qwen

    def _rule_fallback(self, user_input: str, attributes: Dict[str, Any], candidates: List[str]) -> List[str]:
        selected = []
        text = user_input or ""
        for candidate in candidates:
            if candidate in {"本端业务类型", "对端业务类型"}:
                if attributes.get("流量组合") or any(keyword in text for keyword in ["细分", "分别", "对比"]):
                    selected.append(candidate)
            else:
                selected.append(candidate)
        return list(dict.fromkeys(selected))

    def _mandatory_endpoint_dimensions(
        self,
        user_input: str,
        attributes: Dict[str, Any],
    ) -> List[str]:
        text = user_input or ""
        if any(keyword in text for keyword in ["整体汇总", "汇总值", "合计", "总计", "不分组", "不拆分"]):
            return []

        mandatory = []
        for role, field_name in (("本端", "本端"), ("对端", "对端")):
            value = attributes.get(field_name)
            if endpoint_has_multiple_values(value) and not _is_scope_filter_collection(value):
                mandatory.append(endpoint_field_label(role, value))
        mandatory.extend(
            _combination_grouping_dimensions(attributes.get("流量组合") or [])
        )
        return mandatory

    def infer(self, user_input: str, attributes: Dict[str, Any]) -> Dict[str, Any]:
        candidates = build_grouping_candidates(attributes)
        if not candidates:
            return {"dimensions": [], "source": "none", "confidence": 1.0, "reason": "没有复数分组候选"}
        mandatory_dimensions = self._mandatory_endpoint_dimensions(user_input, attributes)

        prompt = GROUPING_PROMPT.format(
            user_input=user_input or "",
            attributes=json.dumps(attributes or {}, ensure_ascii=False),
            candidates=json.dumps(candidates, ensure_ascii=False),
        )
        try:
            raw = self.llm_call(
                [{"role": "user", "content": prompt}],
                model_name=self.model_name,
                api_key=self.api_key,
                temperature=0,
            )
            parsed = safe_json_loads(raw)
        except Exception as exc:
            log.warning("分组维度模型调用失败，使用规则回退：%s", exc)
            parsed = None

        if isinstance(parsed, dict) and isinstance(parsed.get("dimensions"), list):
            dimensions = [
                str(item).strip()
                for item in parsed["dimensions"]
                if str(item).strip() in candidates
            ]
            try:
                confidence = float(parsed.get("confidence", 0.0) or 0.0)
            except Exception:
                confidence = 0.0
            return {
                "dimensions": list(dict.fromkeys(mandatory_dimensions + dimensions)),
                "source": "llm",
                "confidence": max(0.0, min(1.0, confidence)),
                "reason": str(parsed.get("reason") or ""),
                "candidates": candidates,
                "mandatory_dimensions": mandatory_dimensions,
            }

        return {
            "dimensions": list(dict.fromkeys(
                mandatory_dimensions
                + self._rule_fallback(user_input, attributes, candidates)
            )),
            "source": "rule_fallback",
            "confidence": 0.7,
            "reason": "模型结果不可用，按复数端点和对比语义回退",
            "candidates": candidates,
            "mandatory_dimensions": mandatory_dimensions,
        }


def merge_grouping_expression(explicit_grouping: Any, dimensions: List[str]) -> str:
    explicit = _text(explicit_grouping)
    clauses = [item.strip() for item in re.split(r"[；;]", explicit) if item.strip()]
    explicit_clauses = []
    inferred_dimensions = []
    for clause in clauses:
        match = re.fullmatch(r"按(.+?)分组", clause)
        if match:
            inferred_dimensions.extend(
                item.strip()
                for item in re.split(r"[、,，]", match.group(1))
                if item.strip()
            )
        elif clause not in explicit_clauses:
            explicit_clauses.append(clause)
    inferred_dimensions.extend(
        dimension for dimension in dimensions if dimension and dimension != "流向"
    )
    inferred_dimensions = [
        dimension for dimension in inferred_dimensions if dimension != "流向"
    ]
    inferred_dimensions = list(dict.fromkeys(inferred_dimensions))
    if inferred_dimensions:
        explicit_clauses.append(f"按{'、'.join(inferred_dimensions)}分组")
    return "；".join(explicit_clauses)
