#!/usr/bin/env python
# -*- coding: utf-8 -*-
# fill_template_pipeline.py
"""
填充问题模板流水线：
- 输入：secondary_scene, third_scene, keywords, user_input, history, defaults.toml（可选）
- 处理：
    1. 规则抽取（rule_extract）
    2. LLM 抽取（llm_extract，调用 ChatTongyi）
    3. 合并决策（merge_extractions）
    4. 构建模板字段（使用合并结果或默认值）
    5. 生成完整问题并用 LLM 改写成 N 个相似问题（回退为规则改写）
- 输出： {"template_fields":..., "filled_question": "...", "rewrites": [...], "merged": ...}
"""

import os
import re
import json
from typing import List, Dict, Any, Callable
from config import CommonConfig
from service.query_dimension_service import endpoint_field_label
from utils.json_utils import safe_json_loads

try:
    import toml
except Exception:
    toml = None

try:
    from langchain_classic.chains import LLMChain
except ImportError:
    from langchain.chains import LLMChain

try:
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.prompts.chat import SystemMessagePromptTemplate, HumanMessagePromptTemplate
except ImportError:
    from langchain.prompts import ChatPromptTemplate
    from langchain.prompts.chat import SystemMessagePromptTemplate, HumanMessagePromptTemplate

from models import build_qwen_chain
log = CommonConfig.log
# -------------------------
# 内置默认（当 defaults.toml 不存在或缺项时）
# -------------------------
BUILTIN_DEFAULTS = {
    "time": {"default": "近一个月"},
    "direction": {"default": ["流入", "流出"]},
    "speed_unit": {"default": "Gbps"},
    "requirement_defaults": {
        "aggregation": "按均值统计",
        "breakdown": "按类型进行细分统计"
    },
    "type_defaults": {"source_type": "", "destination_type": ""},
    "rewrite": {"n": 1}
}

# 字段映射字典：将属性提取器的中文字段映射到模板的英文字段
FIELD_MAPPING = {
    "本端": "source",
    "对端": "destination",
    "本端业务类型": "source_type",
    "对端业务类型": "destination_type",
    "时间": "time_range",
    "分组方式": "grouping_expression",
    "剔除条件": "exclusion_expression",
    "流量组合": "traffic_combinations",
    "流向": "direction",
    "数据类型": "data_type",
    "流速单位": "speed_unit",
    "排名对象": "ranking_object",
    "排名数量": "ranking_count",
    "结算类型": "settlement_type",
    "路由端口查询": "router_port_query",
    "路由端口条件": "router_port_condition",
    "模糊匹配": "fuzzy_matching",
    "上行下行": "up_down"
}

# 地域关键词列表
LOCATION_KEYWORDS = [
    "浙江", "杭州", "宁波", "温州", "嘉兴", "湖州", "绍兴", "金华", "衢州", "舟山", "台州", "丽水",
    "广东", "广州", "深圳", "珠海", "汕头", "佛山", "韶关", "湛江", "肇庆", "江门", "茂名", "惠州", "梅州", "汕尾", "河源", "阳江", "清远", "东莞", "中山", "潮州", "揭阳", "云浮",
    "北京", "上海", "天津", "重庆", "江苏", "南京", "苏州", "无锡", "常州", "镇江", "南通", "扬州", "盐城", "徐州", "淮安", "连云港", "泰州", "宿迁",
    "福建", "福州", "厦门", "莆田", "三明", "泉州", "漳州", "南平", "龙岩", "宁德",
    "山东", "济南", "青岛", "淄博", "枣庄", "东营", "烟台", "潍坊", "济宁", "泰安", "威海", "日照", "临沂", "德州", "聊城", "滨州", "菏泽",
    "河南", "郑州", "开封", "洛阳", "平顶山", "安阳", "鹤壁", "新乡", "焦作", "濮阳", "许昌", "漯河", "三门峡", "南阳", "商丘", "信阳", "周口", "驻马店",
    "湖北", "武汉", "黄石", "十堰", "宜昌", "襄阳", "鄂州", "荆门", "孝感", "荆州", "黄冈", "咸宁", "随州", "恩施", "仙桃", "潜江", "天门", "神农架",
    "湖南", "长沙", "株洲", "湘潭", "衡阳", "邵阳", "岳阳", "常德", "张家界", "益阳", "郴州", "永州", "怀化", "娄底", "湘西",
    "省内", "省外", "本省", "外省", "各地市", "地市"
]

# 业务类型关键词列表（包含大小写变体）
BUSINESS_TYPE_KEYWORDS = ["IDC", "idc", "MAN", "城域网", "客户", "账号", "用户"]
# 注意："云"和"业务"不是具体的业务类型，而是通用词汇，不应该作为业务类型

def extract_geographic_info_and_business_type(text):
    """从文本中提取纯地域信息、业务类型和过滤条件，返回 (geographic_info, business_type, exclude_conditions)"""
    if not text:
        return "", "", ""
    if isinstance(text, list):
        text = "、".join([str(t) for t in text if t])
    if not isinstance(text, str):
        text = str(text)

    original_text = text

    # 首先提取过滤条件
    exclude_conditions = ""
    exclude_patterns = [r"剔除([^，。]*)", r"排除([^，。]*)", r"过滤([^，。]*)", r"不包含([^，。]*)"]
    for pattern in exclude_patterns:
        match = re.search(pattern, original_text)
        if match:
            exclude_conditions = match.group(1).strip()
            # 清理过滤条件：移除常见的流量相关词汇和助词
            exclude_conditions = re.sub(r'(流量|统计|分析|数据|的|了)$', '', exclude_conditions).strip()
            break

    # 移除过滤条件以处理剩余文本
    text = original_text
    for pattern in exclude_patterns:
        text = re.sub(pattern, "", text)

    # 提取业务类型
    business_types = []
    for business_type in BUSINESS_TYPE_KEYWORDS:
        if business_type in original_text:
            business_types.append(business_type)

    # 提取地域信息
    location_parts = []
    for keyword in LOCATION_KEYWORDS:
        if keyword in text:
            location_parts.append(keyword)

    # 如果找到地域信息，构建地域描述
    geographic_info = ""
    if location_parts:
        # 按出现顺序排序并去重
        sorted_parts = []
        for keyword in location_parts:
            if keyword not in sorted_parts:
                sorted_parts.append(keyword)

        # 构建地域描述
        if "浙江" in sorted_parts and "各地市" in sorted_parts:
            geographic_info = "浙江各地市"
        elif "浙江" in sorted_parts:
            geographic_info = "浙江"
        elif "广东" in sorted_parts and "各地市" in sorted_parts:
            geographic_info = "广东各地市"
        elif "广东" in sorted_parts:
            geographic_info = "广东"
        else:
            # 合并相邻的地域关键词
            merged_parts = []
            i = 0
            while i < len(sorted_parts):
                current = sorted_parts[i]
                # 检查是否可以与下一个关键词合并
                if i + 1 < len(sorted_parts) and (current + sorted_parts[i+1]) in text:
                    merged_parts.append(current + sorted_parts[i+1])
                    i += 2
                else:
                    merged_parts.append(current)
                    i += 1
            geographic_info = "，".join(merged_parts)

    # 如果没有明确的地域信息，从原始文本中提取（但移除业务类型）
    if not geographic_info:
        temp_text = text
        # 移除业务类型关键词
        for business_type in BUSINESS_TYPE_KEYWORDS:
            temp_text = temp_text.replace(business_type, "")
        # 清理多余的标点和空格
        temp_text = re.sub(r'[，,。、\s]+', '，', temp_text).strip('， ')
        geographic_info = temp_text if temp_text else ""

    # 处理业务类型
    business_type_str = ""
    if business_types:
        # 标准化业务类型（小写转大写，统一表示）
        standardized_types = []
        for bt in business_types:
            if bt.lower() == "idc":
                standardized_types.append("IDC")
            elif bt == "城域网":
                standardized_types.append("MAN")
            else:
                standardized_types.append(bt.upper() if bt.isupper() else bt)

        # 去重
        unique_types = list(set(standardized_types))

        # 优先保留IDC和MAN
        has_idc = any("IDC" in t for t in unique_types)
        has_man = any("MAN" in t for t in unique_types)

        if has_idc and has_man:
            business_type_str = "IDC+MAN"
        elif has_idc:
            business_type_str = "IDC"
        elif has_man:
            business_type_str = "MAN"
        else:
            business_type_str = "，".join(unique_types)

    return geographic_info, business_type_str, exclude_conditions

# -------------------------
# 工具：加载 toml 配置
# -------------------------
def load_defaults(path: str = "defaults.toml") -> Dict[str, Any]:
    cfg = {}
    if toml is not None and os.path.exists(path):
        try:
            cfg = toml.load(path)
            if not isinstance(cfg, dict):
                cfg = {}
        except Exception:
            cfg = {}
    merged = {}
    for k, v in BUILTIN_DEFAULTS.items():
        merged[k] = v.copy() if isinstance(v, dict) else v
    for k, v in (cfg.items() if isinstance(cfg, dict) else []):
        if isinstance(v, dict) and k in merged:
            merged[k].update(v)
        else:
            merged[k] = v
    return merged

# -------------------------
# 规则抽取：快速确定显式字段与证据（正则 / 关键词）
# -------------------------
IP_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
CIDR_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}/\d{1,2}\b")
UNIT_CANDIDATES = ["gbps", "mbps", "gb", "mb"]
AGG_KEYWORDS = {
    "按月聚合": ["按月", "每月", "月"],
    "按日聚合": ["按日", "每天", "日"],
    "按小时聚合": ["按小时", "小时"]
}
DIRECTION_KEYWORDS = {
    "流出": ["流出", "出省", "出口"],
    "流入": ["流入", "进省", "入口"],
    "流入流出": ["双向", "流入流出", "交互"]
}
TYPE_INDICATORS = ["IDC", "MAN", "客户", "账号", "用户"]
PROVINCE_NAMES = ["广东", "北京", "上海", "江苏", "浙江", "福建", "山东", "河南", "湖北", "湖南"]
LOCATION_HINT_KEYWORDS = PROVINCE_NAMES + ["广东城域网", "城域网", "IDC", "MAN"]
SOURCE_DIRECTION_KEYWORDS = ["源ip", "本端ip", "源地址", "本端地址", "源网段", "本端网段"]
DESTINATION_DIRECTION_KEYWORDS = ["目的ip", "目标ip", "目的地址", "目标地址", "目的网段", "目标网段"]
EXPECTED_MERGE_FIELDS = [
    "source",
    "destination",
    "source_type",
    "destination_type",
    "time_range",
    "grouping_expression",
    "exclusion_expression",
    "traffic_combinations",
    "direction",
    "data_type",
    "ranking_object",
    "ranking_count",
    "router_port_query",
    "router_port_condition",
]
REVERSE_FIELD_MAPPING = {value: key for key, value in FIELD_MAPPING.items()}


def _stringify_items(values: List[Any]) -> List[str]:
    return [str(item) for item in values if item]


def _coerce_history_value(value: Any) -> List[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return _stringify_items(value)
    if isinstance(value, dict):
        items = []
        keywords = value.get("keywords")
        if isinstance(keywords, list):
            items.extend(_stringify_items(keywords))
        for key in ("source", "destination"):
            endpoint_value = value.get(key)
            if isinstance(endpoint_value, list):
                items.extend(_stringify_items(endpoint_value))
            elif endpoint_value:
                items.append(str(endpoint_value))
        return items
    return []


def _flatten_history_texts(history: List[dict]) -> List[str]:
    history_texts = []
    for item in history or []:
        if not isinstance(item, dict):
            continue
        for value in item.values():
            history_texts.extend(_coerce_history_value(value))
    return history_texts


def _join_value(value: Any) -> str:
    if isinstance(value, list):
        return " ".join(_stringify_items(value))
    return str(value or "")


def _extract_history_endpoint(history: List[dict], attribute_key: str, fallback_key: str) -> str:
    for item in history or []:
        if not isinstance(item, dict):
            continue
        intermediate_result = item.get("intermediate_result")
        if not isinstance(intermediate_result, dict):
            continue
        attributes = intermediate_result.get("attributes")
        if isinstance(attributes, dict) and attributes.get(attribute_key):
            return _join_value(attributes.get(attribute_key))
        if intermediate_result.get(fallback_key):
            return _join_value(intermediate_result.get(fallback_key))
    return ""


def _extract_history_province(history: List[dict], keywords: List[str]) -> str:
    for text in _flatten_history_texts(history):
        for province in PROVINCE_NAMES:
            if province in text:
                return province
    for keyword in keywords or []:
        keyword_str = str(keyword)
        if keyword_str in PROVINCE_NAMES:
            return keyword_str
    return ""


def _set_extracted_field(result: Dict[str, Dict[str, Any]], field_name: str, value: Any, confidence: float, evidence: str) -> None:
    result["extracted"][field_name] = value
    result["confidence"][field_name] = confidence
    result["evidence"][field_name] = evidence


def _get_default_value(defaults: Dict[str, Any], path: List[str], fallback: Any = "") -> Any:
    current = defaults
    try:
        for key in path:
            current = current[key]
        return current
    except Exception:
        return fallback


def _get_mapped_extraction_value(result: Dict[str, Any], field_name: str) -> tuple[Any, float]:
    original_field = REVERSE_FIELD_MAPPING.get(field_name)
    extracted = result.get("extracted", {})
    confidence = result.get("confidence", {})

    if original_field and original_field in extracted:
        return extracted.get(original_field), float(confidence.get(original_field, 0.0) or 0.0)

    return extracted.get(field_name), float(confidence.get(field_name, 0.0) or 0.0)

def rule_extract(history: List[dict], user_input: str, keywords: List[str]) -> Dict[str, Any]:
    """
    返回结构：
    {
      "extracted": {field: value, ...},
      "confidence": {field: score, ...},
      "evidence": {field: "..." , ...}
    }
    """
    history_inputs = _flatten_history_texts(history)
    keyword_inputs = _stringify_items(keywords or [])
    log.debug("规则抽取输入: history=%s user_input=%s keywords=%s", history_inputs, user_input, keyword_inputs)
    # 合并所有文本信息，包括历史、用户输入和关键词
    all_text = " ".join(history_inputs + [user_input] + keyword_inputs)
    txt = all_text.lower()

    # 初始化结果
    res = {"extracted": {}, "confidence": {}, "evidence": {}}

    # 处理direction：检查流向，支持多流向返回列表
    directions = []

    # 1. 检查是否包含双向关键词
    if any(keyword in txt for keyword in ["双向", "流入流出", "交互"]):
        directions.extend(["流入", "流出"])

    # 2. 检查是否同时包含流入和流出关键词
    has_inflow = any(keyword in txt for keyword in ["流入", "进省", "入口"])
    has_outflow = any(keyword in txt for keyword in ["流出", "出省", "出口"])

    if has_inflow and has_outflow:
        directions.extend(["流入", "流出"])

    # 3. 检查单个流向关键词
    if has_inflow and "流入" not in directions:
        directions.append("流入")
    elif has_outflow and "流出" not in directions:
        directions.append("流出")

    # 4. 未明确流向时默认查询双向
    if not directions:
        directions.extend(["流入", "流出"])

    # 设置方向结果
    res["extracted"]["direction"] = directions
    res["confidence"]["direction"] = 0.9 if len(directions) > 1 else 0.8
    res["evidence"]["direction"] = f"matched:{', '.join(directions)}"

    # source/destination: 从用户输入和keywords中提取本端和目的端
    # 1. 首先从用户输入中提取
    user_input_lower = user_input.lower()

    # 处理包含"和"的句式，如"A和B交互流量统计"、"指定A和B交互流量统计"、"A和B流量统计"等
    if "和" in user_input and ("流量" in user_input_lower or "统计" in user_input_lower):
        # 提取"和"前后的内容
        parts = user_input.split("和")
        if len(parts) == 2:
            # 提取A部分
            a_part = parts[0].strip()
            # 移除"指定"等前缀
            if a_part.startswith("指定"):
                a_part = a_part[2:].strip()
            # 提取B部分
            b_part = parts[1].strip()
            # 移除"交互流量"、"交互流量统计"、"流量"、"统计"等后缀
            suffixes = ["交互流量", "交互流量统计", "流量", "统计", "情况", "分析", "报表"]
            for suffix in suffixes:
                if b_part.endswith(suffix):
                    b_part = b_part[:-len(suffix)].strip()
                    break

            # 智能判断本端和目的端
            # 检查是否有方向关键词
            direction = None
            for k, kws in DIRECTION_KEYWORDS.items():
                for kw in kws:
                    if kw in user_input_lower:
                        direction = k
                        break
                if direction:
                    break

            # 如果有方向关键词，将符合方向的作为本端或目的端
            if direction == "流出":
                res["extracted"]["source"] = a_part
                res["extracted"]["destination"] = b_part
            elif direction == "流入":
                res["extracted"]["source"] = b_part
                res["extracted"]["destination"] = a_part
            else:
                # 如果没有方向关键词，根据内容判断
                a_is_location = any(keyword in a_part for keyword in LOCATION_HINT_KEYWORDS)
                b_is_location = any(keyword in b_part for keyword in LOCATION_HINT_KEYWORDS)

                if a_is_location and b_is_location:
                    # 如果都是地域，将第一个作为本端，第二个作为目的端
                    res["extracted"]["source"] = a_part
                    res["extracted"]["destination"] = b_part
                elif a_is_location:
                    # 如果只有a是地域，将a作为本端
                    res["extracted"]["source"] = a_part
                    res["extracted"]["destination"] = b_part
                elif b_is_location:
                    # 如果只有b是地域，将b作为目的端
                    res["extracted"]["source"] = a_part
                    res["extracted"]["destination"] = b_part
                else:
                    # 其他情况，将两个都作为本端和目的端
                    res["extracted"]["source"] = [a_part, b_part]
                    res["extracted"]["destination"] = [a_part, b_part]

            _set_extracted_field(res, "source", res["extracted"]["source"], 0.8, f"和句式提取: {a_part}")
            _set_extracted_field(res, "destination", res["extracted"]["destination"], 0.8, f"和句式提取: {b_part}")

    # 2. 首先检查用户输入中是否包含IP地址或网段信息
    user_input_lower = user_input.lower()

    # 处理"网段是xxx"这种句式
    network_segment = None
    if "网段是" in user_input_lower:
        # 提取"网段是"后面的内容
        network_part = user_input_lower.split("网段是")[-1].strip()
        # 提取网段中的数字部分，支持完整和不完整网段格式
        network_match = re.search(r"\d{1,3}(?:\.\d{1,3}){1,3}", network_part)
        if network_match:
            network_segment = network_match.group(0)

    # 处理IP地址
    ip_pattern = r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    ip_matches = re.findall(ip_pattern, user_input)

    if network_segment:
        # 提取到网段信息
        # 检查是否有之前的本端信息（如"外省网段"）
        prev_source = _extract_history_endpoint(history, "本端", "source")

        # 如果有之前的本端信息（如"外省网段"），则结合生成新的本端（如"外省123.4.5网段"）
        if prev_source and "网段" in prev_source:
            new_source = re.sub(r"网段", f"{network_segment}网段", prev_source)
        else:
            new_source = f"{network_segment}网段"

        _set_extracted_field(res, "source", new_source, 1.0, f"网段句式提取: {new_source}")
    elif ip_matches:
        # 提取到IP地址
        ip_address = ip_matches[0]

        # 检查是否是"ip是xxx"或"IP是xxx"这样的句式
        if "ip是" in user_input_lower or "ip地址是" in user_input_lower:
            # 检查是否有之前的本端信息（如"广东IP"）
            province_info = _extract_history_province(history, keywords)

            # 如果有省份信息，将省份信息与IP地址结合作为本端
            if province_info:
                _set_extracted_field(res, "source", f"{province_info}的ip{ip_address}", 1.0, f"省份IP结合提取: {province_info}{ip_address}")
            else:
                # 否则直接将IP地址作为本端
                _set_extracted_field(res, "source", ip_address, 1.0, f"IP句式提取: {ip_address}")
        else:
            # 检查history和keywords中是否包含省份信息
            province_info = _extract_history_province(history, keywords)

            # 如果有省份信息，将省份信息与IP地址结合作为本端，格式优化为"省份的ipIP地址"
            if province_info:
                _set_extracted_field(res, "source", f"{province_info}的ip{ip_address}", 1.0, f"省份IP结合提取: {province_info}{ip_address}")
            else:
                # 否则直接将IP地址作为本端
                _set_extracted_field(res, "source", ip_address, 1.0, f"IP地址提取: {ip_address}")

    # 3. 如果没有提取到本端，检查是否有历史中的本端信息
    if not res["extracted"].get("source"):
        # 检查历史中的本端信息
        prev_source = _extract_history_endpoint(history, "本端", "source")

        if prev_source:
            _set_extracted_field(res, "source", prev_source, 0.8, f"历史本端提取: {prev_source}")

    # 4. 如果没有提取到目的端，检查是否有历史中的目的端信息
    if not res["extracted"].get("destination"):
        # 检查历史中的目的端信息
        prev_dest = _extract_history_endpoint(history, "对端", "destination")

        if prev_dest:
            _set_extracted_field(res, "destination", prev_dest, 0.8, f"历史目的端提取: {prev_dest}")

    # 4. 处理省内/省外流量情况，不要简单地将目标端设置为"本省+外省"，需要根据具体情况判断
    # 只有当问题明确要求统计省内省外都有的时候，才将目标端设置为"本省和外省"
    # 如果已经有明确的目的端，不要覆盖
    # 只有当没有明确的目的端时，才考虑设置为"本省和外省"
    if not res["extracted"].get("destination"):
        # 检查是否需要设置为"本省和外省"
        has_province_related = any(keyword in txt for keyword in ["省内", "省外", "本省", "外省"])
        if has_province_related:
            # 检查是否有明确的方向要求
            has_direction = False
            for k, kws in DIRECTION_KEYWORDS.items():
                for kw in kws:
                    if kw in txt:
                        has_direction = True
                        break
                if has_direction:
                    break

            # 检查是否是交互流量
            is_interactive = "交互" in txt

            # 检查是否有明确的地域目的端
            has_specific_destination = False
            # 检查历史中是否有明确的目的端
            for item in history:
                if isinstance(item, dict) and "intermediate_result" in item:
                    ir = item["intermediate_result"]
                    attributes = ir.get("attributes", {}) if isinstance(ir, dict) else {}
                    if isinstance(attributes, dict):
                        dest_val = attributes.get("对端")
                        if dest_val and dest_val != "":
                            has_specific_destination = True
                            break

            # 只有当没有明确的方向要求，且没有明确的地域目的端，或者包含"交互"关键词时，才将目标端设置为"本省和外省"
            if not has_specific_destination and (not has_direction or is_interactive):
                res["extracted"]["destination"] = "本省和外省"
                res["confidence"]["destination"] = 1.0
                res["evidence"]["destination"] = "省内/省外流量分析，目标端设置为本省和外省"

    # 5. IP/CIDR优先（仅设置本端，目标端如果已经是本省+外省则不覆盖）
    ipm = IP_RE.search(txt)
    if ipm:
        ipv = ipm.group(0)
        # 判断IP地址是本端还是目的端
        # 检查是否有"源IP"、"本端IP"、"源地址"等关键词
        if any(keyword in user_input_lower for keyword in SOURCE_DIRECTION_KEYWORDS):
            res["extracted"]["source"] = ipv
            res["confidence"]["source"] = max(res["confidence"].get("source", 0.0), 1.0)
            res["evidence"]["source"] = res["evidence"].get("source", "") + f";ip:{ipv}"
        # 检查是否有"目的IP"、"目标IP"、"目的地址"、"目标地址"等关键词
        elif any(keyword in user_input_lower for keyword in DESTINATION_DIRECTION_KEYWORDS):
            res["extracted"]["destination"] = ipv
            res["confidence"]["destination"] = max(res["confidence"].get("destination", 0.0), 1.0)
            res["evidence"]["destination"] = res["evidence"].get("destination", "") + f";ip:{ipv}"
        else:
            # 检查history中是否包含之前的本端信息
            has_prev_source = False
            prev_source = ""
            for item in history:
                for value in item.values():
                    if isinstance(value, dict) and 'source' in value and value['source']:
                        prev_source = value['source']
                        has_prev_source = True
                        break
                    elif isinstance(value, str):
                        # 从字符串中提取本端信息
                        source_match = re.search(r'source\s*:\s*["\']?([^"\']+)["\']?', value) or re.search(r'本端\s*:\s*["\']?([^"\']+)["\']?', value)
                        if source_match:
                            prev_source = source_match.group(1)
                            has_prev_source = True
                            break
                if has_prev_source:
                    break

            if has_prev_source and prev_source:
                # 如果有之前的本端信息，结合当前IP地址构建完整本端
                # 例如："外省网段" + "192.0.2.2" -> "外省192.0.2.2网段"
                new_source = re.sub(r'网段', f'{ipv}网段', str(prev_source))
                res["extracted"]["source"] = new_source
                res["confidence"]["source"] = max(res["confidence"].get("source", 0.0), 1.0)
                res["evidence"]["source"] = res["evidence"].get("source", "") + f";结合历史本端信息构建: {new_source}"
            else:
                # 如果没有明确的本端或目的端标识，检查是否已经有本端或目的端
                # 优先将IP地址设置为本端
                if not res["extracted"].get("source"):
                    res["extracted"]["source"] = ipv
                    res["confidence"]["source"] = max(res["confidence"].get("source", 0.0), 1.0)
                    res["evidence"]["source"] = res["evidence"].get("source", "") + f";ip:{ipv}"
                # 如果已经有本端，检查是否有IP关键词，如果有，替换本端为IP地址
                elif "ip" in user_input_lower and (res["extracted"]["source"] == "IP" or res["extracted"]["source"] == "ip"):
                    res["extracted"]["source"] = ipv
                    res["confidence"]["source"] = max(res["confidence"].get("source", 0.0), 1.0)
                    res["evidence"]["source"] = res["evidence"].get("source", "") + f";ip:{ipv}"
                # 只有当目标端未设置时，才将IP地址设为目标端
                # 如果目标端已经是本省+外省，则不覆盖
                elif not res["extracted"].get("destination"):
                    res["extracted"]["destination"] = ipv
                    res["confidence"]["destination"] = max(res["confidence"].get("destination", 0.0), 1.0)
                    res["evidence"]["destination"] = res["evidence"].get("destination", "") + f";ip:{ipv}"

    cidrm = CIDR_RE.search(txt)
    if cidrm:
        cidrv = cidrm.group(0)
        # 判断CIDR是本端还是目的端
        if any(keyword in user_input_lower for keyword in SOURCE_DIRECTION_KEYWORDS):
            res["extracted"]["source"] = cidrv
            res["confidence"]["source"] = max(res["confidence"].get("source", 0.0), 0.95)
            res["evidence"]["source"] = res["evidence"].get("source", "") + f";cidr:{cidrv}"
        elif any(keyword in user_input_lower for keyword in DESTINATION_DIRECTION_KEYWORDS):
            res["extracted"]["destination"] = cidrv
            res["confidence"]["destination"] = max(res["confidence"].get("destination", 0.0), 0.95)
            res["evidence"]["destination"] = res["evidence"].get("destination", "") + f";cidr:{cidrv}"
        else:
            if not res["extracted"].get("source"):
                res["extracted"]["source"] = cidrv
                res["confidence"]["source"] = max(res["confidence"].get("source", 0.0), 0.95)
                res["evidence"]["source"] = res["evidence"].get("source", "") + f";cidr:{cidrv}"
            elif not res["extracted"].get("destination"):
                res["extracted"]["destination"] = cidrv
                res["confidence"]["destination"] = max(res["confidence"].get("destination", 0.0), 0.95)
                res["evidence"]["destination"] = res["evidence"].get("destination", "") + f";cidr:{cidrv}"

    # direction：已经在开头统一处理，此处不再重复处理

    # time_range：优先匹配季度/年等表达，再匹配数字+单位
    time_text = None
    quarter_match = re.search(r"第(一|二|三|四|\d+)季度", all_text)
    if quarter_match:
        time_text = quarter_match.group(0)
    if not time_text:
        quarter_range = re.search(r"(\d+-\d+)季度", all_text)
        if quarter_range:
            time_text = quarter_range.group(0)
    if not time_text:
        rel_year = re.search(r"(最近|过去|近)(一|两|三|四|五|六|七|八|九|十|\d+)(个)?年", all_text)
        if rel_year:
            time_text = rel_year.group(0)
    if not time_text:
        rel_time = re.search(r"(最近|过去|近)(一|两|三|四|五|六|七|八|九|十|\d+)(个)?(天|日|周|星期|月|年)", all_text)
        if rel_time:
            time_text = rel_time.group(0)
    if not time_text:
        explicit_year = re.search(r"\d{4}年", all_text)
        if explicit_year:
            time_text = explicit_year.group(0)

    if time_text:
        res["extracted"]["time_range"] = time_text
        res["confidence"]["time_range"] = 0.9
        res["evidence"]["time_range"] = f"regex:{time_text}"
    else:
        m = re.search(r"(\d+)\s*(天|日|月|小时)", txt)
        if m:
            res["extracted"]["time_range"] = m.group(0)
            res["confidence"]["time_range"] = 0.9
            res["evidence"]["time_range"] = f"regex:{m.group(0)}"
        else:
            if "上月" in txt or "本月" in txt or "近一个月" in txt:
                res["extracted"]["time_range"] = "近一个月"
                res["confidence"]["time_range"] = 0.8
                res["evidence"]["time_range"] = "keyword month"

    grouping_match = re.search(
        r"按(?:月|月份|天|日|小时|时|季度|周)(?:统计|聚合|分组)?|"
        r"每(?:月|天|日|小时|季度|周)(?:统计|聚合)?|"
        r"逐(?:时|小时|天|日|月)(?:统计|聚合)?",
        current_input or "",
    )
    if grouping_match:
        grouping_expression = grouping_match.group(0)
        res["extracted"]["grouping_expression"] = grouping_expression
        res["confidence"]["grouping_expression"] = 0.95
        res["evidence"]["grouping_expression"] = f"matched:{grouping_expression}"

    res["extracted"]["data_type"] = "均值流速"
    res["confidence"]["data_type"] = 1.0
    res["evidence"]["data_type"] = "fixed"

    # speed unit
    for u in UNIT_CANDIDATES:
        if u in txt:
            res["extracted"]["speed_unit"] = u.upper()
            res["confidence"]["speed_unit"] = 0.9
            res["evidence"]["speed_unit"] = f"unit:{u}"
            break

    # types (IDC/MAN/客户/城域网)
    found_types = []

    # 先检查本端和目的端中是否包含特定类型
    source_str = str(res["extracted"].get("source", ""))
    destination_str = str(res["extracted"].get("destination", ""))

    # 检查本端业务类型
    source_types = []
    for t in TYPE_INDICATORS:
        if t.lower() in source_str.lower() or t.lower() in txt:
            source_types.append(t)
    # 检查是否包含城域网
    if "城域网" in source_str:
        source_types.append("城域网")

    # 检查目的端类型
    dest_types = []
    for t in TYPE_INDICATORS:
        if t.lower() in destination_str.lower() or t.lower() in txt:
            dest_types.append(t)
    # 检查是否包含城域网
    if "城域网" in destination_str:
        dest_types.append("城域网")

    # 移除重复类型
    source_types = list(set(source_types))
    dest_types = list(set(dest_types))

    # 设置本端业务类型
    if source_types:
        source_val = "和".join(source_types)
        res["extracted"]["source_type"] = source_val
        res["confidence"]["source_type"] = 0.8
        res["evidence"]["source_type"] = f"matched:{source_types}"

    # 设置目的端类型
    if dest_types:
        dest_val = "和".join(dest_types)
        res["extracted"]["destination_type"] = dest_val
        res["confidence"]["destination_type"] = 0.8
        res["evidence"]["destination_type"] = f"matched:{dest_types}"
    # 如果目的端是城域网但没有匹配到类型，设置为城域网
    elif "城域网" in destination_str:
        res["extracted"]["destination_type"] = "城域网"
        res["confidence"]["destination_type"] = 0.8
        res["evidence"]["destination_type"] = f"matched:城域网"

    # requirement2: 如果用户提到 '细分' 或 keywords 含 IDC/MAN，则构建 breakdown evidence
    # if "细分" in txt or any(k.upper() in ("IDC", "MAN") for k in (keywords or [])):
    #     # 简单说明，具体组合构建在后面填表阶段
    #     res["extracted"]["requirement2_evidence"] = "细分 or type keywords present"
    #     res["confidence"]["requirement2"] = 0.6

    return res

# -------------------------
# LLM 抽取：要求返回严格 JSON，包含 extracted/confidence/evidence
# -------------------------
def build_llm_extract_chain(api_key: str, model_name: str = None) -> LLMChain:
    system = """
你是结构化信息抽取助手。请基于下面给定的对话历史、当前输入、关键词和规则证据（rules_evidence）
从文本中抽取以下字段（如果没有请返回空字符串）：
-- source: 流量的发起方。应提取地理区域（省/地市）、客户名称/ID、账号、IP/网段等实体描述，不包含时间信息和业务类型。
-- destination: 流量的接收方。应提取地理区域（省/地市）、客户名称/ID、账号、IP/网段等实体描述，不包含时间信息和业务类型。
-- source_type: 本端业务类型
-- destination_type: 目的端业务类型
-- time: 时间范围，如"最近3天"、"2024.4.1到2024.5.31"等
-- grouping_expression: 用户原文中的时间分组表达，如“按月统计”“逐时”，必须原样返回
-- exclusion_expression: 用户原文中的剔除或不剔除分句，必须原样返回
-- direction: 流量方向（流入/流出）
-- data_type: 明确出现95峰值时返回“95峰值”，明确出现普通峰值时返回“峰值”，其他返回“均值流速”

请严格输出 JSON，格式：
{{
  "extracted": {{ "source":"", "destination":"", "source_type":"", "destination_type":"", "time":"", "grouping_expression":"", "exclusion_expression":"", "direction":"", "data_type":"均值流速" }},
  "confidence": {{ "source": 0.0, "destination": 0.0, "source_type": 0.0, "destination_type": 0.0, "time": 0.0, "grouping_expression": 0.0, "exclusion_expression": 0.0, "direction": 0.0, "data_type": 1.0 }},
  "evidence": {{ "source":"", "destination":"", "source_type":"", "destination_type":"", "time":"", "grouping_expression":"", "exclusion_expression":"", "direction":"", "data_type":"固定值" }}
}}
置信度范围 0-1，请在 evidence 中简要说明提取依据（引用 tokens/历史片段或规则证据）。
不要输出任何非 JSON 文本。
"""
    human = "对话历史: {history}\n当前输入: {current_input}\nkeywords: {keywords}\nrules_evidence: {rules_evidence}"
    prompt = ChatPromptTemplate.from_messages([
        SystemMessagePromptTemplate.from_template(system),
        HumanMessagePromptTemplate.from_template(human)
    ])
    return build_qwen_chain(prompt, api_key=api_key, model_name=model_name, temperature=0)

def llm_extract(api_key: str, history: List[str], user_input: str, keywords: List[str], rules_evidence: Dict[str, Any], model_name: str = None) -> Dict[str, Any]:
    chain = build_llm_extract_chain(api_key, model_name=model_name)
    rules_json = json.dumps(rules_evidence or {}, ensure_ascii=False)
    log.info(f"rules_json: {rules_json}")
    log.info(f"keywords: {keywords}")
    log.info(f"history: {history}")
    log.info(f"user_input: {user_input}")
    log.info(f"api_key: {api_key}")
    raw = chain.run(history=history, current_input=user_input or "", keywords=",".join(keywords or []), rules_evidence=rules_json)
    parsed = safe_json_loads(raw)
    if not parsed:
        return {"extracted": {}, "confidence": {}, "evidence": {}, "raw": raw}
    parsed["raw"] = raw
    return parsed

# -------------------------
# validators
# -------------------------
def is_valid_time(val: str) -> bool:
    if not val: return False
    if re.search(r"\d+", val): return True
    for w in ("月", "天", "日", "小时", "星期", "周", "年", "季度", "季"):
        if w in val:
            return True
    return False

def is_valid_direction(val: Any) -> bool:
    if isinstance(val, list):
        # 检查列表中的每个方向是否有效
        return all(item in ("流出", "流入", "双向", "流入流出") for item in val)
    elif isinstance(val, str):
        return val in ("流出", "流入", "双向", "流入流出")
    return False

def is_valid_type(val: str) -> bool:
    return bool(val)

VALIDATORS = {
    "source": lambda v: bool(v),
    "destination": lambda v: bool(v),
    "source_type": is_valid_type,
    "destination_type": is_valid_type,
    "time": is_valid_time,
    "grouping_expression": lambda v: True,
    "exclusion_expression": lambda v: True,
    "traffic_combinations": lambda v: True,
    "direction": lambda v: is_valid_direction(v) if v else True,  # allow empty
    "data_type": lambda v: bool(v),
}

# -------------------------
# 合并逻辑（同前）
# -------------------------
def merge_field(field_name: str, rule_val: Any, rule_conf: float, llm_val: Any, llm_conf: float, validate_fn: Callable[[Any], bool], thr_rule: float = 0.9, thr_llm: float = 0.7, delta: float = 0.15) -> Dict[str, Any]:
    rule_valid = bool(rule_val) and validate_fn(rule_val)
    llm_valid = bool(llm_val) and validate_fn(llm_val)

    if rule_valid and rule_conf >= thr_rule:
        return {"value": rule_val, "source": "rule", "confidence": rule_conf, "rule_val": rule_val, "llm_val": llm_val}
    if llm_valid and (llm_conf >= thr_llm and llm_conf > rule_conf + delta):
        return {"value": llm_val, "source": "llm", "confidence": llm_conf, "rule_val": rule_val, "llm_val": llm_val}
    if rule_valid and llm_valid:
        # 当置信度相同时，优先选择LLM值，因为LLM更能理解自然语言的语义
        if rule_conf == llm_conf:
            chosen = llm_val
        else:
            chosen = rule_val if rule_conf > llm_conf else llm_val
        return {"value": chosen, "source": "merged", "confidence": max(rule_conf, llm_conf), "rule_val": rule_val, "llm_val": llm_val}
    if rule_valid:
        return {"value": rule_val, "source": "rule", "confidence": rule_conf, "rule_val": rule_val, "llm_val": llm_val}
    if llm_valid:
        return {"value": llm_val, "source": "llm", "confidence": llm_conf, "rule_val": rule_val, "llm_val": llm_val}
    return {"value": None, "source": "none", "confidence": 0.0, "rule_val": rule_val, "llm_val": llm_val}

def merge_extractions(rule_res: Dict[str, Any],
                      llm_res: Dict[str, Any],
                      validators: Dict[str, Callable[[Any], bool]] = VALIDATORS,
                      thresholds: Dict[str, float] = None) -> Dict[str, Any]:
    """
    合并 rule_res 与 llm_res，改进点：
      - 如果 rule_val 和 llm_val 都为 None（双空），不把该字段计入需要澄清，
        后续由 defaults 填充。
      - 仍会在以下情形要求澄清：
        * 至少一方提供了值但合并后 value 为 None 或 confidence 很低；
        * 提供了冲突且置信度不足以决定时。
    返回和之前相同的结构。
    """
    thresholds = thresholds or {"thr_rule": 0.9, "thr_llm": 0.7, "delta": 0.15}
    fields = set()

    # 添加字段映射逻辑：将中文字段映射到英文字段
    def map_field_name(field_name: str) -> str:
        """将字段名映射到标准英文名"""
        return FIELD_MAPPING.get(field_name, field_name)

    # 收集所有字段，包括映射后的字段
    all_fields = set()

    # 处理rule_res中的字段
    for field_name in rule_res.get("extracted", {}).keys():
        mapped_name = map_field_name(field_name)
        all_fields.add(mapped_name)

    # 处理llm_res中的字段
    for field_name in llm_res.get("extracted", {}).keys():
        mapped_name = map_field_name(field_name)
        all_fields.add(mapped_name)

    # 添加预期的英文字段
    all_fields.update(EXPECTED_MERGE_FIELDS)

    merged = {}
    conflicts = {}
    needs_clarify = False
    clarify_items = []

    for f in all_fields:
        rule_val, rule_conf = _get_mapped_extraction_value(rule_res, f)
        llm_val, llm_conf = _get_mapped_extraction_value(llm_res, f)
        validate_fn = validators.get(f, lambda v: bool(v))

        merged_field = merge_field(f, rule_val, rule_conf, llm_val, llm_conf, validate_fn,
                                   thresholds["thr_rule"], thresholds["thr_llm"], thresholds["delta"])
        merged[f] = merged_field

        # 新判定逻辑：如果两路都没有提供值 -> 不触发澄清，
        # 后续由 defaults 填充。
        both_empty = (rule_val is None or rule_val == "") and (llm_val is None or llm_val == "")
        if both_empty:
            # skip adding to conflicts; allow defaults to fill later
            continue

        # 其余情况：如果合并后无值或置信度低，则需要澄清
        if merged_field["value"] is None or merged_field["confidence"] < 0.5:
            needs_clarify = True
            clarify_items.append({
                "field": f,
                "rule_val": rule_val,
                "rule_conf": rule_conf,
                "llm_val": llm_val,
                "llm_conf": llm_conf
            })
            conflicts[f] = merged_field

    clarify_prompt = ""
    if needs_clarify:
        items = [ci["field"] for ci in clarify_items]
        clarify_prompt = f"请补充或确认以下项: {', '.join(items)}。示例：本端填写IP或客户ID，时间区间填写如'近1个月'。"

    # 后处理：确保本端只包含地域信息，业务类型分离到 source_type。
    if "source" in merged:
        source_field = merged["source"]
        source_value = source_field.get("value", "")
        if source_value:
            # 提取纯地域信息和业务类型。
            geographic_info, business_type, _ = extract_geographic_info_and_business_type(source_value)

            # 更新本端字段（只包含地域信息）
            if geographic_info and geographic_info != source_value:
                source_field["value"] = geographic_info
                merged["source"] = source_field

            # 如果提取到业务类型，更新source_type字段
            if business_type and ("source_type" not in merged or not merged["source_type"].get("value")):
                merged["source_type"] = {
                    "value": business_type,
                    "source": "extracted_from_source",
                    "confidence": source_field.get("confidence", 0.8),
                    "rule_val": None,
                    "llm_val": None
                }

    return {
        "merged": merged,
        "conflicts": conflicts,
        "status": "needs_clarify" if needs_clarify else "ok",
        "clarify_prompt": clarify_prompt,
        "audit": {
            "rule_res": rule_res,
            "llm_res": llm_res
        }
    }


def build_template_fields_from_attributes(attributes: Dict[str, Any], secondary_scene: str, third_scene: str, keywords: List[str], defaults: Dict[str, Any]) -> Dict[str, Any]:
    """直接从属性提取器的结果构建模板字段，统一数据源

    Args:
        attributes: 属性提取器的结果字典
        secondary_scene: 二级场景
        third_scene: 三级场景
        keywords: 关键词列表
        defaults: 默认值配置

    Returns:
        模板字段字典
    """
    def normalize_text_value(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, str):
            return value.strip()
        if isinstance(value, (list, tuple, set)):
            return "、".join(str(item).strip() for item in value if str(item).strip())
        return str(value).strip()

    def get_attribute(key: str, default_value: Any = "") -> Any:
        """从属性提取器结果中获取属性值，如果为空则使用默认值"""
        value = attributes.get(key, "")
        legacy_key = {
            "本端业务类型": "本端类型",
            "对端业务类型": "对端类型",
        }.get(key)
        if not value and legacy_key:
            value = attributes.get(legacy_key, "")
        # 对于列表类型的属性，检查是否非空
        if isinstance(value, list) and value:
            return normalize_text_value(value)

        if value:
            return normalize_text_value(value)

        return default_value

    # 直接从属性提取器结果中获取字段值
    source = get_attribute("本端", _get_default_value(defaults, ["source", "default"], ""))
    raw_destination = attributes.get("对端", "")
    if raw_destination:
        destination = normalize_text_value(raw_destination)
    else:
        destination = ""
    source_type = get_attribute("本端业务类型", _get_default_value(defaults, ["type_defaults", "source_type"], ""))
    destination_type = get_attribute("对端业务类型", _get_default_value(defaults, ["type_defaults", "destination_type"], ""))
    time = get_attribute("时间", _get_default_value(defaults, ["time", "default"], BUILTIN_DEFAULTS["time"]["default"]))
    time_granularity = get_attribute("时间粒度", "")
    grouping_expression = get_attribute("分组方式", "")
    exclusion_expression = get_attribute("剔除条件", "")
    traffic_combinations = attributes.get("流量组合", [])
    router_port_query = bool(attributes.get("路由端口查询", False))
    single_endpoint_query = bool(attributes.get("单端查询", False))
    direction = attributes.get("流向")
    if not direction and not router_port_query and not single_endpoint_query:
        direction = _get_default_value(defaults, ["direction", "default"], ["流入", "流出"])
    data_type = get_attribute("数据类型", "均值流速")
    speed_unit = get_attribute("流速单位", "")
    ranking_object = get_attribute("排名对象", "")
    ranking_count = get_attribute("排名数量", "")
    return_fields = get_attribute("返回字段", "")
    supplementary_info = get_attribute("补充信息", "")
    settlement_type = get_attribute("结算类型", "")
    router_port_condition = get_attribute("路由端口条件", "")
    fuzzy_matching = get_attribute("模糊匹配", "")

    # 构建模板字段，只包含属性提取器的11个核心属性（移除上行下行）
    template_fields = {
        "secondary_scene": secondary_scene,
        "third_scene": third_scene,
        "keywords": keywords,
        # 属性提取器的11个核心属性
        "source": source,
        "destination": destination,
        "source_type": source_type,
        "destination_type": destination_type,
        "time": time,
        "time_granularity": time_granularity,
        "grouping_expression": grouping_expression,
        "exclusion_expression": exclusion_expression,
        "traffic_combinations": traffic_combinations,
        "direction": direction,
        "data_type": data_type,
        "speed_unit": speed_unit,
        "ranking_object": ranking_object,
        "ranking_count": ranking_count,
        "return_fields": return_fields,
        "supplementary_info": supplementary_info,
        "settlement_type": settlement_type,
        "single_endpoint_query": single_endpoint_query,
        "router_port_query": router_port_query,
        "router_port_condition": router_port_condition,
        "fuzzy_matching": fuzzy_matching,
    }
    return template_fields


def build_template_fields_from_merged(merged: Dict[str, Any], secondary_scene: str, third_scene: str, keywords: List[str], defaults: Dict[str, Any]) -> Dict[str, Any]:
    """保留原有函数用于兼容性"""
    m = merged.get("merged", {})
    def get_field(key: str, default_path: List[str], fallback: Any = ""):
        value = m.get(key, {}).get("value")
        if value:
            return value

        original_field = REVERSE_FIELD_MAPPING.get(key)
        if original_field:
            value = m.get(original_field, {}).get("value")
            if value:
                return value

        return _get_default_value(defaults, default_path, fallback)

    # 提取模板所需的核心字段，与属性提取器保持一致
    # 使用属性提取器的11个核心属性（移除上行下行）
    source = get_field("source", ["source"], "")
    destination = get_field("destination", ["destination"], "")
    source_type = get_field("source_type", ["type_defaults", "source_type"], "")
    destination_type = get_field("destination_type", ["type_defaults", "destination_type"], "")
    time_range = get_field("time_range", ["time", "default"], BUILTIN_DEFAULTS["time"]["default"])
    time_granularity = get_field("time_granularity", [], "")
    grouping_expression = get_field("grouping_expression", [], "")
    exclusion_expression = get_field("exclusion_expression", [], "")
    traffic_combinations = get_field("traffic_combinations", [], [])
    direction = get_field("direction", ["direction", "default"], ["流入", "流出"])
    data_type = get_field("data_type", [], "均值流速")
    ranking_object = get_field("ranking_object", [], "")
    ranking_count = get_field("ranking_count", [], "")
    supplementary_info = get_field("supplementary_info", [], "")
    settlement_type = get_field("settlement_type", [], "")
    router_port_query = bool(get_field("router_port_query", [], False))
    router_port_condition = get_field("router_port_condition", [], "")

    # 构建模板字段，只包含属性提取器的11个核心属性（移除上行下行）
    template_fields = {
        "secondary_scene": secondary_scene,
        "third_scene": third_scene,
        "keywords": keywords,
        # 属性提取器的11个核心属性
        "source": source,
        "destination": destination,
        "source_type": source_type,
        "destination_type": destination_type,
        "time": time_range,  # 使用time_range作为时间属性
        "time_granularity": time_granularity,
        "grouping_expression": grouping_expression,
        "exclusion_expression": exclusion_expression,
        "traffic_combinations": traffic_combinations,
        "direction": direction,
        "data_type": data_type,
        "ranking_object": ranking_object,
        "ranking_count": ranking_count,
        "supplementary_info": supplementary_info,
        "settlement_type": settlement_type,
        "router_port_query": router_port_query,
        "router_port_condition": router_port_condition,
    }
    return template_fields


def _parse_json_list_text(value: Any) -> List[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]

    if not isinstance(value, str):
        return []

    parsed = safe_json_loads(value)
    if isinstance(parsed, list):
        return [str(item).strip() for item in parsed if str(item).strip()]

    return []


def _format_type_for_question(value: Any) -> str:
    if isinstance(value, list):
        value = "、".join(str(item).strip() for item in value if str(item).strip())
    formatted = str(value or "").strip().replace("IDC+MAN", "IDC和MAN")
    if "、" not in formatted:
        return formatted
    parts = []
    for part in formatted.split("、"):
        part = part.strip()
        if part and part not in parts:
            parts.append(part)
    return "、".join(parts)


def _format_combination_type(value: Any) -> str:
    """组合关系保留 IDC+MAN 原始口径，避免改写成普通并列关系。"""
    if isinstance(value, list):
        return "、".join(str(item).strip() for item in value if str(item).strip())
    return str(value or "").strip()


def _append_combination_type(endpoint: str, business_type: str) -> str:
    if not business_type:
        return endpoint
    endpoint_upper = endpoint.upper()
    type_upper = business_type.upper()
    aliases = {
        "MAN": ("MAN", "城域网"),
        "IDC": ("IDC",),
        "专线": ("专线",),
        "IDC+MAN": ("IDC+MAN", "IDC和MAN"),
    }
    if any(alias.upper() in endpoint_upper for alias in aliases.get(type_upper, (business_type,))):
        return endpoint
    return f"{endpoint}{business_type}"


def _format_direction_for_question(value: Any) -> str:
    directions = _parse_json_list_text(value)
    if directions:
        unique_directions = []
        for direction in directions:
            if direction not in unique_directions:
                unique_directions.append(direction)
        return "和".join(unique_directions) if len(unique_directions) <= 2 else "、".join(unique_directions)
    return str(value or "").strip()


def _format_exclude_conditions_for_question(value: Any) -> str:
    conditions = _parse_json_list_text(value)
    if conditions:
        expression = "、".join(conditions)
    else:
        expression = str(value or "").strip()
    if not expression:
        return ""
    if re.search(r"(?:^|[；;，,])\s*(?:本端|对端)", expression):
        return expression
    return f"本端{expression}；对端{expression}"


def _format_condition_value(value: Any) -> str:
    if isinstance(value, (list, tuple, set)):
        return "、".join(str(item).strip() for item in value if str(item).strip())
    return str(value or "").strip()


def _format_endpoint_section(role: str, value: Any) -> str:
    endpoint = _format_condition_value(value)
    label = endpoint_field_label(role, endpoint)
    display_value = endpoint
    if label.endswith("客户"):
        display_value = re.sub(r"^客户(?!id|ID|下|\d)", "", display_value).strip()
    return f"{label}：{display_value}"


def _format_time_granularity_for_dsl(value: Any) -> str:
    granularity = _format_condition_value(value)
    return re.sub(
        r"^时间粒度\s*(?:是|为|:|：|=)?\s*",
        "",
        granularity,
    ).strip()


def _is_time_grouping_expression(value: Any) -> bool:
    grouping = _format_condition_value(value)
    return bool(
        re.search(
            r"时间粒度|按(?:月|月份|天|日|小时|时|季度|周)|"
            r"每(?:月|天|日|小时|季度|周)|逐(?:时|小时|天|日|月)|"
            r"(?:月|日|天|小时)均",
            grouping,
        )
    )


def _strip_time_grouping_clauses(value: Any) -> str:
    """过滤旧时间分组和流向分组，保留可执行的业务维度分组。"""
    grouping = _format_condition_value(value)
    if not grouping:
        return ""
    cleaned_clauses = []
    for clause in re.split(r"[；;]", grouping):
        clause = clause.strip()
        if not clause or _is_time_grouping_expression(clause):
            continue
        match = re.fullmatch(r"按(.+?)分组", clause)
        if match:
            dimensions = [
                item.strip()
                for item in re.split(r"[、,，]", match.group(1))
                if item.strip() and item.strip() != "流向"
            ]
            if dimensions:
                cleaned_clauses.append(f"按{'、'.join(dimensions)}分组")
            continue
        cleaned_clauses.append(clause)
    return "；".join(cleaned_clauses)


def _build_traffic_combination_section(traffic_combinations: List[Any]) -> str:
    combination_items = []
    for item in traffic_combinations:
        if not isinstance(item, dict):
            continue

        destination = _format_condition_value(item.get("对端"))
        direction = _format_direction_for_question(item.get("流向"))
        combination_source = _format_condition_value(item.get("本端"))
        combination_source_type = _format_combination_type(item.get("本端业务类型"))
        combination_destination_type = _format_combination_type(item.get("对端业务类型"))

        source_side = combination_source or "本端"
        source_side = _append_combination_type(
            source_side,
            combination_source_type,
        )

        destination_side = destination or "对端"
        destination_side = _append_combination_type(
            destination_side,
            combination_destination_type,
        )

        if direction == "流入":
            combination_items.append(f"{destination_side}流入到{source_side}")
        elif direction == "流出":
            combination_items.append(f"{source_side}流出到{destination_side}")
        elif direction:
            combination_items.append(
                f"{source_side}到{destination_side}，流向为{direction}"
            )
        else:
            combination_items.append(f"{source_side}到{destination_side}")
    return f"分别统计{'、'.join(combination_items)}" if combination_items else ""


def _combination_has_multiple_types(
    traffic_combinations: List[Any],
    field_name: str,
) -> bool:
    values = {
        _format_combination_type(item.get(field_name))
        for item in traffic_combinations
        if isinstance(item, dict) and _format_combination_type(item.get(field_name))
    }
    return len(values) > 1


def _has_traffic_combination_template(traffic_combinations: List[Any]) -> bool:
    valid_items = [item for item in traffic_combinations if isinstance(item, dict)]
    return bool(
        valid_items
        and any(
            _format_condition_value(item.get("本端"))
            or _format_combination_type(item.get("本端业务类型"))
            or _format_condition_value(item.get("对端"))
            or _format_combination_type(item.get("对端业务类型"))
            or _format_direction_for_question(item.get("流向"))
            for item in valid_items
        )
    )


def _format_time_granularity_for_natural_question(value: Any) -> str:
    granularity = _format_time_granularity_for_dsl(value)
    return {
        "月": "按月",
        "天": "按天",
        "逐时": "每小时",
        "季度": "按季度",
    }.get(granularity, f"按{granularity}" if granularity else "")


def _base_region_for_combination(value: Any) -> str:
    source = _format_condition_value(value)
    return re.sub(r"(?:全部|所有|各个|各)?地市$", "", source).strip() or source


def _natural_destination(value: Any) -> str:
    return {
        "省外": "外省",
        "省内": "省内",
    }.get(_format_condition_value(value), _format_condition_value(value))


def _should_compact_combination_subject(
    source: str,
    traffic_combinations: List[Any],
) -> bool:
    if not source or len(traffic_combinations) < 2:
        return False
    valid_items = [item for item in traffic_combinations if isinstance(item, dict)]
    if len(valid_items) != len(traffic_combinations):
        return False
    return all(
        not _format_condition_value(item.get("本端"))
        and not _format_combination_type(item.get("本端业务类型"))
        and not _format_combination_type(item.get("对端业务类型"))
        and _format_condition_value(item.get("对端"))
        and _format_direction_for_question(item.get("流向"))
        for item in valid_items
    )


def _build_traffic_combination_natural_question(
    template_fields: Dict[str, Any],
    traffic_combinations: List[Any],
) -> str:
    source = _format_condition_value(template_fields.get("source"))
    source_base = _base_region_for_combination(source)
    time_range = _format_condition_value(template_fields.get("time"))
    granularity = _format_time_granularity_for_natural_question(
        template_fields.get("time_granularity")
    )
    data_type = _format_condition_value(template_fields.get("data_type")) or "均值流速"

    breakdown_items = []
    compact_subject = _should_compact_combination_subject(source, traffic_combinations)
    for item in traffic_combinations:
        source_type = _format_combination_type(item.get("本端业务类型"))
        destination = _natural_destination(item.get("对端"))
        destination_type = _format_combination_type(item.get("对端业务类型"))
        direction = _format_direction_for_question(item.get("流向"))
        if compact_subject:
            breakdown_items.append(f"{destination}{direction}")
            continue
        source_side = _append_combination_type(source_base, source_type)
        destination_side = _append_combination_type(destination, destination_type)
        if direction == "流入":
            breakdown_items.append(f"{destination_side}流入{source_side}")
        else:
            breakdown_items.append(f"{source_side}{direction}{destination_side}")

    lead = f"查询{time_range}" if time_range else "查询"
    if granularity:
        lead += f"{granularity}统计"
    combination_text = "、".join(item for item in breakdown_items if item)
    if compact_subject:
        supplementary_info = _format_condition_value(
            template_fields.get("supplementary_info")
        )
        suffix = supplementary_info if supplementary_info else ""
        return (
            f"{lead}{source}的{combination_text}{data_type}{suffix}。"
            "其中细分场景为列。"
        )
    return f"{lead}{combination_text}的{data_type}。其中细分场景为列。"


def _is_settlement_template(template_fields: Dict[str, Any]) -> bool:
    return_fields = _format_condition_value(template_fields.get("return_fields"))
    settlement_type = _format_condition_value(template_fields.get("settlement_type"))
    return bool(settlement_type or "结算" in return_fields)


def _build_settlement_question(template_fields: Dict[str, Any]) -> str:
    time_range = _format_condition_value(template_fields.get("time"))
    source = _format_condition_value(template_fields.get("source"))
    destination = _format_condition_value(template_fields.get("destination"))
    settlement_scope = source or destination
    exclusion_expression = _format_condition_value(
        template_fields.get("exclusion_expression")
    )
    settlement_type = _format_condition_value(template_fields.get("settlement_type"))

    question = f"查询{time_range}" if time_range else "查询"
    if exclusion_expression:
        if exclusion_expression.startswith(("不", "无需", "无须", "不用")):
            question += f"{exclusion_expression}的"
        else:
            question += f"{exclusion_expression}后"
    if settlement_scope:
        question += settlement_scope
    question += "结算详情数据"
    if settlement_type:
        question += f"，结算类型：{settlement_type}"
    return question


def build_filled_question(template_fields: Dict[str, Any]) -> str:
    """按固定业务查询 DSL 生成稳定、可供下游识别的标准问题。"""
    source = _format_condition_value(template_fields.get("source"))
    destination = _format_condition_value(template_fields.get("destination"))
    source_type = _format_type_for_question(template_fields.get("source_type"))
    destination_type = _format_type_for_question(template_fields.get("destination_type"))
    time_range = _format_condition_value(template_fields.get("time"))
    time_granularity = _format_time_granularity_for_dsl(
        template_fields.get("time_granularity")
    )
    raw_grouping_expression = template_fields.get("grouping_expression")
    grouping_expression = _strip_time_grouping_clauses(raw_grouping_expression)
    exclusion_expression = _format_exclude_conditions_for_question(
        template_fields.get("exclusion_expression")
    )
    traffic_combinations = template_fields.get("traffic_combinations") or []
    direction = _format_direction_for_question(template_fields.get("direction"))
    data_type = _format_condition_value(template_fields.get("data_type")) or "均值流速"
    speed_unit = _format_condition_value(template_fields.get("speed_unit"))
    ranking_object = _format_condition_value(template_fields.get("ranking_object"))
    ranking_count = _format_condition_value(template_fields.get("ranking_count"))
    return_fields = _format_condition_value(template_fields.get("return_fields"))
    supplementary_info = _format_condition_value(template_fields.get("supplementary_info"))
    settlement_type = _format_condition_value(template_fields.get("settlement_type"))
    router_port_query = bool(template_fields.get("router_port_query"))
    router_port_condition = _format_condition_value(template_fields.get("router_port_condition"))
    fuzzy_matching = _format_condition_value(template_fields.get("fuzzy_matching"))

    if _is_settlement_template(template_fields):
        template_result = _build_settlement_question(template_fields)
        log.info(f"构建结算专用问题: {template_result}")
        return template_result

    if _has_traffic_combination_template(traffic_combinations):
        template_result = _build_traffic_combination_natural_question(
            template_fields,
            traffic_combinations,
        )
        log.info(f"构建流量组合自然语言问题: {template_result}")
        return template_result

    if router_port_query:
        grouping_expression = "按路由器IP、路由器端口"

    endpoint_sections = []
    if source:
        endpoint_sections.append(_format_endpoint_section("本端", source))
    if destination and not traffic_combinations:
        endpoint_sections.append(_format_endpoint_section("对端", destination))
    if source_type and not _combination_has_multiple_types(
        traffic_combinations,
        "本端业务类型",
    ):
        endpoint_sections.append(f"本端业务类型：{source_type}")
    if destination_type and not _combination_has_multiple_types(
        traffic_combinations,
        "对端业务类型",
    ):
        endpoint_sections.append(f"对端业务类型：{destination_type}")

    traffic_combination_section = _build_traffic_combination_section(
        traffic_combinations
    )

    filter_conditions = []
    combination_directions = [
        _format_direction_for_question(item.get("流向"))
        for item in traffic_combinations
        if isinstance(item, dict) and _format_direction_for_question(item.get("流向"))
    ]
    common_combination_direction = (
        combination_directions[0]
        if combination_directions
        and all(item_direction == combination_directions[0] for item_direction in combination_directions)
        else ""
    )
    if direction and not traffic_combinations:
        filter_conditions.append(f"流向={direction}")
    elif common_combination_direction:
        filter_conditions.append(f"流向={common_combination_direction}")
    combination_destinations = [
        _format_condition_value(item.get("对端"))
        for item in traffic_combinations
        if isinstance(item, dict) and _format_condition_value(item.get("对端"))
    ]
    only_cross_province = (
        destination in {"省外", "外省", "省际", "跨省"}
        if not combination_destinations
        else all(
            combination_destination in {"省外", "外省", "省际", "跨省"}
            for combination_destination in combination_destinations
        )
    )
    if only_cross_province:
        filter_conditions.append("仅保留跨省流量")
    if exclusion_expression:
        filter_conditions.append(exclusion_expression)
    if fuzzy_matching and fuzzy_matching.lower() not in {"false", "否", "0"}:
        filter_conditions.append(f"模糊匹配={fuzzy_matching}")
    if router_port_query and router_port_condition:
        filter_conditions.insert(0, router_port_condition)

    metric_value = (
        data_type
        if traffic_combinations
        else f"{data_type}（{speed_unit}）"
        if speed_unit
        else data_type
    )
    metric_definition = (
        f"路由器IP、路由器端口、{metric_value}"
        if router_port_query
        else
        f"{ranking_object}及其{metric_value}"
        if ranking_object
        else metric_value
    )
    sections = [
        f"统计周期：{time_range}" if time_range else "",
        f"时间粒度：{time_granularity}" if time_granularity else "",
        f"分组方式：{grouping_expression}" if grouping_expression else "",
        *endpoint_sections,
        f"流量组合：{traffic_combination_section}" if traffic_combination_section else "",
        f"指标定义：{metric_definition}",
        f"返回字段：{return_fields}" if return_fields else "",
        f"排序方式：按{data_type}降序" if ranking_object else "",
        f"返回数量：{ranking_count}" if ranking_count else "",
        f"过滤条件：{'；'.join(filter_conditions)}" if filter_conditions else "",
        supplementary_info,
    ]

    template_result = "；".join(section for section in sections if section)
    log.info(f"构建模板结果: {template_result}")
    return template_result

# -------------------------
# 改写：调用 LLM（或本地回退）
# -------------------------
def build_rewrite_chain(api_key: str, model_name: str = None) -> LLMChain:
    prompt = ChatPromptTemplate.from_messages([
        SystemMessagePromptTemplate.from_template(
            "你是一个专业的网络流量数据分析问句改写助手。请根据原问题生成表达通顺、符合text2sql要求的改写句子。\n\n"
            "## 关键属性说明：\n"
            "1. **时间范围**：查询的时间段，如'过去两个月'、'近一周'等\n"
            "2. **本端和对端**：本端通常来自用户权限所在范围，对端为另一端\n"
            "3. **本端业务类型和对端业务类型**：业务类型，如'IDC'、'城域网'等\n"
            "4. **流量单位**：数据单位，如'Gbps'\n"
            "5. **分组方式**：用户原文中的时间分组表达，如'按月统计'、'逐时'，必须原样保留\n"
            "6. **剔除条件**：用户原文中的剔除或不剔除分句，必须原样保留\n"
            "7. **流量方向**：流入或流出\n\n"
            "## 改写要求：\n"
            "- 保持原问题的所有属性和逻辑关系\n"
            "- 数据类型必须保留原问题中的“95峰值”或“峰值”；未明确时使用“均值流速”\n"
            "- 分组方式必须逐字保留，不得改写为“时间粒度”\n"
            "- 剔除条件必须逐字保留，不得改变肯定或否定含义\n"
            "- 使句子更自然流畅，但不要改变原意\n"
            "- 符合数据库查询语句的自然语言表达\n\n"
            "请严格输出 JSON：{{\"rewrites\": [\"..\",\"..\",\"..\"]}}，不要输出任何多余文本。"
        ),
        HumanMessagePromptTemplate.from_template("原问题: {filled_question}")
    ])
    return build_qwen_chain(prompt, api_key=api_key, model_name=model_name, temperature=0.2)

def local_rewrites(fq: str, n: int = 3) -> List[str]:
    rew = []
    rew.append(re.sub(r"^查询(.+?)，", r"\1内，请帮我查询", fq, count=1))
    rew.append(fq.replace("查询", "请查询").replace("要求", "并且要求"))
    rew.append(fq.replace("类型限制", "仅限类型为").replace("流速单位", "单位为"))
    return rew[:n]

def rewrite_filled_question(api_key: str, filled_question: str, n: int = 3, model_name: str = None) -> List[str]:
    log.info(f"原问题: {filled_question}")
    try:
        chain = build_rewrite_chain(api_key, model_name=model_name)
        raw = chain.run(filled_question=filled_question)
        parsed = safe_json_loads(raw)
        if parsed and isinstance(parsed.get("rewrites"), list):
            ret = [str(s).strip() for s in parsed["rewrites"][:n] if s]
            if len(ret) >= 1:
                return ret[:n]
    except Exception:
        pass
    # fallback
    return local_rewrites(filled_question, n=n)


def build_output_questions(filled_question: str, rewritten_questions: List[str], n: int) -> List[str]:
    """将模板原句放在首位，后续再拼接去重后的改写结果。"""
    questions = []

    if filled_question:
        questions.append(str(filled_question).strip())

    for question in rewritten_questions or []:
        normalized = str(question).strip()
        if normalized and normalized not in questions:
            questions.append(normalized)
        if len(questions) >= n:
            break

    return questions[:n]

# -------------------------
# 主函数：将以上步骤串起来
# -------------------------
def fill_template_pipeline(
    api_key: str,
    secondary_scene: str,
    third_scene: str,
    keywords: List[str],
    user_input: str,
    history: List[dict],
    defaults_path: str = "defaults.toml",
    n_rewrites: int = None,
    model_name: str = None
) -> Dict[str, Any]:
    """
    返回：
    {
      "template_fields": {...},
      "filled_question": "...",
      "rewrites": [...],
      "merged": {...}  # 合并 audit 信息
    }
    """
    defaults = load_defaults(defaults_path)
    if n_rewrites is None:
        n_rewrites = defaults.get("rewrite", {}).get("n", BUILTIN_DEFAULTS["rewrite"]["n"])

    # 1) 规则抽取
    rule_res = rule_extract(history, user_input, keywords)
    log.info(f"规则抽取结果: {rule_res}")

    # 2) LLM 抽取（把 rules_evidence 传入，帮助 LLM 校验）
    rules_evidence = {
        "rule_extracted": rule_res.get("extracted", {}),
        "rule_evidence": rule_res.get("evidence", {})
    }
    llm_res = llm_extract(api_key, history, user_input, keywords, rules_evidence, model_name=model_name)
    log.info(f"LLM抽取结果: {llm_res}")

    # 3) 合并
    merged = merge_extractions(rule_res, llm_res)
    log.info(f"合并结果: {merged}")

    # 如果需要澄清，直接返回澄清提示与中间结果（source/destination）
    if merged.get("status") != "ok":
        # 从merged中获取本端和目的端
        src = merged.get("merged", {}).get("source", {}).get("value")
        dst = merged.get("merged", {}).get("destination", {}).get("value")

        # 如果本端或目的端为空，使用默认值
        if not src:
            # 从用户输入和keywords中提取合理的本端，避免使用无关的IP地址
            src = ""
        if not dst:
            # 从用户输入和keywords中提取合理的目的端，避免使用无关的IP地址
            dst = ""

        # 过滤keywords，移除无关的IP地址
        filtered_keywords = []
        for kw in keywords:
            if kw:
                kw_str = str(kw)
                # 检查是否是IP地址，如果是则跳过
                if not ("172." in kw_str or "192." in kw_str or "10." in kw_str or "127." in kw_str):
                    filtered_keywords.append(kw_str)

        return {
            "status_code": 202,
            "secondary_scene": secondary_scene,
            "third_scene": third_scene,
            "intermediate_result": {"keywords": filtered_keywords, "source": src or "", "destination": dst or ""},
            "prompt": merged.get("clarify_prompt", "请补充或确认关键信息"),
            "merged": merged
        }

    # 4) 构建模板字段（使用合并结果或 defaults）
    template_fields = build_template_fields_from_merged(merged, secondary_scene, third_scene, keywords, defaults)

    # 5) 生成 filled_question
    filled_question = build_filled_question(template_fields)
    log.info(f"构建模板结果: {filled_question}")

    # 6) 仅在需要额外候选时调用模型改写；主链路单条输出保持确定性。
    extra_rewrite_count = max(n_rewrites - 1, 0)
    rewritten_questions = []
    if extra_rewrite_count:
        rewritten_questions = rewrite_filled_question(
            api_key,
            filled_question,
            n=extra_rewrite_count,
            model_name=model_name,
        )
    rewrites = build_output_questions(filled_question, rewritten_questions, n_rewrites)

    # 7) 输出
    return {
        "status_code": 200,
        "secondary_scene": secondary_scene,
        "third_scene": third_scene,
        "template_fields": template_fields,
        "filled_question": filled_question,
        "rewrites": rewrites,
        "merged": merged
    }


def fill_template_pipeline_from_attributes(
    attributes: Dict[str, Any],
    secondary_scene: str,
    third_scene: str,
    keywords: List[str],
    defaults_path: str = "defaults.toml",
    n_rewrites: int = None,
    api_key: str = "",
    model_name: str = None
) -> Dict[str, Any]:
    """直接从属性提取器的结果构建模板，统一数据源

    返回：
    {
      "template_fields": {...},
      "filled_question": "...",
      "rewrites": [...],
      "status_code": 200
    }
    """
    defaults = load_defaults(defaults_path)
    if n_rewrites is None:
        n_rewrites = defaults.get("rewrite", {}).get("n", BUILTIN_DEFAULTS["rewrite"]["n"])

    # 记录属性提取器的结果
    log.info(f"属性提取器结果: {attributes}")

    # 1) 直接从属性提取器结果构建模板字段
    template_fields = build_template_fields_from_attributes(attributes, secondary_scene, third_scene, keywords, defaults)
    log.info(f"构建的模板字段: {template_fields}")

    # 2) 生成 filled_question
    filled_question = build_filled_question(template_fields)
    log.info(f"生成的问题: {filled_question}")

    # 3) 仅在需要额外候选时改写，第一条始终是规则生成的标准问题。
    extra_rewrite_count = max(n_rewrites - 1, 0)
    rewritten_questions = []
    if extra_rewrite_count and api_key:
        rewritten_questions = rewrite_filled_question(
            api_key,
            filled_question,
            n=extra_rewrite_count,
            model_name=model_name,
        )
    elif extra_rewrite_count:
        rewritten_questions = local_rewrites(filled_question, n=extra_rewrite_count)
    rewrites = build_output_questions(filled_question, rewritten_questions, n_rewrites)

    return {
        "status_code": 200,
        "template_fields": template_fields,
        "filled_question": filled_question,
        "rewrites": rewrites
    }
