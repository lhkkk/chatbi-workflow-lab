#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
属性提取服务：从用户查询中提取12个关键属性
"""

import re
import json
from copy import deepcopy
from typing import List, Dict, Any
from .fill_template_pipeline_service import extract_geographic_info_and_business_type
from config import CommonConfig
from models import chat_with_qwen
from utils.json_utils import safe_json_loads

log = CommonConfig.log


ATTRIBUTE_RESULT_TEMPLATE = {
    "本端": "",
    "对端": "",
    "本端业务类型": "",
    "对端业务类型": "",
    "时间": "",
    "时间粒度": "",
    "分组方式": "",
    "剔除条件": "",
    "流量组合": [],
    "流向": "",
    "数据类型": "均值流速",
    "流速单位": "",
    "排名对象": "",
    "排名数量": "",
    "返回字段": "",
    "补充信息": "",
    "结算类型": "",
    "单端查询": False,
    "路由端口查询": False,
    "路由端口条件": "",
    "模糊匹配": False,
}
GEOGRAPHIC_CATEGORY_KEYWORDS = [
    "地市", "各地市", "省份", "省", "市", "地区", "省内", "省外", "省际", "跨省", "外省", "本省",
    "国际", "海外", "全国", "全网", "各地", "全国各省", "全国地市", "as", "AS", "地市路由"
]
PROVINCE_NAMES = [
    "北京", "天津", "河北", "山西", "内蒙古", "辽宁", "吉林", "黑龙江", "上海", "江苏", "浙江",
    "安徽", "福建", "江西", "山东", "河南", "湖北", "湖南", "广东", "广西", "海南", "重庆",
    "四川", "贵州", "云南", "西藏", "陕西", "甘肃", "青海", "宁夏", "新疆", "台湾", "香港", "澳门"
]
CITY_NAMES = [
    "南京", "杭州", "苏州", "无锡", "常州", "镇江", "扬州", "南通", "泰州", "徐州", "淮安", "盐城",
    "连云港", "宿迁", "宁波", "温州", "嘉兴", "湖州", "绍兴", "金华", "衢州", "舟山", "台州", "丽水",
    "合肥", "芜湖", "蚌埠", "淮南", "马鞍山", "淮北", "铜陵", "安庆", "黄山", "滁州", "阜阳", "宿州",
    "六安", "亳州", "池州", "宣城", "福州", "厦门", "莆田", "三明", "泉州", "漳州", "南平", "龙岩",
    "宁德", "南昌", "景德镇", "萍乡", "九江", "新余", "鹰潭", "赣州", "吉安", "宜春", "抚州", "上饶",
    "济南", "青岛", "淄博", "枣庄", "东营", "烟台", "潍坊", "济宁", "泰安", "威海", "日照", "临沂",
    "德州", "聊城", "滨州", "菏泽", "郑州", "开封", "洛阳", "平顶山", "安阳", "鹤壁", "新乡", "焦作",
    "濮阳", "许昌", "漯河", "三门峡", "南阳", "商丘", "信阳", "周口", "驻马店", "武汉", "黄石", "十堰",
    "宜昌", "襄阳", "鄂州", "荆门", "孝感", "荆州", "黄冈", "咸宁", "随州", "恩施", "长沙", "株洲",
    "湘潭", "衡阳", "邵阳", "岳阳", "常德", "张家界", "益阳", "郴州", "永州", "怀化", "娄底", "湘西",
    "广州", "韶关", "深圳", "珠海", "汕头", "佛山", "江门", "湛江", "茂名", "肇庆", "惠州", "梅州",
    "汕尾", "河源", "阳江", "清远", "东莞", "中山", "潮州", "揭阳", "云浮", "南宁", "柳州", "桂林",
    "梧州", "北海", "防城港", "钦州", "贵港", "玉林", "百色", "贺州", "河池", "来宾", "崇左", "海口",
    "三亚", "成都", "自贡", "攀枝花", "泸州", "德阳", "绵阳", "广元", "遂宁", "内江", "乐山", "南充",
    "眉山", "宜宾", "广安", "达州", "雅安", "巴中", "资阳", "贵阳", "六盘水", "遵义", "安顺", "毕节",
    "铜仁", "昆明", "曲靖", "玉溪", "保山", "昭通", "丽江", "普洱", "临沧", "拉萨", "日喀则", "昌都",
    "林芝", "山南", "那曲", "西安", "铜川", "宝鸡", "咸阳", "渭南", "延安", "汉中", "榆林", "安康",
    "商洛", "兰州", "嘉峪关", "金昌", "白银", "天水", "武威", "张掖", "平凉", "酒泉", "庆阳", "定西",
    "陇南", "西宁", "银川", "石嘴山", "吴忠", "固原", "中卫", "乌鲁木齐", "克拉玛依", "吐鲁番", "哈密"
]
CUSTOMER_ENTITY_KEYWORDS = ["客户", "账号", "用户", "家宽", "企宽", "宽带", "ip", "ip地址", "网段", "地址"]
SOURCE_INFO_KEYWORDS = ["本端", "源端", "源", "来源", "从", "由"]
DESTINATION_DIRECTION_KEYWORDS = ["对端", "目的端", "目标端", "目标", "目的地", "到", "向"]
REGION_INFO_KEYWORDS = ["省外", "省内", "地市", "省份", "省际", "各地市", "全国", "国际", "海外"]
GEO_INDICATORS = ["省", "市", "区", "县", "外", "内", "际"]
CHINESE_TIME_NUM = r"\d+|一|二|两|三|四|五|六|七|八|九|十|半|几"
TIME_INFO_PATTERNS = [
    r"\d{4}[./-]\d{1,2}[./-]\d{1,2}\s*(?:到|至|-|~|～|—|–)\s*\d{4}[./-]\d{1,2}[./-]\d{1,2}",
    r"\d{4}[./-]\d{1,2}[./-]\d{1,2}\s*(?:到|至|-|~|～|—|–)\s*\d{4}[./-]\d{1,2}月?",
    r"\d{4}[./-]\d{1,2}[./-]\d{1,2}\s*(?:到|至|~|～|—|–)\s*\d{1,2}",
    r"\d{4}年\d{1,2}月\d{1,2}[日号]?\s*(?:到|至|-|~|～|—|–)\s*\d{4}年\d{1,2}月\d{1,2}[日号]?",
    r"\d{4}年\d{1,2}月\d{1,2}[日号]?\s*(?:到|至|~|～|—|–)\s*\d{1,2}[日号]?",
    r"\d{8}\s*(?:到|至|-|~|～|—|–)\s*\d{8}",
    r"\d{4}[./-]\d{1,2}[./-]\d{1,2}",
    r"\d{4}[./-]\d{1,2}月?",
    r"\d{4}年\d{1,2}月\d{1,2}[日号]?",
    r"\d{8}",
    r"\d{1,2}[月月]",
    r"\d{1,2}[号日]",
    r"\d{4}[年]",
    r"第(\d+|一|二|三|四)季度",
    rf"近({CHINESE_TIME_NUM})",
    rf"过去({CHINESE_TIME_NUM})",
    rf"最近({CHINESE_TIME_NUM})",
    rf"近\s*({CHINESE_TIME_NUM})(个)?\s*(天|日|周|星期|月|季度|季|年)",
    rf"过去\s*({CHINESE_TIME_NUM})(个)?\s*(天|日|周|星期|月|季度|季|年)",
    rf"最近\s*({CHINESE_TIME_NUM})(个)?\s*(天|日|周|星期|月|季度|季|年)",
    r"本月|上月|下月|这个月|本个月|上个月|下个月",
    r"本周|上周|下周|这周|上季度|本季度|下季度|去年|今年|前年|明年",
    r"今天|昨天|明天|前天|后天|本月至今|今年至今|本周至今",
    r"近一星期|近一周|最近一星期|最近一周"
]
BUSINESS_TYPE_PATTERN = re.compile(r"(IDC\+MAN|IDC|MAN|城域网)", re.IGNORECASE)
UNKNOWN_SUBJECT_STOP_PATTERN = re.compile(
    r"[，,。；;\s]|流量|流速|统计|情况|数据|省外|外省|省内|本省|流入|流出|"
    r"过去|最近|近|按月|按天|按季度|在|和|与|及|\d+月|\d+月份|\d+季度|\d+年"
)
UNKNOWN_SUBJECT_NOISE = {
    "查询", "统计", "分析", "流量", "流速", "数据", "情况", "均值", "峰值",
    "月均", "日均", "小时均", "单位", "gbps", "mbps", "kbps", "bps",
    "IDC", "MAN", "IDC+MAN", "城域网",
}
TIME_GRANULARITY_INPUT_KEYWORDS = ["按月", "按天", "按小时", "逐时", "月均", "日均", "小时均"]
SOURCE_ENDPOINT_ROLE_WORDS = ["本端", "源端", "来源", "发起方"]
DESTINATION_ENDPOINT_ROLE_WORDS = ["目的端", "对端", "目标端", "目的地", "接收方"]
ENDPOINT_ROLE_WORDS = SOURCE_ENDPOINT_ROLE_WORDS + DESTINATION_ENDPOINT_ROLE_WORDS
ENDPOINT_ROLE_ACTION_WORDS = ["作为", "做为", "当作", "当成"]

class AttributeExtractor:
    """属性提取器，用于从用户查询中提取12个关键属性"""

    def __init__(self, api_key: str = None, model_name: str = "qwen-max"):
        self.api_key = api_key
        self.model_name = model_name
        self._core_attribute_llm_cache = {}
        # 初始化正则表达式和关键词
        self.ip_pattern = re.compile(r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}")
        self.cidr_pattern = re.compile(r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}/\d{1,2}")
        self.time_pattern = re.compile(r"(\d{4}[-.]\d{1,2}[-.]\d{1,2})|(\d{4}[年](\d{1,2}[月])?(\d{1,2}[日])?)|(\d+[年]\d{1,2}[月]到\d+[年]\d{1,2}[月])|(\d{1,2}[月]\d{1,2}[日]到\d{1,2}[月]\d{1,2}[日])|(\d{1,2}[月]到\d{1,2}[月])|(\d+\s*(天|日|月|小时|星期|周))|(近\d+\s*(天|日|月|小时|星期|周))|(第\d+季度)|(过去\d+\s*(天|日|月|小时|星期|周))|(上季度|本季度|下季度)|(去年|今年|前年)|(上个月|这个月|本个月|下个月|上月|本月|下月)|(上周|本周|下周)|(昨天|今天|明天)|(本月至今)|(今年至今)")

        # 时间粒度关键词
        self.time_granularity_keywords = {
            "月": ["按月", "每月", "月均", "月统计"],
            "天": ["按天", "每天", "日均", "日统计"],
            "逐时": ["逐时", "逐小时", "按小时", "每小时", "小时统计"],
            "季度": ["按季度", "季度统计", r"第(\d+)季度"]
        }

        # 数据类型关键词
        self.data_type_keywords = {
            "流量总值": ["结算", "结算详情", "总值"],
            "95峰值": ["95峰值", "95峰", "95th", "95%"],
            "均值流速": ["均值", "月均", "日均", "小时均"],
            "占比": ["占比", "比例"],
            "排名": ["top", "topip", "top10", "top20", r"前(\d+)", r"top(\d+)", "topn"],
            "明细": ["明细", "清单"]
        }

        # 流向关键词
        self.direction_keywords = {
            "流出": ["流出", "出省", "出口", "流出到"],
            "流入": ["流入", "进省", "入口", "流入到"],
            "流入流出": ["双向", "流入流出", "交互"]
        }

        # 上行下行关键词
        self.up_down_keywords = {
            "上行": ["上行", "ut"],
            "下行": ["下行", "dt", "下行口", "下行端口"]
        }

    def _coerce_text_value(self, value: Any) -> str:
        """将历史状态中的非字符串端点值归一成可处理文本。"""
        if value is None:
            return ""
        if isinstance(value, str):
            return value.strip()
        if isinstance(value, (list, tuple, set)):
            return "、".join(str(item).strip() for item in value if str(item).strip())
        return str(value).strip()

    def _normalize_attribute_values(self, attributes: Dict[str, Any]) -> Dict[str, Any]:
        """兜底清洗跨轮保存的属性，防止列表值进入字符串处理链路。"""
        normalized = self._default_attribute_result()
        if isinstance(attributes, dict):
            for key in normalized:
                if key in attributes:
                    normalized[key] = attributes[key]
            if not normalized["本端业务类型"] and attributes.get("本端类型"):
                normalized["本端业务类型"] = attributes["本端类型"]
            if not normalized["对端业务类型"] and attributes.get("对端类型"):
                normalized["对端业务类型"] = attributes["对端类型"]

        for key in [
            "本端", "对端", "本端业务类型", "对端业务类型", "时间", "时间粒度", "分组方式", "剔除条件",
            "数据类型", "流速单位", "排名对象", "排名数量", "路由端口条件", "返回字段", "补充信息", "结算类型"
        ]:
            normalized[key] = self._coerce_text_value(normalized.get(key, ""))
        normalized["路由端口查询"] = bool(normalized.get("路由端口查询", False))
        normalized["单端查询"] = bool(normalized.get("单端查询", False))
        legacy_average_granularity = {
            "月均流速": "月",
            "日均流速": "天",
            "小时均流速": "逐时",
        }
        legacy_data_type = normalized["数据类型"]
        if legacy_data_type in legacy_average_granularity:
            normalized["时间粒度"] = (
                normalized["时间粒度"]
                or legacy_average_granularity[legacy_data_type]
            )
            normalized["数据类型"] = "均值流速"
        if not normalized["时间粒度"] and normalized["分组方式"]:
            normalized["时间粒度"] = self._extract_time_granularity(
                normalized["分组方式"].lower()
            )
        normalized["分组方式"] = self._strip_time_grouping_clauses(
            normalized["分组方式"]
        )
        if normalized["数据类型"] not in {
            "95峰值", "峰值", "均值流速", "占比"
        }:
            normalized["数据类型"] = "均值流速"
        normalized["流向"] = self._normalize_multi_value(normalized.get("流向", ""))
        normalized["流量组合"] = self._normalize_traffic_combinations(
            attributes.get("流量组合", []) if isinstance(attributes, dict) else []
        )
        if self._is_invalid_endpoint_value(normalized.get("本端", "")):
            normalized["本端"] = ""
        if self._is_invalid_endpoint_value(normalized.get("对端", "")):
            normalized["对端"] = ""

        return normalized

    def _normalize_traffic_combinations(self, value: Any) -> List[Dict[str, str]]:
        if not isinstance(value, list):
            return []
        combinations = []
        for item in value:
            if not isinstance(item, dict):
                continue
            destination = self._coerce_text_value(item.get("对端", ""))
            direction = self._coerce_text_value(item.get("流向", ""))
            if destination and direction:
                combination = {"对端": destination, "流向": direction}
                source = self._coerce_text_value(item.get("本端", ""))
                source_type = self._coerce_text_value(item.get("本端业务类型", ""))
                destination_type = self._coerce_text_value(item.get("对端业务类型", ""))
                if source:
                    combination["本端"] = source
                if source_type:
                    combination["本端业务类型"] = source_type
                if destination_type:
                    combination["对端业务类型"] = destination_type
                combinations.append(combination)
        return combinations

    def _normalize_multi_value(self, value: Any) -> Any:
        """多值属性使用真实数组，并兼容历史状态中的JSON字符串。"""
        if isinstance(value, str):
            text = value.strip()
            parsed = safe_json_loads(text)
            if isinstance(parsed, list):
                return [str(item).strip() for item in parsed if str(item).strip()]
            return text
        if isinstance(value, (list, tuple, set)):
            return [str(item).strip() for item in value if str(item).strip()]
        return ""

    def _is_invalid_endpoint_value(self, value: str) -> bool:
        """过滤从时间/属性声明里误切出来的端点碎片。"""
        compact = self._coerce_text_value(value)
        return compact in {"内", "为流入", "为流出", "流入", "流出", "为IDC", "为MAN", "为idc", "为man"}

    def _default_attribute_result(self) -> Dict[str, Any]:
        return deepcopy(ATTRIBUTE_RESULT_TEMPLATE)

    def _get_previous_attributes(self, history: List[dict]) -> Dict[str, Any]:
        previous_attributes = {}
        for item in reversed(history):
            if not isinstance(item, dict) or "intermediate_result" not in item:
                continue

            intermediate_result = item["intermediate_result"]
            if "attributes" in intermediate_result:
                return self._normalize_attribute_values(intermediate_result["attributes"])
        return previous_attributes

    def _iter_history_user_texts(self, history: List[dict]):
        for item in reversed(history or []):
            if isinstance(item, dict):
                if item.get("role") == "assistant":
                    continue
                content = item.get("content", "")
                if isinstance(content, str) and content.strip():
                    yield content.strip()
            elif isinstance(item, str) and item.strip():
                yield item.strip()

    def _recover_endpoint_from_history(self, endpoint_key: str, history: List[dict]) -> str:
        for content in self._iter_history_user_texts(history):
            content_lower = content.lower()
            if endpoint_key == "本端":
                value = self._extract_source_end(content, content_lower, [])
            else:
                value = self._extract_destination_end(content, content_lower, [])
            value = self._normalize_endpoint_role_value(value)
            value = self._normalize_region_value(value)
            if value:
                return value
        return ""

    def _prefer_existing_text(self, attributes: Dict[str, Any], key: str, fallback) -> str:
        value = attributes.get(key, "")
        if isinstance(value, str) and value.strip():
            return value
        return fallback()

    def _looks_like_time_value(self, value: Any) -> bool:
        text = self._coerce_text_value(value)
        if not text:
            return False
        time_text = self._extract_time_range(text, text.lower())
        return bool(time_text and re.sub(r"\s+", "", time_text) == re.sub(r"\s+", "", text))

    def _prefer_existing_value(self, attributes: Dict[str, Any], key: str, fallback):
        value = attributes.get(key)
        if key in attributes and value not in (None, "", []):
            return value
        return fallback()

    def _looks_like_geographic_text(self, value: str, include_cities: bool = True) -> bool:
        if not value:
            return False
        if any(keyword in value for keyword in GEOGRAPHIC_CATEGORY_KEYWORDS):
            return True
        if any(province in value for province in PROVINCE_NAMES):
            return True
        if include_cities and any(city in value for city in CITY_NAMES):
            return True
        return False

    def _matches_short_geographic_input(self, value: str) -> bool:
        cleaned_value = value.strip()
        if not (2 <= len(cleaned_value) <= 4) or any(char.isdigit() for char in cleaned_value):
            return False
        if any(indicator in cleaned_value for indicator in GEO_INDICATORS):
            return True
        if cleaned_value in PROVINCE_NAMES or cleaned_value in CITY_NAMES:
            return True
        return False

    def _is_customer_or_ip_like(self, value: str) -> bool:
        value_lower = str(value).lower()
        return any(keyword in value_lower for keyword in CUSTOMER_ENTITY_KEYWORDS)

    def _normalize_business_type(self, raw_type: str) -> str:
        """统一业务类型表达。"""
        if not raw_type:
            return ""
        raw_type_lower = str(raw_type).lower()
        if "idc+man" in raw_type_lower:
            return "IDC+MAN"
        if "idc" in raw_type_lower:
            return "IDC"
        if "man" in raw_type_lower or "城域网" in raw_type_lower:
            return "MAN"
        return ""

    def _extract_ordered_business_types(self, query_lower: str) -> List[str]:
        """按原文顺序提取出现过的业务类型枚举。"""
        ordered_types = []
        for match in BUSINESS_TYPE_PATTERN.finditer(query_lower or ""):
            normalized_type = self._normalize_business_type(match.group(1))
            if normalized_type and normalized_type not in ordered_types:
                ordered_types.append(normalized_type)
        return ordered_types

    def _endpoint_aliases_for_business_type_binding(self, endpoint: Any) -> List[str]:
        """拆出可用于业务类型归属判断的端点别名。"""
        value = self._coerce_text_value(endpoint)
        if not value:
            return []

        aliases = []
        parts = [
            item.strip()
            for item in re.split(r"[、,，/]|和|及|与", value)
            if item and item.strip()
        ]
        if not parts:
            parts = [value]

        region_aliases = {
            "省外": ["省外", "外省"],
            "外省": ["省外", "外省"],
            "省内": ["省内", "本省"],
            "本省": ["省内", "本省"],
        }
        for part in parts:
            for alias in region_aliases.get(part, [part]):
                alias_lower = str(alias).lower()
                if alias_lower and alias_lower not in aliases:
                    aliases.append(alias_lower)
        return aliases

    def _nearest_endpoint_distance(
        self,
        query_lower: str,
        aliases: List[str],
        type_start: int,
        type_end: int,
    ) -> int:
        """计算业务类型与某端点别名的最近字符距离。"""
        distances = []
        for alias in aliases:
            for match in re.finditer(re.escape(alias), query_lower or "", flags=re.IGNORECASE):
                if match.end() <= type_start:
                    distances.append(type_start - match.end())
                elif match.start() >= type_end:
                    distances.append(match.start() - type_end)
                else:
                    distances.append(0)
        return min(distances) if distances else 10 ** 6

    def _infer_business_type_side(
        self,
        query_lower: str,
        source: Any,
        destination: Any,
        type_match: re.Match,
    ) -> str:
        """根据业务类型与本端/对端的相对距离判断归属。"""
        source_aliases = self._endpoint_aliases_for_business_type_binding(source)
        destination_aliases = self._endpoint_aliases_for_business_type_binding(destination)
        if not source_aliases and not destination_aliases:
            return ""

        source_distance = self._nearest_endpoint_distance(
            query_lower,
            source_aliases,
            type_match.start(),
            type_match.end(),
        )
        destination_distance = self._nearest_endpoint_distance(
            query_lower,
            destination_aliases,
            type_match.start(),
            type_match.end(),
        )
        threshold = 18
        if source_distance > threshold and destination_distance > threshold:
            return ""

        if destination_distance + 1 < source_distance:
            return "destination"
        if source_distance + 1 < destination_distance:
            return "source"

        source_value = self._coerce_text_value(source)
        destination_value = self._coerce_text_value(destination)
        source_is_customer_like = (
            self._is_customer_or_ip_like(source_value)
            or self._looks_like_unknown_customer_subject(source_value)
            or bool(self.ip_pattern.search(source_value))
        )
        destination_is_region_like = any(
            keyword in destination_value
            for keyword in ["省外", "外省", "省内", "本省", "跨省", "省际"]
        ) or self._looks_like_geographic_text(destination_value)

        if source_is_customer_like and destination_is_region_like:
            return "destination"
        if source_value and not destination_value:
            return "source"
        if destination_value and not source_value:
            return "destination"
        return ""

    def _apply_business_type_fallback(self, attributes: Dict[str, Any], query_lower: str) -> None:
        """业务类型是封闭枚举，出现后应尽量归属到本端或对端，避免静默丢失。"""
        if not attributes or not query_lower:
            return
        if attributes.get("本端业务类型") and attributes.get("对端业务类型"):
            return

        source_types = []
        destination_types = []
        for match in BUSINESS_TYPE_PATTERN.finditer(query_lower):
            normalized_type = self._normalize_business_type(match.group(1))
            if not normalized_type:
                continue
            side = self._infer_business_type_side(
                query_lower,
                attributes.get("本端", ""),
                attributes.get("对端", ""),
                match,
            )
            if side == "source" and not attributes.get("本端业务类型"):
                if normalized_type not in source_types:
                    source_types.append(normalized_type)
            elif side == "destination" and not attributes.get("对端业务类型"):
                if normalized_type not in destination_types:
                    destination_types.append(normalized_type)

        if destination_types and not attributes.get("对端业务类型"):
            attributes["对端业务类型"] = "、".join(destination_types)
        if source_types and not attributes.get("本端业务类型"):
            attributes["本端业务类型"] = "、".join(source_types)

        if attributes.get("本端业务类型") or attributes.get("对端业务类型"):
            return

        ordered_types = self._extract_ordered_business_types(query_lower)
        if not ordered_types:
            return

        source = self._coerce_text_value(attributes.get("本端", ""))
        destination = self._coerce_text_value(attributes.get("对端", ""))
        fallback_value = "、".join(ordered_types)
        if (
            destination
            and (
                any(k in destination for k in ["省外", "外省", "省内", "本省", "跨省", "省际"])
                or self._looks_like_geographic_text(destination)
            )
        ):
            attributes["对端业务类型"] = fallback_value
        elif source:
            attributes["本端业务类型"] = fallback_value

    def _strip_endpoint_role_noise(self, text: str) -> str:
        """移除“作为本端/目的端”等角色说明，保留真正实体。"""
        if not text:
            return ""
        role_pattern = "|".join(re.escape(word) for word in ENDPOINT_ROLE_WORDS)
        action_pattern = "|".join(re.escape(word) for word in ENDPOINT_ROLE_ACTION_WORDS)
        cleaned = str(text).strip()
        cleaned = re.sub(rf"(?:{action_pattern})\s*(?:{role_pattern})(?:的)?", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(rf"^(?:{role_pattern})(?:信息)?\s*(?:是|为|:|：|=|的)?", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(rf"(?:{role_pattern})(?:信息)?\s*(?:是|为|:|：|=|的)?$", "", cleaned, flags=re.IGNORECASE)
        return cleaned.strip()

    def _take_tail_after_endpoint_markers(self, text: str) -> str:
        """从带上下文的片段里取离角色词最近的实体部分。"""
        if not text:
            return ""
        tail = str(text).strip()
        markers = [
            "流出到", "流入到", "流向", "到", "从", "由", "向",
            "请帮我查询", "帮我查询下", "帮我查询", "请查询", "直询", "直查", "查询", "告诉我",
        ]
        for marker in markers:
            if marker in tail:
                tail = tail.split(marker)[-1].strip()
        return tail

    def _select_geographic_entity(self, text: str, prefer_last: bool = False) -> str:
        """从候选短语中选择地域实体，避免把业务类型或角色词带入端点。"""
        if not text:
            return ""
        candidate = re.sub(r"(IDC\+MAN|IDC|MAN|城域网)", "", str(text), flags=re.IGNORECASE).strip()
        candidate = self._strip_endpoint_role_noise(candidate)
        candidate = re.sub(r"[的地]$", "", candidate).strip()
        if not candidate or self._is_customer_or_ip_like(candidate):
            return ""
        if self._matches_short_geographic_input(candidate):
            return candidate
        city_group_expression = self._extract_city_group_expression(candidate)
        if city_group_expression:
            return city_group_expression

        matches = []
        for name in PROVINCE_NAMES + CITY_NAMES + ["省外", "外省", "省内", "本省", "跨省", "省际", "国际", "海外", "全国", "全网", "各地市", "地市"]:
            for match in re.finditer(re.escape(name), candidate):
                matches.append((match.start(), match.end(), name))
        if matches:
            matches.sort(key=lambda item: (item[0], -(item[1] - item[0])))
            province_city = self._select_province_city_entity(candidate, matches, prefer_last=prefer_last)
            if province_city:
                return province_city
            return matches[-1][2] if prefer_last else matches[0][2]

        geo, _, _ = extract_geographic_info_and_business_type(candidate)
        if geo:
            parts = [part for part in re.split(r"[，,、]", geo) if part]
            if parts:
                return parts[-1] if prefer_last else parts[0]
            return geo
        return ""

    def _extract_city_group_expression(self, text: str) -> str:
        """删除时间和句法噪音后，提取紧邻“各地市”的地域短语。"""
        if not text or not re.search(r"各个地市|各地市", text):
            return ""

        cleaned = str(text).strip()
        time_range = self._extract_time_range(cleaned, cleaned.lower())
        if time_range:
            cleaned = cleaned.replace(time_range, "", 1)
        exclusion_expression = self._extract_exclusion_expression(cleaned)
        if exclusion_expression:
            cleaned = cleaned.replace(exclusion_expression, "", 1)
            cleaned = re.sub(r"^后", "", cleaned).strip()

        group_match = re.search(r"各个地市|各地市", cleaned)
        if not group_match:
            return ""

        prefix = cleaned[:group_match.start()]
        prefix = re.split(
            r"[,，。！？；;]|流出到|流入到|流向|来自|作为|本端(?:城市|地区|地市)?(?:是|为|:|：|=)?|"
            r"对端(?:城市|地区|地市)?(?:是|为|:|：|=)?|从|由|向",
            prefix,
        )[-1]
        prefix = re.sub(
            r"^(?:按月|按天|按日|按小时|按季度|逐时|逐天|逐日|月均|日均|天均|小时均)"
            r"(?:统计|聚合|分组)?",
            "",
            prefix,
        ).strip()
        prefix = self._clean_entity_phrase(prefix)
        prefix = re.sub(r"^(?:范围内|期间|每日|每天|逐日|逐天|按日)+", "", prefix).strip()
        if time_range:
            prefix = re.sub(r"^内", "", prefix).strip()

        suffix = group_match.group(0)
        return f"{prefix}{suffix}" if prefix else suffix

    def _select_province_city_entity(self, candidate: str, matches: List[tuple], prefer_last: bool = False) -> str:
        """保留“省份+城市”的组合端点，例如江苏南京，不把它压缩成南京。"""
        province_matches = [item for item in matches if item[2] in PROVINCE_NAMES]
        city_matches = [item for item in matches if item[2] in CITY_NAMES]
        if not province_matches or not city_matches:
            return ""

        pairs = []
        for province in province_matches:
            for city in city_matches:
                if province[1] > city[0]:
                    continue
                between = candidate[province[1]:city[0]]
                if re.fullmatch(r"[\s、省市自治区特别行政区]*", between):
                    pairs.append((province[0], city[1], candidate[province[0]:city[1]].strip()))

        if not pairs:
            return ""
        pairs.sort(key=lambda item: item[0])
        return pairs[-1][2] if prefer_last else pairs[0][2]

    def _normalize_role_endpoint_candidate(self, value: str, prefer_last_geo: bool = False) -> str:
        """归一化带“本端/目的端”角色表达的端点候选。"""
        if not value:
            return ""
        candidate = self._take_tail_after_endpoint_markers(str(value))
        candidate = self._clean_entity_phrase(candidate)
        candidate_without_type = re.sub(r"(IDC\+MAN|IDC|MAN|城域网)", "", candidate, flags=re.IGNORECASE).strip()
        candidate_without_type = self._clean_entity_phrase(candidate_without_type)
        if candidate_without_type:
            candidate = candidate_without_type

        if not candidate or candidate in ENDPOINT_ROLE_WORDS:
            return ""
        if self.ip_pattern.search(candidate) or self.cidr_pattern.search(candidate) or self._is_customer_or_ip_like(candidate):
            return candidate

        geographic_entity = self._select_geographic_entity(candidate, prefer_last=prefer_last_geo)
        return geographic_entity or candidate

    def _normalize_endpoint_role_value(self, value: str) -> str:
        """仅在端点值含角色噪音时做清洗，避免影响普通客户/IP实体。"""
        if not isinstance(value, str) or not value:
            return value
        if not any(word in value for word in ENDPOINT_ROLE_WORDS + ENDPOINT_ROLE_ACTION_WORDS):
            return value
        return self._normalize_role_endpoint_candidate(value)

    def _extract_role_marked_endpoint(self, query: str, endpoint_key: str) -> str:
        """识别“X作为本端/目的端”或“本端/目的端为X”的通用句式。"""
        if not query:
            return ""
        role_words = SOURCE_ENDPOINT_ROLE_WORDS if endpoint_key == "本端" else DESTINATION_ENDPOINT_ROLE_WORDS
        role_pattern = "|".join(re.escape(word) for word in role_words)
        action_pattern = "|".join(re.escape(word) for word in ENDPOINT_ROLE_ACTION_WORDS)
        prefer_last_geo = endpoint_key == "对端"

        before_role_pattern = re.compile(
            rf"(?P<entity>[\u4e00-\u9fa5A-Za-z0-9_.\-/【】]+?)\s*(?:{action_pattern})\s*(?:{role_pattern})(?:的)?",
            flags=re.IGNORECASE,
        )
        for match in before_role_pattern.finditer(query):
            candidate = self._normalize_role_endpoint_candidate(match.group("entity"), prefer_last_geo=prefer_last_geo)
            if candidate:
                return candidate

        after_role_pattern = re.compile(
            rf"(?:{role_pattern})(?!类型|业务类型)(?:城市|地市|地区|信息)?\s*(?:是|为|:|：|=)\s*(?P<entity>.*?)(?=流出到|流入到|流出|流入|流向|到|的?流量|统计|分析|数据|[,，。；;、]|$)",
            flags=re.IGNORECASE,
        )
        for match in after_role_pattern.finditer(query):
            candidate = self._normalize_role_endpoint_candidate(match.group("entity"), prefer_last_geo=prefer_last_geo)
            if candidate:
                return candidate

        return ""

    def _is_date_range_marker(self, text: str, marker_start: int, marker_end: int) -> bool:
        """判断“到”是否属于日期范围，而不是端点方向。"""
        left = text[max(0, marker_start - 12):marker_start]
        right = text[marker_end:marker_end + 12]
        return bool(re.search(r"\d{4}[-./]\d{1,2}[-./]\d{1,2}\s*$", left) and re.match(r"\s*\d{4}[-./]\d{1,2}", right))

    def _split_endpoint_tail(self, text: str) -> str:
        """截断端点后的指标、属性声明和过滤条件。"""
        if not text:
            return ""
        return re.split(
            r"[,，。！？]|本端业务类型|本端类型|源端类型|对端业务类型|对端类型|目的端类型|目标端类型|流向|剔除条件|排除条件|过滤条件|"
            r"的?流入|的?流出|流量|总流量|趋势图|统计|分析|数据|且|并|剔除|排除|按|要求|"
            r"流速|流量值|均值|峰值|TOPIP|清单|详情|占比|IDC|MAN|城域网",
            text,
            1,
            flags=re.IGNORECASE,
        )[0].strip()

    def _extract_direction_endpoint_pair(self, query: str) -> tuple:
        """从方向句式中同时提取本端和对端，跳过日期范围里的“到”。"""
        if not query:
            return "", ""

        ip_range_in_query = re.search(r"\d{1,3}(?:\.\d{1,3}){2}\.\d{1,3}到\d{1,3}", query)
        marker_pattern = re.compile(r"流出到|流入到|流出至|流入至|流至|流向|到")
        for marker_match in marker_pattern.finditer(query):
            marker = marker_match.group(0)
            if marker == "到":
                if ip_range_in_query and not any(m in query for m in ["流出到", "流入到", "流向"]):
                    continue
                if self._is_date_range_marker(query, marker_match.start(), marker_match.end()):
                    continue

            source_part = query[:marker_match.start()].strip()
            destination_part = query[marker_match.end():].strip()
            source_part = re.split(r"[,，。！？]", source_part)[-1].strip()
            source_part = re.sub(r"^(每日|每天|逐日|按天|按日|查询|统计|分析|查看|请查询|帮我查询|帮我看)", "", source_part).strip()
            destination_part = re.sub(
                r"^(?:idc\+man|idc|man|城域网)\s*",
                "",
                destination_part,
                flags=re.IGNORECASE,
            )
            destination_part = self._split_endpoint_tail(destination_part)

            source = self._normalize_role_endpoint_candidate(source_part, prefer_last_geo=True)
            destination = self._normalize_role_endpoint_candidate(destination_part, prefer_last_geo=False)
            if source and destination:
                return source, destination

        return "", ""

    def _extract_source_destination_from_laiyuan(self, query: str) -> tuple:
        """识别“A来自B/A从B来的流量”句式：原始流向为 B -> A。"""
        if "来自" in query:
            left, right = query.split("来自", 1)
        else:
            from_match = re.search(
                r"(?P<destination>.+?)从(?P<source>.+?)(?:来(?:的)?|的)?"
                r"(?:(?:流入|流出)(?:流量|流速|数据)?|流量|流速|数据|统计|分析|$)",
                query,
            )
            if not from_match:
                return "", ""
            left = from_match.group("destination")
            right = from_match.group("source")
        destination_part = re.split(r"[,，。！？]", left)[-1].strip()
        destination_part = re.sub(r"^(每日|每天|逐日|按天|按日|查询|统计|分析|查看|请查询|帮我查询|帮我看)", "", destination_part).strip()
        source_part = self._split_endpoint_tail(right)

        source = self._normalize_role_endpoint_candidate(source_part, prefer_last_geo=False)
        destination = self._normalize_role_endpoint_candidate(destination_part, prefer_last_geo=True)
        return source, destination

    def _extract_type_from_endpoint_phrase(self, endpoint: str, phrase: str) -> str:
        """从端点附近的短语读取显式业务类型。"""
        if not endpoint or not phrase:
            return ""
        pattern = rf"{re.escape(endpoint)}\s*(idc\+man|idc|man|城域网)"
        adjacent_type = re.search(pattern, phrase, flags=re.IGNORECASE)
        if adjacent_type:
            return self._normalize_business_type(adjacent_type.group(1))
        embedded_type = self._normalize_business_type(str(phrase).lower())
        return embedded_type

    def _extract_prefixed_entity_type(self, query_lower: str, endpoint_value: str = "") -> str:
        """识别像“IDC客户”“MAN账号”“城域网IP”这类显式类型前缀。"""
        match = re.search(
            r"(idc\+man|idc|man|城域网)\s*(客户|账号|用户|家宽|企宽|宽带|ip|网段|地址)",
            query_lower,
            flags=re.IGNORECASE,
        )
        if not match:
            return ""

        if endpoint_value:
            endpoint_lower = str(endpoint_value).lower()
            entity_label = match.group(2).lower()
            endpoint_is_ip_like = bool(
                self.ip_pattern.search(endpoint_value)
                or self.cidr_pattern.search(endpoint_value)
                or any(keyword in endpoint_lower for keyword in ["ip", "网段", "地址"])
            )
            endpoint_is_customer_like = any(
                keyword in endpoint_lower for keyword in ["客户", "账号", "用户", "家宽", "企宽", "宽带"]
            )

            if endpoint_is_ip_like and entity_label not in {"ip", "网段", "地址"}:
                return ""
            if endpoint_is_customer_like and entity_label in {"ip", "网段", "地址"}:
                return ""

        return self._normalize_business_type(match.group(1))

    def _extract_type_from_flow_phrase(self, query_lower: str, endpoint: str, endpoint_role: str) -> str:
        """按端点邻近关系及“B的IDC流量”句法绑定业务类型。"""
        if not query_lower or not endpoint:
            return ""

        endpoint_text = str(endpoint).lower()
        endpoint_aliases = {
            "省外": ["省外", "外省"],
            "外省": ["省外", "外省"],
            "省内": ["省内", "本省"],
            "本省": ["省内", "本省"],
        }.get(endpoint_text, [endpoint_text])
        endpoint_pattern = "(?:" + "|".join(
            re.escape(alias) for alias in endpoint_aliases
        ) + ")"
        type_pattern = r"(idc\+man|idc|man|城域网)"

        prefix_match = re.search(
            rf"{type_pattern}\s*{endpoint_pattern}",
            query_lower,
            flags=re.IGNORECASE,
        )
        if prefix_match:
            return self._normalize_business_type(prefix_match.group(1))

        adjacent_match = re.search(
            rf"{endpoint_pattern}\s*{type_pattern}",
            query_lower,
            flags=re.IGNORECASE,
        )
        if adjacent_match:
            return self._normalize_business_type(adjacent_match.group(1))

        if endpoint_role == "source":
            source_flow_match = re.search(
                rf"{endpoint_pattern}.*?(?:流出到|流入到|流出至|流入至|流至|流向|到|至).+?的\s*{type_pattern}\s*(?:流量|流速|数据)",
                query_lower,
                flags=re.IGNORECASE,
            )
            if source_flow_match:
                return self._normalize_business_type(source_flow_match.group(1))

        return ""

    def _is_business_type_only_text(self, text: str) -> bool:
        """判断输入是否只是 IDC/MAN 这类业务类型，不应当作为端点实体。"""
        compact = re.sub(r"[\s，,。；;：:=的是为]+", "", str(text or "").strip(), flags=re.IGNORECASE)
        compact = re.sub(
            r"^(本端业务类型|本端类型|源端类型|对端业务类型|对端类型|目的端类型|目标端类型|本端|源端|对端|目的端|目标端)",
            "",
            compact,
            flags=re.IGNORECASE,
        )
        return compact.lower() in {"idc", "man", "idc+man", "idcman", "城域网"}

    def _contains_destination_type_info(self, user_input: str) -> bool:
        return bool(re.search(r"(对端|目的端|目标端)(?:类型|业务类型)?\s*(?:是|为|:|：|=)?\s*(idc\+man|idc|man|城域网)\b", user_input, flags=re.IGNORECASE))

    def _contains_source_type_info(self, user_input: str) -> bool:
        return bool(re.search(r"(本端|源端|来源)(?:类型|业务类型)?\s*(?:是|为|:|：|=)?\s*(idc\+man|idc|man|城域网)\b", user_input, flags=re.IGNORECASE))

    def _is_valid_llm_endpoint(self, value: str, query: str) -> bool:
        """校验模型端点，拒绝猜测、时间片段和业务类型。"""
        endpoint = self._coerce_text_value(value)
        if not endpoint or len(endpoint) > 100:
            return False
        if self._is_invalid_endpoint_value(endpoint) or self._looks_like_time_value(endpoint):
            return False
        if self._is_business_type_only_text(endpoint):
            return False

        compact_endpoint = re.sub(r"[\s，,、。；;：:（）()\\[\\]\"'“”‘’_-]", "", endpoint).lower()
        compact_query = re.sub(r"[\s，,、。；;：:（）()\\[\\]\"'“”‘’_-]", "", query).lower()
        return bool(compact_endpoint and compact_endpoint in compact_query)

    def _is_valid_llm_time(self, value: str, query: str) -> bool:
        """时间必须来自用户原文，避免模型换算或补全年月。"""
        time_value = self._coerce_text_value(value)
        if not time_value or len(time_value) > 100:
            return False
        compact_time = re.sub(r"[\s，,。；;：:（）()\\[\\]\"'“”‘’_]", "", time_value).lower()
        compact_query = re.sub(r"[\s，,。；;：:（）()\\[\\]\"'“”‘’_]", "", query).lower()
        return bool(compact_time and compact_time in compact_query)

    def _extract_core_attributes_by_llm(self, query: str) -> Dict[str, str]:
        """一次模型调用抽取本端、对端和时间，失败或不可信时由规则逐字段兜底。"""
        cache_key = str(query or "").strip()
        if not cache_key:
            return {"本端": "", "对端": "", "时间": ""}
        if cache_key in self._core_attribute_llm_cache:
            cached_result = self._core_attribute_llm_cache[cache_key]
            log.info(
                "核心属性LLM缓存命中: query=%r, result=%s",
                cache_key,
                cached_result,
            )
            return cached_result

        messages = [
            {
                "role": "system",
                "content": (
                    "你是流量分析流量分析问题的核心属性抽取器，只抽取“本端”“对端”“时间”三个字段，"
                    "不得抽取或改写其他属性。"
                    "请严格依据用户原文，不得猜测、补全或使用常识虚构缺失端点。\n"
                    "端点抽取规则：\n"
                    "1. 用户显式写“本端/源端/本端城市/本端地区”或“对端/对端城市/对端地区”时，优先服从显式角色。"
                    "“源端”是“本端”的输入别名，输出字段仍统一使用“本端”。"
                    "显式角色优先级最高，不只适用于省份/城市，也适用于AS、客户、IP、路由、接口等对象："
                    "凡被“对端/目的端/目标端”直接修饰的实体，必须输出到“对端”，"
                    "绝不能因为实体包含“客户”就放入“本端”。"
                    "如果同句还出现“省内/省外/本省/外省”等未带显式角色的范围，"
                    "且它与显式对端构成另一侧，则该范围输出到“本端”。"
                    "例如“查询最近半年对端as为123的客户的省内流入流出流量” -> "
                    "本端“省内”，对端“as为123的客户”，时间“最近半年”。\n"
                    "2. 对“A流出到B”“A到B”“从A到B”，本端取A，对端取B。\n"
                    "3. 对“A流入到B”，仍按链路端点取本端A、对端B；流入/流出是独立属性，不要据此交换端点。\n"
                    "4. 对“A来自B”“A的流量来自B”“A从B来的流量”，链路是B到A，因此本端取B、对端取A。\n"
                    "5. “省内/省外/外省/某省市/客户/IP/IP段/账号/AS/各地市”等都可作为端点，保留原文完整名称。"
                    "例如“江苏南京”不能缩成“南京”，“江苏各地市”不能缩成“各地市”。\n"
                    "6. 客户名称是开放集合，不依赖固定后缀或名单。凡是非地域、非省内/省外/外省/本省、非IP/IP段、"
                    "非账号、非端口/路由/AS、非时间、非指标、非业务类型的查询主体，都可能是客户实体。"
                    "例如“认知中心”“c学校”“研究生”“67大本营”“示例甲”都可以作为客户端点。"
                    "出现“X的客户”“客户X”“模糊匹配X”“X在某时间的流量/流速/数据/月均流量”时，"
                    "若X不是上述地域/IP/账号/端口/业务类型/时间/指标噪音，应优先将X或完整客户范围作为本端客户。\n"
                    "7. “出接口名称为X的客户”“入接口名称为X的客户”“接口名称为X的客户”"
                    "“设备IP为X的客户”“路由设备IP为X的客户”整体是客户范围端点，不能只抽接口、设备IP或后面的省内/省外。"
                    "例如“查询出接口名称为测试123的客户在2026年的省外流入流量” -> "
                    "本端“出接口名称为测试123的客户”，对端“省外”，时间“2026年”。\n"
                    "8. 当问题已经给出客户本端时，“省外流入/外省流入/省内流入/省外流出/省内流出”里的"
                    "省外、外省、省内是对端范围，流入/流出是独立流向；不得把省外/省内抢作本端，"
                    "也不得因为“流入”把客户本端和省外对端互换。"
                    "如果原文同时出现“省内”和“省外/外省/本省”，例如“省内省外流出”、"
                    "“省外省内流入”“按省内省外统计流入流出”，对端必须同时保留这两个范围，"
                    "输出“省内、省外”或“省外、省内”（按原文语义顺序均可），绝不能只返回其中一个。\n"
                    "9. 端点只表示对象本身，绝不能包含对象旁边的业务类型。IDC、MAN、城域网、IDC+MAN"
                    "都属于独立的业务类型，不是端点名称的一部分。抽取时先识别完整对象边界，再删除其前后紧邻的业务类型词。"
                    "必须严格遵守以下示例：\n"
                    "- “江苏各地市IDC省内流出流入” -> 本端“江苏各地市”，对端“省内”，不能输出“江苏各地市IDC”。\n"
                    "- “外省城域网流入到江苏各地市IDC” -> 本端“外省”，对端“江苏各地市”，"
                    "不能输出“外省城域网”或“江苏各地市IDC”。\n"
                    "- “本端城市南京，本端业务类型MAN” -> 本端“南京”，不能输出“南京MAN”。\n"
                    "- “IDC客户子明到省外” -> 本端“客户子明”，对端“省外”，不能输出“IDC客户子明”。\n"
                    "业务类型不可单独作为端点；时间、时间粒度、流向、指标、剔除条件也不可作为端点。\n"
                    "10. 日期范围或IP范围中的“到”不是端点方向，例如“2026-03-01到2026-05-30”和"
                    "“192.0.2.3到170”不能据此拆成本端和对端。\n"
                    "时间抽取规则：\n"
                    "11. 时间只取用户明确写出的时间范围，例如“最近3天”“过去一个月”“7月”"
                    "“2026-03-01到2026-05-30”。\n"
                    "12. 时间字段必须从用户问题中逐字连续复制，输出值必须能在用户原文中直接找到；"
                    "不得改写同义表达、调整连接符或改变日期格式。\n"
                    "13. 严禁补全或换算时间：原文“26年”只能返回“26年”，不能返回“2026年”；"
                    "原文“近3个月”只能返回“近3个月”，不能返回“最近3个月”；"
                    "原文“去年”只能返回“去年”，不能换算成具体年份；"
                    "原文“3月1日至3月5日”不得改成“3月1日到3月5日”。\n"
                    "14. 不得补全年、月、日，也不得把“逐天/月均”当成时间范围。"
                    "输出前必须检查：时间值是否为用户原文的连续子串；若不是，改为原文片段，无法找到则返回空字符串。\n"
                    "15. 任一字段没有明确出现时必须返回空字符串。只返回JSON，不要解释。\n"
                    "输出格式：{\"本端\":\"\",\"对端\":\"\",\"时间\":\"\"}"
                ),
            },
            {"role": "user", "content": cache_key},
        ]

        result = {"本端": "", "对端": "", "时间": ""}
        try:
            log.info("核心属性LLM开始抽取: query=%r", cache_key)
            raw = chat_with_qwen(messages, model_name=self.model_name, api_key=self.api_key, temperature=0)
            log.info("核心属性LLM原始返回: query=%r, raw=%s", cache_key, raw)
            parsed = safe_json_loads(raw)
            log.info("核心属性LLM解析结果: query=%r, parsed=%s", cache_key, parsed)
            if isinstance(parsed, dict):
                for key in ("本端", "对端"):
                    value = self._coerce_text_value(parsed.get(key, ""))
                    if self._is_valid_llm_endpoint(value, cache_key):
                        result[key] = value
                        log.info(
                            "核心属性LLM字段采纳: key=%s, value=%r, query=%r",
                            key,
                            value,
                            cache_key,
                        )
                    elif value:
                        log.warning(
                            "丢弃非可信端点模型结果: key=%s, model_value=%r, query=%r",
                            key,
                            value,
                            cache_key,
                        )
                time_value = self._coerce_text_value(parsed.get("时间", parsed.get("time", "")))
                if self._is_valid_llm_time(time_value, cache_key):
                    result["时间"] = time_value
                    log.info(
                        "核心属性LLM字段采纳: key=时间, value=%r, query=%r",
                        time_value,
                        cache_key,
                    )
                elif time_value:
                    log.warning(
                        "丢弃非原文时间模型结果: model_time=%r, query=%r",
                        time_value,
                        cache_key,
                    )
            else:
                log.warning(
                    "核心属性LLM返回不可解析JSON对象: query=%r, parsed=%s",
                    cache_key,
                    parsed,
                )
        except Exception as exc:
            log.warning("本端/对端/时间LLM抽取失败，回退规则抽取: %s", exc)

        log.info("核心属性LLM校验后结果: query=%r, result=%s", cache_key, result)
        self._core_attribute_llm_cache[cache_key] = result
        return result

    def _extract_time_range_safely(self, query: str, query_lower: str) -> str:
        structured_time = self._extract_structured_section(query, "统计周期")
        if structured_time:
            log.info(
                "时间抽取来源=结构化字段: value=%r, query=%r",
                structured_time,
                query,
            )
            return structured_time
        llm_value = self._extract_core_attributes_by_llm(query).get("时间", "")
        if llm_value:
            log.info("时间抽取来源=LLM: value=%r, query=%r", llm_value, query)
            return llm_value
        rule_value = self._extract_time_range(query, query_lower)
        log.info("时间抽取来源=规则: value=%r, query=%r", rule_value, query)
        return rule_value

    def _extract_source_end_safely(self, query: str, query_lower: str, history: List[dict]) -> str:
        structured_region = self._extract_structured_section(query, "地域")
        if structured_region:
            source_match = re.search(
                r"本端\s*(?:是|为|:|：|=)?\s*(.+?)(?=；|;|对端\s*(?:是|为|:|：|=)|$)",
                structured_region,
            )
            value = (source_match.group(1) if source_match else structured_region).strip()
            log.info("本端抽取来源=结构化字段: value=%r, query=%r", value, query)
            return value
        lai_source, _ = self._extract_source_destination_from_laiyuan(query)
        if lai_source:
            log.info("本端抽取来源=来自/从句式规则: value=%r, query=%r", lai_source, query)
            return lai_source
        interaction_source, _ = self._extract_interaction_endpoints(query)
        if interaction_source:
            log.info("本端抽取来源=交互句式规则: value=%r, query=%r", interaction_source, query)
            return interaction_source
        llm_value = self._extract_core_attributes_by_llm(query).get("本端", "")
        if llm_value:
            log.info("本端抽取来源=LLM: value=%r, query=%r", llm_value, query)
            return llm_value
        rule_value = self._extract_source_end(query, query_lower, history)
        log.info("本端抽取来源=规则: value=%r, query=%r", rule_value, query)
        return rule_value

    def _extract_destination_end_safely(self, query: str, query_lower: str, history: List[dict]) -> str:
        structured_region = self._extract_structured_section(query, "地域")
        if structured_region:
            destination_match = re.search(
                r"对端\s*(?:是|为|:|：|=)?\s*(.+?)(?=；|;|$)",
                structured_region,
            )
            if destination_match:
                value = destination_match.group(1).strip()
                log.info("对端抽取来源=结构化字段: value=%r, query=%r", value, query)
                return value
        _, lai_destination = self._extract_source_destination_from_laiyuan(query)
        if lai_destination:
            log.info("对端抽取来源=来自/从句式规则: value=%r, query=%r", lai_destination, query)
            return lai_destination
        _, interaction_destination = self._extract_interaction_endpoints(query)
        if interaction_destination:
            log.info("对端抽取来源=交互句式规则: value=%r, query=%r", interaction_destination, query)
            return interaction_destination
        llm_value = self._extract_core_attributes_by_llm(query).get("对端", "")
        if llm_value:
            log.info("对端抽取来源=LLM: value=%r, query=%r", llm_value, query)
            return llm_value
        rule_value = self._extract_destination_end(query, query_lower, history)
        log.info("对端抽取来源=规则: value=%r, query=%r", rule_value, query)
        return rule_value

    def _extract_structured_section(self, query: str, label: str) -> str:
        """读取业务查询 DSL 中的固定栏目，兼容空格和换行分隔。"""
        labels = ["统计周期", "时间粒度", "地域", "维度拆分", "指标定义", "过滤条件"]
        following_labels = "|".join(re.escape(item) for item in labels if item != label)
        match = re.search(
            rf"{re.escape(label)}\s*(?:：|:)\s*(.+?)(?=\s*(?:{following_labels})\s*(?:：|:)|$)",
            query or "",
            flags=re.DOTALL,
        )
        return match.group(1).strip() if match else ""

    def _extract_customer_network_scope(self, query: str) -> str:
        match = re.search(
            r"客户\s*id\s*(?:是|为|:|：|=)?\s*\d+\s*下涉及的\s*ipv4\s*和\s*ipv6\s*网段",
            query or "",
            flags=re.IGNORECASE,
        )
        return match.group(0).strip() if match else ""

    def _extract_interaction_endpoints(self, query: str) -> tuple:
        """提取“A和B交互”中的固定左右端点，避免模型交换顺序。"""
        text = query or ""
        if "交互" not in text or "和" not in text:
            return "", ""
        for prefix in ["请查询", "帮我查询下", "帮我查询", "告诉我", "直询", "直查", "查询"]:
            if text.startswith(prefix):
                text = text[len(prefix):].strip()
                break
        left, right = text.split("和", 1)
        right = right.split("交互", 1)[0]
        left = left.replace("外省", "").replace("省外", "")
        right = right.replace("城域网", "")
        return self._clean_entity_phrase(left), self._clean_entity_phrase(right)

    def _extract_ranking(self, query: str) -> tuple:
        """提取排名对象和数量，保留用户明确给出的 TOP N。"""
        text = query or ""
        ip_match = re.search(
            r"(?<![A-Za-z])top\s*(\d+)?\s*ip(?![A-Za-z])",
            text,
            flags=re.IGNORECASE,
        )
        if ip_match:
            count = ip_match.group(1)
            return "对端IP", f"TOP {count}" if count else "TOP 200"

        generic_match = re.search(r"(?<![A-Za-z])top\s*(\d+)", text, flags=re.IGNORECASE)
        if not generic_match:
            return "", ""
        count = f"TOP {generic_match.group(1)}"
        if "终端用户" in text:
            return "终端用户", count
        if "客户" in text:
            return "客户", count
        if "账号" in text:
            return "账号", count
        return "", count

    def _extract_ip_ranking(self, query: str) -> tuple:
        """兼容旧调用名。"""
        return self._extract_ranking(query)

    def _extract_return_fields(self, query: str) -> str:
        """提取用户明确要求返回的业务字段。"""
        text = query or ""
        text_lower = text.lower()
        fields = []

        def add(value: str) -> None:
            if value and value not in fields:
                fields.append(value)

        if "终端用户" in text:
            add("终端用户")
        if "占比" in text:
            add("流量占比")
        if "ip+username" in text_lower or ("最新" in text and "username" in text_lower):
            add("IP")
            add("Username")
        if "pcdn" in text_lower and "域名数" in text:
            add("PCDN域名数")
        elif "pcdn" in text_lower and ("域名" in text or "清单" in text):
            add("PCDN域名")
        if "cdntype" in text_lower:
            add("CDNType")
        if re.search(r"对应(?:的)?拉流IP|拉流IP明细", text, flags=re.IGNORECASE):
            add("拉流IP明细")
        if "所属地市" in text:
            add("所属地市")
        if "所属IDC客户" in text:
            add("所属IDC客户")
        if "拉流客户名称" in text or "对应客户名称" in text:
            add("拉流客户名称")
        return "、".join(fields)

    def _normalize_settlement_types(self, value: Any) -> List[str]:
        if isinstance(value, str):
            raw_items = re.split(r"[、,，/;；和及]+", value)
        elif isinstance(value, (list, tuple, set)):
            raw_items = list(value)
        else:
            raw_items = []

        normalized = []
        for item in raw_items:
            text = str(item or "").strip()
            if not text:
                continue
            if any(keyword in text for keyword in ["省间", "省际", "跨省", "省外", "外省"]):
                target = "省间结算"
            elif any(keyword in text for keyword in ["省内", "本省"]):
                target = "省内结算"
            else:
                continue
            if target not in normalized:
                normalized.append(target)
        return normalized

    def _extract_settlement_type(self, query: str) -> str:
        """结算类型只根据明确的结算类型短语判定，和本端/对端地域无关。"""
        text = query or ""
        if "结算" not in text:
            return ""

        settlement_types = []
        if re.search(r"(?:省间|省际|跨省|省外|外省)\s*结算", text):
            settlement_types.append("省间结算")
        if re.search(r"(?:省内|本省)\s*结算", text):
            settlement_types.append("省内结算")

        if not settlement_types:
            settlement_types = ["省间结算", "省内结算"]
        return "、".join(settlement_types)

    def _extract_settlement_type_by_llm(self, query: str) -> str:
        """使用模型判断结算类型，避免把结算问题套进普通流量字段。"""
        if "结算" not in (query or ""):
            return ""

        messages = [
            {
                "role": "system",
                "content": (
                    "你是流量分析结算查询的结算类型识别器，只判断“结算类型”。\n"
                    "结算类型只能从“省间结算”“省内结算”中选择，可以多选。\n"
                    "判断规则：\n"
                    "1. 用户提到省间、省际、跨省、省外、外省，选择“省间结算”。\n"
                    "2. 用户提到省内、本省，选择“省内结算”。\n"
                    "3. 用户同时提到两类，两个都返回。\n"
                    "4. 用户只说结算/结算详情/结算数据，但没有说明省间或省内，默认两个都返回。\n"
                    "5. 如果不是结算问题，返回空数组。\n"
                    "严格输出JSON：{\"结算类型\":[\"省间结算\",\"省内结算\"]}"
                ),
            },
            {"role": "user", "content": query or ""},
        ]

        try:
            raw = chat_with_qwen(
                messages,
                model_name=self.model_name,
                api_key=self.api_key,
                temperature=0,
            )
            parsed = safe_json_loads(raw)
        except Exception as exc:
            log.warning("结算类型LLM识别失败: %s", exc)
            return ""

        if not isinstance(parsed, dict):
            return ""
        settlement_types = self._normalize_settlement_types(
            parsed.get("结算类型") or parsed.get("settlement_type") or []
        )
        return "、".join(settlement_types)

    def _is_single_endpoint_query(self, query: str) -> bool:
        """清单、属性、详情类查询不需要虚构对端；普通流量统计仍需对端。"""
        text = query or ""
        text_lower = text.lower()
        if "拉流" in text and any(
            marker in text for marker in ["省外", "外省", "省内", "本省", "跨省"]
        ):
            return False
        relation_markers = ["流出到", "流入到", "来自", "省外", "外省", "省内", "本省", "跨省", "异网"]
        if any(
            keyword in text_lower
            for keyword in ["ai对应ip", "ip+username", "cdntype"]
        ):
            return True
        if any(
            keyword in text
            for keyword in [
                "结算详情", "终端用户", "所属地市", "所属IDC客户",
                "所属客户", "拉流IP明细", "对应拉流IP", "拉流客户名称", "对应客户名称",
                "端口详情", "路由器详情",
            ]
        ):
            return True
        if re.search(r"(?:TOP\s*)?IP(?:清单|列表|明细)", text, flags=re.IGNORECASE) and not any(
            marker in text for marker in relation_markers
        ):
            return True
        if re.search(r"(?:清单|列表|明细)", text) and any(
            keyword in text_lower for keyword in ["ip", "ipv4", "ipv6", "username"]
        ) and not any(
            marker in text for marker in relation_markers
        ):
            return True
        return False

    def _is_router_port_query(self, query: str) -> bool:
        text = (query or "").lower()
        return "端口" in text and any(
            marker in text
            for marker in ["cr路由器", "ip路由", "下行口", "上行口", "客户下"]
        )

    def _extract_router_device_customer_scope(self, query: str) -> str:
        """识别“路由设备IP为X的客户”这类客户范围，不把设备IP拆成本端IP。"""
        match = re.search(
            r"((?:路由设备|路由器|设备)\s*IP)\s*(?:为|是|=|:|：)?\s*"
            r"(\d{1,3}(?:\.\d{1,3}){3})\s*的?\s*(客户|用户)",
            query or "",
            flags=re.IGNORECASE,
        )
        if not match:
            return ""
        prefix = re.sub(r"\s+", "", match.group(1))
        return f"{prefix}为{match.group(2)}的{match.group(3)}"

    def _remove_router_device_customer_scope(self, query: str) -> str:
        """从对端候选文本中移除已经归属本端的设备IP客户范围片段。"""
        return re.sub(
            r"(?:路由设备|路由器|设备)\s*IP\s*(?:为|是|=|:|：)?\s*"
            r"\d{1,3}(?:\.\d{1,3}){3}\s*的?\s*(?:客户|用户)",
            "",
            query or "",
            flags=re.IGNORECASE,
        )

    def _extract_router_port_scope(self, query: str, source: str) -> str:
        customer_port_match = re.search(
            r"(.+?)(?:这个)?客户下\s*(\d+)\s*个?\s*(上行|下行)?端口",
            query or "",
        )
        if customer_port_match:
            customer_name = self._clean_entity_phrase(customer_port_match.group(1))
            port_count = customer_port_match.group(2)
            port_direction = customer_port_match.group(3) or ""
            if customer_name:
                return f"{customer_name}客户下{port_count}个{port_direction}端口"
        range_match = re.search(
            r"(\d{1,3}(?:\.\d{1,3}){3})\s*到\s*(\d{1,3})\s*这些\s*ip",
            query or "",
            flags=re.IGNORECASE,
        )
        if range_match:
            return f"{range_match.group(1)}到{range_match.group(2)}这些IP"
        ip_match = self.ip_pattern.search(query or "")
        if ip_match:
            return ip_match.group(0)
        return source

    def _extract_router_port_condition(self, query: str, source: str) -> str:
        direction_match = re.search(r"(上行|下行)(?:口|端口)", query or "")
        port_direction = direction_match.group(1) if direction_match else ""
        if "客户下" in (query or ""):
            scope = f"客户端口范围={source}"
        elif re.search(r"\d{1,3}(?:\.\d{1,3}){3}\s*到\s*\d{1,3}\s*这些\s*ip", query or "", re.I):
            scope = f"查询IP范围={source}"
        else:
            scope = f"查询IP={source}"
        if port_direction:
            return f"{scope}；端口方向={port_direction}"
        return scope

    def _extract_router_port_flow_direction(self, query: str):
        """路由端口查询中将端口视角流向换算成本端IP/客户视角流向。"""
        text = query or ""
        port_direction_match = re.search(
            r"(上行|下行|UT|DT|ut|dt)(?:口|端口)?",
            text,
        )
        if not port_direction_match:
            return ""

        port_direction = port_direction_match.group(1).lower()
        normalized_port_direction = (
            "上行"
            if port_direction in {"上行", "ut"}
            else "下行"
        )

        has_inflow = "流入" in text
        has_outflow = "流出" in text
        if not has_inflow and not has_outflow:
            return ""
        if has_inflow and has_outflow:
            return ["流入", "流出"]

        port_flow_direction = "流入" if has_inflow else "流出"
        if normalized_port_direction == "上行":
            return port_flow_direction
        return "流出" if port_flow_direction == "流入" else "流入"

    def _extract_merge_value(self, key: str, user_input: str, history: List[dict], fallback_attributes: Dict[str, Any] = None):
        user_input_lower = user_input.lower()
        if key == "时间":
            return self._extract_time_range_safely(user_input, user_input_lower)
        if key == "时间粒度":
            return self._extract_time_granularity(user_input_lower)
        if key == "本端":
            return self._extract_source_end_safely(user_input, user_input_lower, history)
        if key == "对端":
            value = self._extract_destination_end_safely(user_input, user_input_lower, history)
            return self._clean_followup_endpoint_value(value or user_input, endpoint_key="对端")
        if key == "本端业务类型":
            return self._extract_source_type("", user_input_lower)
        if key == "对端业务类型":
            return self._extract_destination_type("", "", user_input_lower)
        if key == "流向":
            return self._extract_explicit_followup_direction(user_input_lower)
        if key == "分组方式":
            return self._extract_grouping_expression(user_input)
        if key == "剔除条件":
            return self._extract_exclusion_expression(user_input)

        extracted_attributes = fallback_attributes if fallback_attributes is not None else self.extract_attributes(user_input, history)
        return extracted_attributes.get(key, "")

    def _clean_followup_endpoint_value(self, value: Any, endpoint_key: str = "对端") -> str:
        """清洗补参句里的方向词和指标尾巴，例如“到上海的流出流量” -> “上海”。"""
        text = self._coerce_text_value(value)
        if not text:
            return ""

        text = re.sub(
            r"^(?:到|至|向|往|去|对端|目的端|目标端)\s*(?:是|为|:|：|=)?\s*",
            "",
            text,
            flags=re.IGNORECASE,
        ).strip()
        text = re.sub(
            r"(?:的)?(?:流入|流出)(?:流量|流速|数据|情况)?$",
            "",
            text,
            flags=re.IGNORECASE,
        ).strip()
        text = re.sub(
            r"(?:流量|流速|数据|情况|统计|分析)$",
            "",
            text,
            flags=re.IGNORECASE,
        ).strip()
        text = self._clean_entity_phrase(text)
        text = self._normalize_endpoint_role_value(text)
        text = self._normalize_region_value(text)
        return text

    def _extract_explicit_followup_direction(self, query_lower: str):
        """补参时只在用户明确说出流向时更新，避免默认双向覆盖历史。"""
        if not query_lower or not re.search(r"流入|流出|双向|交互|上下行|上行下行", query_lower):
            return ""
        return self._extract_flow_direction(query_lower)

    def _sync_endpoint_type(self, attributes: Dict[str, Any], endpoint_key: str, endpoint_value: str, user_input: str):
        if endpoint_key == "本端" and endpoint_value:
            if attributes.get("本端业务类型") and not self._contains_source_type_info(user_input):
                return
            source_type = self._extract_source_type(endpoint_value, user_input.lower())
            if source_type:
                attributes["本端业务类型"] = source_type
        if endpoint_key == "对端" and endpoint_value:
            if attributes.get("对端业务类型") and not self._contains_destination_type_info(user_input):
                return
            destination_type = self._extract_destination_type(endpoint_value, attributes.get("本端", ""), user_input.lower())
            if destination_type:
                attributes["对端业务类型"] = destination_type

    def extract_attributes(self, query: str, history: List[dict] = None) -> Dict[str, Any]:
        """
        提取11个关键属性（移除上行下行）

        Args:
            query: 用户查询文本
            history: 历史对话记录

        Returns:
            包含11个属性的字典
        """
        if history is None:
            history = []

        raw_query = query or ""
        query = re.split(r"\s+--\s*", raw_query, maxsplit=1)[0].strip()
        result = self._default_attribute_result()
        query_lower = query.lower()
        previous_attributes = self._get_previous_attributes(history)
        lai_source, lai_destination = self._extract_source_destination_from_laiyuan(query)
        has_laiyuan_pair = bool(lai_source and lai_destination)
        log.info(
            "属性抽取开始: query=%r, history_len=%s, previous_attributes=%s",
            query,
            len(history),
            previous_attributes,
        )

        result["本端"] = self._prefer_existing_text(
            previous_attributes,
            "本端",
            lambda: self._extract_source_end_safely(query, query_lower, history),
        )
        result["本端"] = self._normalize_endpoint_role_value(result["本端"])
        result["本端"] = self._normalize_region_value(result["本端"])
        source_before_postprocess = result["本端"]
        city_group_expression = self._extract_city_group_expression(query)
        direction_positions = [
            query.find(marker)
            for marker in ["流出到", "流入到", "流出至", "流入至", "流出", "流入"]
            if marker in query
        ]
        city_group_position = query.find(city_group_expression) if city_group_expression else -1
        if (
            city_group_expression
            and not has_laiyuan_pair
            and "地域：" not in query
            and "地域:" not in query
            and (
                not direction_positions
                or city_group_position < min(direction_positions)
            )
        ):
            result["本端"] = city_group_expression
        customer_network_scope = self._extract_customer_network_scope(query)
        if customer_network_scope:
            result["本端"] = customer_network_scope
        router_device_customer_scope = self._extract_router_device_customer_scope(query)
        if router_device_customer_scope:
            result["本端"] = router_device_customer_scope
        is_router_port_query = self._is_router_port_query(query)
        if is_router_port_query:
            result["本端"] = self._extract_router_port_scope(query, result["本端"])
        custom_customer_match = re.search(
            r"自定义客户--(.+?)(?=月均|日均|小时均|流量|流速|数据|$)",
            query,
            flags=re.IGNORECASE,
        )
        if custom_customer_match:
            result["本端"] = custom_customer_match.group(1).strip()
        bracket_customer_match = re.search(r"(?:idc)?客户【([^】]+)】", query, flags=re.IGNORECASE)
        if bracket_customer_match:
            result["本端"] = bracket_customer_match.group(1).strip()
        if "终端用户" in query and "占比" in query:
            result["本端"] = "客户"
        assigned_account_match = re.search(
            r"(?:家宽|企宽|宽带)?账号为(.+?)(?=每天|每小时|按天|按小时|均值|流速|流量|，|。|$)",
            query,
        )
        described_account_match = re.search(
            r"(?:^|[号日，,\s])([^，,\s号日]{1,20}?)这个账号",
            query,
        )
        named_account_match = re.search(
            r"((?:南京的?)?(?:家宽|企宽|宽带)账号|小明家这个账号|示例家庭企宽账号)",
            query,
        )
        if assigned_account_match:
            result["本端"] = assigned_account_match.group(1)
        elif described_account_match:
            result["本端"] = f"{described_account_match.group(1)}账号"
        elif named_account_match:
            account_text = named_account_match.group(1)
            account_text = account_text.replace("这个", "").replace("南京的", "南京")
            result["本端"] = account_text
        account_id_match = re.search(
            r"账号\s*id\s*(?:是|为|:|：|=)?\s*(\d+)",
            query,
            flags=re.IGNORECASE,
        )
        if account_id_match:
            result["本端"] = f"账号ID={account_id_match.group(1)}"
        pulled_ip_match = re.search(
            r"被拉流IP【(\d{1,3}(?:\.\d{1,3}){3})】",
            query,
            flags=re.IGNORECASE,
        )
        if pulled_ip_match:
            result["本端"] = pulled_ip_match.group(1)
        pull_ownership_ip_match = re.search(
            r"拉流IP(\d{1,3}(?:\.\d{1,3}){3})(?=的(?:所属|对应))",
            query,
            flags=re.IGNORECASE,
        )
        if pull_ownership_ip_match:
            result["本端"] = f"拉流IP{pull_ownership_ip_match.group(1)}"
        province_ip_match = re.search(
            r"(江苏|浙江|广东|河南)\s*(IDC|MAN|城域网).{0,12}?IP",
            query,
            flags=re.IGNORECASE,
        )
        if province_ip_match and not is_router_port_query:
            result["本端"] = f"{province_ip_match.group(1)}IP"
        log.info(
            "本端后处理结果: before=%r, after=%r, query=%r",
            source_before_postprocess,
            result["本端"],
            query,
        )

        result["对端"] = self._prefer_existing_text(
            previous_attributes,
            "对端",
            lambda: self._extract_destination_end_safely(query, query_lower, history),
        )
        result["对端"] = self._normalize_endpoint_role_value(result["对端"])
        result["对端"] = self._normalize_region_value(result["对端"])
        destination_before_postprocess = result["对端"]
        if self._looks_like_time_value(result["对端"]):
            result["对端"] = ""
        if account_id_match and result["对端"] in {"账号", "账户", "用户"}:
            result["对端"] = ""
        if (
            "ai对应ip" in query_lower
            and not re.search(r"流出到|流入到|流出至|流入至|流至|流向|来自", query_lower)
        ):
            result["对端"] = ""
        if described_account_match and not re.search(
            r"流出到|流入到|流出至|流入至|流至|流向|来自",
            query_lower,
        ):
            result["对端"] = ""
        log.info(
            "对端后处理结果: before=%r, after=%r, query=%r",
            destination_before_postprocess,
            result["对端"],
            query,
        )
        if "pcdn" in query_lower:
            result["对端"] = "PCDN域名"
        if self._is_single_endpoint_query(query) and "pcdn" not in query_lower:
            result["对端"] = ""
        if is_router_port_query:
            result["对端"] = ""
        province_pattern = "|".join(
            re.escape(province) for province in sorted(PROVINCE_NAMES, key=len, reverse=True)
        )
        pulled_customer_match = re.search(
            rf"({province_pattern})被(?:外省|省外)拉流IP对应客户名称",
            query,
            flags=re.IGNORECASE,
        )
        if pulled_customer_match:
            result["本端"] = pulled_customer_match.group(1)
            result["对端"] = "省外"
        pulling_ip_match = re.fullmatch(
            r"(?:外省|省外)拉流(.+?IP)",
            query.strip(),
            flags=re.IGNORECASE,
        )
        if pulling_ip_match:
            result["本端"] = "省外"
            result["对端"] = pulling_ip_match.group(1)
        if (
            result["本端"]
            and result["对端"]
            and result["本端"] == result["对端"]
            and not re.search(r"流出到|流入到|流出至|流入至|流至|流向|来自", query_lower)
        ):
            result["对端"] = ""

        result["时间"] = self._prefer_existing_text(
            previous_attributes,
            "时间",
            lambda: self._extract_time_range_safely(query, query_lower),
        )
        if result["时间"] in {"指定时间", "指定时间段", "某时间", "某时间段"}:
            result["时间"] = ""
        result["时间粒度"] = self._prefer_existing_text(
            previous_attributes,
            "时间粒度",
            lambda: self._extract_time_granularity(query_lower),
        )

        result["本端业务类型"] = self._prefer_existing_text(
            previous_attributes,
            "本端业务类型",
            lambda: self._extract_source_type(result["本端"], query_lower),
        )
        if province_ip_match and not is_router_port_query:
            result["本端业务类型"] = self._normalize_business_type(
                province_ip_match.group(2)
            )

        result["对端业务类型"] = self._prefer_existing_text(
            previous_attributes,
            "对端业务类型",
            lambda: self._extract_destination_type(result["对端"], result["本端"], query_lower),
        )
        if not result["对端"]:
            result["对端业务类型"] = ""
        if is_router_port_query:
            result["对端业务类型"] = ""
        if not result["对端"] and result["对端业务类型"]:
            if "结算" not in query_lower and not any(k in query_lower for k in ["省外", "省内", "省际", "跨省", "外省", "本省", "pcdn"]):
                result["对端业务类型"] = ""
        if not is_router_port_query:
            self._apply_business_type_fallback(result, query_lower)

        result["分组方式"] = self._prefer_existing_text(
            previous_attributes,
            "分组方式",
            lambda: self._extract_grouping_expression(query),
        )
        result["剔除条件"] = self._prefer_existing_text(
            previous_attributes,
            "剔除条件",
            lambda: self._extract_exclusion_expression(query),
        )
        extracted_combinations = self._extract_traffic_combinations(raw_query)
        if extracted_combinations and self._is_multi_source_inflow_query(raw_query):
            result["本端"] = self._extract_multi_source_inflow_destination(raw_query)
            result["本端业务类型"] = ""
            result["对端"] = ""
            result["对端业务类型"] = ""
        if extracted_combinations:
            explicit_destination_type = (
                "IDC+MAN"
                if re.search(r"对端(?:限制|业务类型)?\s*(?:为|是|:|：|=)?\s*IDC\s*\+\s*MAN", raw_query, re.I)
                else ""
            )
            for combination in extracted_combinations:
                if (
                    result["本端业务类型"]
                    and not combination.get("本端")
                    and not combination.get("本端业务类型")
                ):
                    combination["本端业务类型"] = result["本端业务类型"]
                if explicit_destination_type and not combination.get("对端业务类型"):
                    combination["对端业务类型"] = explicit_destination_type
        result["流量组合"] = extracted_combinations or previous_attributes.get("流量组合", [])
        result["流向"] = self._prefer_existing_text(
            previous_attributes,
            "流向",
            lambda: self._extract_flow_direction(query_lower),
        )
        if extracted_combinations:
            self._apply_traffic_combination_context(result, extracted_combinations)
        router_port_context = (
            is_router_port_query
            or bool(previous_attributes.get("路由端口查询"))
        )
        if router_port_context:
            router_port_flow_direction = self._extract_router_port_flow_direction(query)
            if router_port_flow_direction:
                log.info(
                    "路由端口流向换算: query=%r, before=%r, after=%r",
                    query,
                    result["流向"],
                    router_port_flow_direction,
                )
                result["流向"] = router_port_flow_direction
            elif not re.search(r"流入|流出|双向|交互", query):
                result["流向"] = ""
        result["数据类型"] = self._extract_data_type(query_lower)
        if "终端用户" in query and "占比" in query_lower:
            result["数据类型"] = "占比"
        result["流速单位"] = self._prefer_existing_text(
            previous_attributes,
            "流速单位",
            lambda: self._extract_speed_unit(query),
        )
        ranking_object, ranking_count = self._extract_ip_ranking(query)
        result["排名对象"] = previous_attributes.get("排名对象") or ranking_object
        result["排名数量"] = previous_attributes.get("排名数量") or ranking_count
        result["返回字段"] = (
            previous_attributes.get("返回字段")
            or self._extract_return_fields(query)
        )
        result["补充信息"] = (
            previous_attributes.get("补充信息")
            or self._extract_supplementary_info(query)
        )
        if "结算" in query and "结算详情" not in result["返回字段"]:
            result["返回字段"] = "、".join(
                item for item in [result["返回字段"], "结算详情"] if item
            )
        result["结算类型"] = (
            previous_attributes.get("结算类型")
            or self._extract_settlement_type(query)
        )
        result["单端查询"] = (
            previous_attributes.get("单端查询")
            or self._is_single_endpoint_query(query)
        )
        result["路由端口查询"] = previous_attributes.get("路由端口查询") or is_router_port_query
        result["路由端口条件"] = (
            previous_attributes.get("路由端口条件")
            or (
                self._extract_router_port_condition(query, result["本端"])
                if is_router_port_query
                else ""
            )
        )
        result["模糊匹配"] = self._prefer_existing_value(
            previous_attributes,
            "模糊匹配",
            lambda: self._extract_fuzzy_matching(query_lower),
        )
        if (
            result["模糊匹配"] not in {"", "False", False}
            and "模糊匹配" in result["本端"]
        ):
            result["本端"] = self._coerce_text_value(result["模糊匹配"])

        normalized_result = self._normalize_attribute_values(result)
        log.info(
            "属性抽取归一化结果: query=%r, result=%s",
            query,
            normalized_result,
        )
        return normalized_result

    def check_necessary_attributes(self, attributes: Dict[str, Any]) -> Dict[str, Any]:
        """检查必要属性是否完整，并生成智能引导问题

        Args:
            attributes: 已提取的属性字典

        Returns:
            包含缺失属性、提示信息和是否有缺失的字典
        """
        attributes = self._normalize_attribute_values(attributes)
        missing_attributes = []
        prompts = []

        # 检查本端
        if not attributes.get("本端", "").strip():
            missing_attributes.append("本端")
            # 根据不同场景生成不同的引导问题
            if any(keyword in attributes.get("数据类型", "").lower() for keyword in ["ai", "AI"]):
                prompts.append("麻烦补充下本端信息（AI对应IP具体是哪些？）")
            else:
                prompts.append("请补充本端信息")

        # 检查对端
        if (
            not attributes.get("对端", "").strip()
            and not attributes.get("路由端口查询")
            and not attributes.get("单端查询")
            and not attributes.get("流量组合")
        ):
            missing_attributes.append("对端")
            # 根据不同场景生成不同的引导问题
            if any(keyword in attributes.get("数据类型", "").lower() for keyword in ["流量", "流速"]):
                prompts.append("麻烦补充下对端信息（如：省外、省内、或特定对象）")
            elif any(keyword in attributes.get("数据类型", "").lower() for keyword in ["ip", "网段"]):
                prompts.append("麻烦补充下对端信息（本端IP段）")
            else:
                prompts.append("麻烦补充下对端信息")

        # 检查时间范围
        if not attributes.get("时间", "").strip():
            missing_attributes.append("时间范围")
            # 检查是否有部分时间信息，如"3号到5号"但缺少月份和年份
            query_content = attributes.get("本端", "") + attributes.get("对端", "")
            if re.search(r"\d{1,2}[号日]到\d{1,2}[号日]", query_content):
                prompts.append("请输入具体的月份和年份")
            elif re.search(r"\d{1,2}月到\d{1,2}月", query_content):
                prompts.append("请输入具体的年份")
            elif re.search(r"(第\d+季度)", query_content):
                prompts.append("请输入具体的年份")
            elif re.search(r"(1月份|2月份|3月份|4月份|5月份|6月份|7月份|8月份|9月份|10月份|11月份|12月份)", query_content):
                prompts.append("请输入具体的年份")
            else:
                prompts.append("请输入你要查询的时间范围")

        # 业务类型均为可选字段；用户未明确提及时保持为空，不要求补充
        if not attributes.get("本端业务类型", "").strip():
            source = attributes.get("本端", "")
            is_geographic = self._looks_like_geographic_text(source)

            # 地域场景也不补默认业务类型
            if is_geographic:
                pass
            # 对于客户/IP相关对象，按照框架规则默认留空，不提示
            elif self._is_customer_or_ip_like(source):
                pass
            # 对于其他类型（如IP地址、客户等），默认为空，不要求补充
            else:
                pass

        # 对端业务类型同样可选，未明确提及时保持为空
        if not attributes.get("对端业务类型", "").strip():
            destination = attributes.get("对端", "")
            is_geographic = self._looks_like_geographic_text(destination)

            # 地域场景也不补默认业务类型
            if is_geographic:
                pass
            # 对于客户/IP相关对象，按照框架规则默认留空，不提示
            elif self._is_customer_or_ip_like(destination):
                pass
            # 对于其他类型（如IP地址、客户等），默认为空，不要求补充
            else:
                pass

        return {
            "missing": missing_attributes,
            "prompt": "。".join(prompts) + "。" if prompts else "",
            "has_missing": len(missing_attributes) > 0
        }

    def _clean_entity_phrase(self, text: str) -> str:
        """清理本端/对端短语中的时间和噪音词"""
        if not text:
            return ""
        cleaned = text.strip()
        cleaned = cleaned.lstrip("-")
        cleaned = re.sub(r"^(3a查询|3a)\s*", "", cleaned, flags=re.IGNORECASE)
        # 去除常见前缀
        cleaned = re.sub(r"^(查询|请查询|直询|直查|告诉我|帮我查询下|帮我查询|请帮我|统计|分别统计|按)\s*", "", cleaned)
        cleaned = cleaned.lstrip("后计期")
        cleaned = re.sub(r"^后", "", cleaned)
        # 去除明显时间表达
        time_match = self._extract_time_range(cleaned, cleaned.lower())
        if time_match and cleaned.startswith(time_match):
            cleaned = cleaned[len(time_match):].strip()
        cleaned = re.sub(rf"^(最近|过去|近|本|上|下)\s*({CHINESE_TIME_NUM})?\s*(天|周|星期|月|年)", "", cleaned).strip()
        cleaned = re.sub(r"^(?:\d{2,4}年)?(?:一|两|三|\d+)年", "", cleaned).strip()
        cleaned = cleaned.replace("这个账号", "账号").replace("这个客户", "客户")
        cleaned = cleaned.replace("的家宽账号", "家宽账号").replace("的企宽账号", "企宽账号").replace("的宽带账号", "宽带账号")
        cleaned = cleaned.replace("的账号", "账号").replace("的客户", "客户")
        cleaned = self._strip_endpoint_role_noise(cleaned)
        cleaned = re.sub(r"^\d{1,2}月\d{1,2}日到\d{1,2}日", "", cleaned).strip()
        cleaned = re.sub(r"^\d{1,2}号到\d{1,2}号", "", cleaned).strip()
        cleaned = re.sub(r"^\d{4}[.-]\d{1,2}[.-]\d{1,2}到\d{4}[.-]\d{1,2}[.-]\d{1,2}", "", cleaned).strip()
        cleaned = cleaned.replace("月均流量数据", "").replace("流量数据", "").replace("自定义", "").replace("月均", "")
        cleaned = cleaned.replace("PCDN", "").replace("pcdn", "")
        cleaned = re.sub(r"(流出|流入)?流量占比", "", cleaned)
        # 去除后缀噪音
        cleaned = re.sub(r"(这个客户|这个账号|的流量情况|的流量|的情况|流量情况|流量|流速|统计|分析|情况|均值|峰值|占比|排名|清单|详情|明细|报表汇总|报表)$", "", cleaned).strip()
        cleaned = re.sub(r"的$", "", cleaned).strip()
        # 去除明显类型词
        cleaned = re.sub(r"(IDC\+MAN|IDC|MAN|城域网)$", "", cleaned).strip()
        cleaned = self._strip_endpoint_role_noise(cleaned)
        customer_keywords = ["终端用户", "家宽账号", "企宽账号", "宽带账号", "客户", "账号", "用户", "用户名"]
        for keyword in customer_keywords:
            if keyword in cleaned:
                keyword_idx = cleaned.find(keyword)
                cleaned = cleaned[:keyword_idx + len(keyword)].strip()
                break
        # 归一化空格
        cleaned = re.sub(r"\s+", "", cleaned)
        return cleaned

    def _extract_fuzzy_target(self, query: str) -> str:
        """从'模糊匹配'问题中提取目标对象"""
        if "模糊匹配" not in query:
            return ""
        tail = query.split("模糊匹配", 1)[1].strip()
        tail = re.sub(r"^[：:，,\\s]+", "", tail)
        if not tail:
            return ""
        stop_pattern = r"[，,。；;\s]|流量|统计|情况|数据|省外|省内|流入|流出|过去|最近|近|按月|按天|按季度|在|和|与|及|\d+月|\d+月份|\d+季度|\d+年"
        candidate = re.split(stop_pattern, tail, maxsplit=1)[0].strip()
        candidate = self._clean_entity_phrase(candidate)
        return re.sub(r"(?:客户|账号|用户)$", "", candidate).strip()

    def _looks_like_unknown_customer_subject(self, candidate: str) -> bool:
        value = self._coerce_text_value(candidate)
        if not value or len(value) < 2:
            return False
        if value in UNKNOWN_SUBJECT_NOISE:
            return False
        if self._matches_short_geographic_input(value):
            return False
        if any(marker in value for marker in ["各地市", "各个地市", "地市", "各省", "省内", "省外", "外省", "本省", "全国", "跨省", "省际"]):
            return False
        lowered = value.lower()
        if any(marker in lowered for marker in ["ip", "ipv4", "ipv6", "账号", "账户", "端口", "路由", "as"]):
            return False
        if re.search(r"\d{1,3}(?:\.\d{1,3}){1,3}", value):
            return False
        if re.search(r"^\d+$", value):
            return False
        return True

    def _extract_unknown_customer_subject(self, query: str) -> str:
        text = self._coerce_text_value(query)
        if not text:
            return ""
        if "模糊匹配" in text:
            fuzzy_target = self._extract_fuzzy_target(text)
            return fuzzy_target if self._looks_like_unknown_customer_subject(fuzzy_target) else ""
        text = re.sub(r"^(请帮我|帮我查询下|帮我查询|请查询|查询|统计|分别统计|分析)\s*", "", text)
        candidate = UNKNOWN_SUBJECT_STOP_PATTERN.split(text, 1)[0].strip()
        candidate = BUSINESS_TYPE_PATTERN.sub("", candidate).strip()
        candidate = self._clean_entity_phrase(candidate)
        return candidate if self._looks_like_unknown_customer_subject(candidate) else ""

    def _normalize_region_value(self, value: str) -> str:
        """统一地域表达（外省 -> 省外）"""
        value = self._coerce_text_value(value)
        if not value:
            return value
        value = value.replace("外省", "省外")
        return re.sub(
            r"\s*TOP\s*\d*\s*IP(?:清单|列表|详情)?\s*$",
            "",
            value,
            flags=re.IGNORECASE,
        ).strip()

    def _is_geographic_value(self, value: str) -> bool:
        if not value:
            return False
        # 客户/账号/IP类优先判定为非地域
        if any(k in value for k in ["客户", "账号", "用户", "家宽", "企宽", "宽带", "IP", "ip", "网段", "地址"]):
            return False
        geo, _, _ = extract_geographic_info_and_business_type(value)
        if geo:
            return True
        return any(k in value for k in ["省外", "外省", "省内", "跨省", "省际", "本省", "地市", "各地市", "省", "市", "地区", "全国", "国际", "海外", "AS", "as"])

    def _format_ip_list(self, ips: List[str], bracket: bool) -> str:
        if not ips:
            return ""
        if bracket:
            joined = ", ".join(ips)
            return f"[{joined}]"
        return "、".join(ips)

    def _extract_source_end(self, query: str, query_lower: str, history: List[dict]) -> str:
        """提取本端"""
        # 处理查询文本，去除开头的查询词
        processed_query = query
        for prefix in ["请查询", "帮我查询下", "帮我查询", "告诉我", "直询", "直查", "查询"]:
            if processed_query.startswith(prefix):
                processed_query = processed_query[len(prefix):].strip()
                break

        # 保存原始查询用于后续处理
        original_processed_query = processed_query

        lai_source, _ = self._extract_source_destination_from_laiyuan(processed_query)
        if lai_source:
            return lai_source

        directional_source, _ = self._extract_direction_endpoint_pair(processed_query)
        if directional_source:
            return directional_source

        # 0.0 对端限制场景避免误判为本端
        if "对端限制" in processed_query:
            processed_query = processed_query.replace("对端限制", "").strip()

        # 0.01 客户ID优先识别
        if "客户id" in processed_query.lower():
            customer_id_match = re.search(r"客户id为?(\d+)|客户id:(\d+)|客户id是?(\d+)", processed_query, flags=re.IGNORECASE)
            if customer_id_match:
                return f"客户{customer_id_match.group(1) or customer_id_match.group(2) or customer_id_match.group(3)}"

        # 0.02 拉流IP显式场景
        pull_ip_match = re.search(r"拉流ip(\d{1,3}(?:\.\d{1,3}){3})", processed_query, flags=re.IGNORECASE)
        if pull_ip_match:
            return pull_ip_match.group(1)

        # 0.03 客户--X 形式
        custom_customer_match = re.search(r"客户[-—]+([\u4e00-\u9fa5A-Za-z0-9_]+)", processed_query)
        if custom_customer_match:
            return self._clean_entity_phrase(custom_customer_match.group(1))

        # 0.031 客户下端口场景：客户、端口数量和上下行共同构成本端。
        customer_port_match = re.search(
            r"(.+?)(?:这个)?客户下\s*(\d+)\s*个?\s*(上行|下行)?端口",
            processed_query,
        )
        if customer_port_match:
            customer_name = self._clean_entity_phrase(customer_port_match.group(1))
            port_count = customer_port_match.group(2)
            port_direction = customer_port_match.group(3) or ""
            if customer_name:
                return f"{customer_name}客户下{port_count}个{port_direction}端口"

        # 0.035 AI对应IP 直接识别
        if "ai对应ip" in processed_query.lower():
            return "AI对应IP"

        # 0.035.0 终端用户占比类场景
        if "终端用户" in processed_query and ("占比" in processed_query or "流量占比" in processed_query):
            return "终端用户"

        # 0.035.05 路由设备IP限定的客户范围整体作为本端客户。
        router_device_customer_scope = self._extract_router_device_customer_scope(processed_query)
        if router_device_customer_scope:
            return router_device_customer_scope

        # 0.035.1 省份IP显式识别
        for prov in PROVINCE_NAMES:
            if f"{prov}ip".lower() in processed_query.lower():
                return f"{prov}ip"

        # 0.035.2 被外省拉流IP省份识别
        for prov in PROVINCE_NAMES:
            if f"{prov}被外省拉流IP" in processed_query:
                return f"{prov}被外省拉流IP"

        # 0.035.3 外省城域网流入到场景
        if "外省" in processed_query and "城域网" in processed_query and "流入到" in processed_query:
            return "外省"

        # 0.036 多IP列表优先识别
        ip_matches_early = self.ip_pattern.findall(processed_query)
        if ip_matches_early and len(ip_matches_early) >= 2:
            use_bracket = "这几个地址" in processed_query or "地址" in processed_query
            return self._format_ip_list(ip_matches_early, bracket=use_bracket)

        # 0.037 IP范围优先识别，如"192.0.2.3到170"
        ip_range_early = re.search(r"(\d{1,3}\.\d{1,3}\.\d{1,3})\.(\d{1,3})到(\d{1,3})", processed_query)
        if ip_range_early:
            prefix = ip_range_early.group(1)
            start = ip_range_early.group(2)
            end = ip_range_early.group(3)
            return f"{prefix}.{start}-{prefix}.{end}"

        # 0.04 账号+最新ip+username场景，优先返回账号主体
        if "账号" in processed_query and ("ip+username" in processed_query.lower() or "最新的ip" in processed_query.lower()):
            idx = processed_query.rfind("账号")
            if idx != -1:
                return self._clean_entity_phrase(processed_query[:idx + 2])

        # 0.05 AS/地市路由特殊处理
        if ("AS" in processed_query or "as" in processed_query) and "地市路由" in processed_query:
            return "AS、地市路由"

        # 0.06 显式角色句式，如“常州作为本端的IDC...”
        role_marked_source = self._extract_role_marked_endpoint(processed_query, "本端")
        if role_marked_source:
            return role_marked_source

        # 0.065 “江苏各地市...流出到...”这类场景，先保留明确本端，避免后面的“省内”抢占。
        city_group_expression = self._extract_city_group_expression(processed_query)
        if city_group_expression:
            return city_group_expression

        unknown_customer_subject = self._extract_unknown_customer_subject(processed_query)
        if unknown_customer_subject:
            return unknown_customer_subject

        # 0.07 方向句式，如“常州到南京”“常州流出到南京”
        ip_range_in_query = re.search(r"\d{1,3}(?:\.\d{1,3}){2}\.\d{1,3}到\d{1,3}", processed_query)
        for marker in ["流出到", "流入到", "流出至", "流入至", "流至", "流向", "到"]:
            if marker not in processed_query:
                continue
            if marker == "到" and ip_range_in_query and not any(m in processed_query for m in ["流出到", "流入到", "流向"]):
                continue
            source_part = processed_query.split(marker, 1)[0].strip()
            source = self._normalize_role_endpoint_candidate(source_part, prefer_last_geo=True)
            if source and source not in ["流入", "流出", "流量", "统计", "分析", "数据", "到", "流向", "流出到", "流入到", "流速", "流量值", "均值", "峰值"]:
                return source

        # 0. 处理“A和B交互流量统计”场景
        if "交互" in processed_query and "和" in processed_query:
            left_part = processed_query.split("和", 1)[0].strip()
            left_part = left_part.replace("外省", "").replace("省外", "").strip()
            cleaned = self._clean_entity_phrase(left_part)
            if cleaned:
                return cleaned

        # 0.1 处理“分别统计/分别流入/分别流出”场景
        if "分别" in processed_query and ("流入" in processed_query or "流出" in processed_query):
            # 去除时间段后取“分别流入/分别流出”前的内容
            time_range = self._extract_time_range(processed_query, processed_query.lower())
            temp_query = processed_query.replace(time_range, "") if time_range else processed_query
            split_mark = "分别流入" if "分别流入" in temp_query else ("分别流出" if "分别流出" in temp_query else "分别")
            source_part = temp_query.split(split_mark, 1)[0].strip()
            # 规范化为外省/省内/异网三类
            items = re.split(r"[，、,]", source_part)
            normalized = []
            for item in items:
                item = item.strip()
                if not item:
                    continue
                if "外省" in item or "省外" in item:
                    normalized.append("外省")
                elif "省内" in item:
                    normalized.append("省内")
                elif "异网" in item:
                    normalized.append("异网")
            if normalized:
                # 去重保序
                uniq = []
                for it in normalized:
                    if it not in uniq:
                        uniq.append(it)
                return "、".join(uniq)

        # 0.2 处理“各地市/各个地市”场景
        city_group_expression = self._extract_city_group_expression(processed_query)
        if city_group_expression:
            return city_group_expression

        # 1. 优先处理"从...到..."格式，提取本端
        from_to_pattern = re.compile(r"从(.*?)到(.*?)(?=流量|统计|分析|数据|$)")
        from_to_match = from_to_pattern.search(processed_query)
        if from_to_match:
            source = from_to_match.group(1).strip()
            # 检查是否为日期，如果是则不提取作为本端
            if not re.match(r"^\d+\.\d+\.\d+$|^\d{4}-\d{2}-\d{2}$", source):
                # 去除后续的修饰词
                source = re.split(r"[,，。！？]|\s+流量|\s+统计|\s+分析|\s+数据", source)[0].strip()
                if source and source not in ["流入", "流出", "流量", "统计", "分析", "数据", "到", "流向", "流出到", "流入到", "流速", "流量值", "均值", "峰值"]:
                    return source

        # 1.1 处理省份/地市+类型格式，如"河南man"，候选必须是真实地域
        for province_type_match in re.finditer(r"([\u4e00-\u9fa5]{2,4})(idc|man)", processed_query, flags=re.IGNORECASE):
            province_type_candidate = self._normalize_role_endpoint_candidate(province_type_match.group(1))
            if self._matches_short_geographic_input(province_type_candidate):
                return province_type_candidate

        # 2. 处理"外省...流入到..."格式，提取本端
        if "外省" in processed_query and "流入到" in processed_query:
            # 提取"外省"作为本端
            return "外省"

        # 3. 处理"...城域网流入到..."格式，提取本端
        if "城域网" in processed_query and "流入到" in processed_query:
            # 提取"城域网"前面的内容作为本端
            parts = processed_query.split("城域网")
            if len(parts) >= 2:
                source_part = parts[0].strip()
                if source_part and source_part not in ["流入", "流出", "流量", "统计", "分析", "数据", "到", "流向", "流出到", "流入到", "流速", "流量值", "均值", "峰值"]:
                    if source_part in ["外省", "省外"]:
                        return "外省"
                    return source_part + "城域网"
                elif not source_part:
                    return "城域网"

        # 3.5 拉流相关：省份+ip作为本端，如“江苏ip拉流外省”
        province_ip_match = re.search(r"([\u4e00-\u9fa5]{2,3})ip", processed_query, flags=re.IGNORECASE)
        if province_ip_match:
            if "拉流" not in province_ip_match.group(1) and province_ip_match.group(1) in PROVINCE_NAMES:
                return f"{province_ip_match.group(1)}ip"

        # 3.6 拉流相关：外省/省外作为本端
        if "拉流" in processed_query and ("外省" in processed_query or "省外" in processed_query) and "被" not in processed_query:
            return "外省"

        # 3.7 被拉流IP场景：保留到IP
        if "被" in processed_query and "拉流" in processed_query and ("IP" in processed_query or "ip" in processed_query):
            special_match = re.search(r"([\u4e00-\u9fa5]{2,3})被外省拉流IP", processed_query)
            if special_match:
                return f"{special_match.group(1)}被外省拉流IP"
            bracket_ip = re.search(r"【(\d{1,3}(?:\.\d{1,3}){3})】", processed_query)
            if bracket_ip:
                return bracket_ip.group(1)
            blocked_match = re.search(r"(.+?拉流ip)", processed_query, flags=re.IGNORECASE)
            if blocked_match:
                return blocked_match.group(1)

        # 3.8 “假装账号为111”场景：保留前缀
        account_prefix_match = re.search(r"([\u4e00-\u9fa5A-Za-z0-9_]+账号)为(\d+)", processed_query)
        if account_prefix_match:
            return f"{account_prefix_match.group(1)}{account_prefix_match.group(2)}"

        # 3.8.1 “账号为演示账号001”场景
        account_named_match = re.search(r"账号为([^\s，。,、]+)", processed_query)
        if account_named_match:
            val = account_named_match.group(1).strip()
            if val:
                compact = re.search(r".*?账号\d+", val)
                if compact:
                    return compact.group(0)
                if re.fullmatch(r"\d+", val):
                    return f"账号{val}"
                if "账号" in val:
                    return val

        # 3.9 “演示账号001”场景
        account_name_match = re.search(r"([\u4e00-\u9fa5]{1,6}账号\d+)", processed_query)
        if account_name_match:
            return account_name_match.group(1)

        # 2. 检查是否有账号ID相关信息
        account_pattern = re.compile(r"账号id是?(\d+)|账号为?(\d+)|账号id:(\d+)")
        account_match = account_pattern.search(processed_query)
        if account_match:
            # 返回账号ID作为本端
            return f"账号{account_match.group(1) or account_match.group(2) or account_match.group(3)}"

        # 3. 检查是否有客户ID相关信息
        customer_id_pattern = re.compile(r"客户id为?(\d+)|客户id:(\d+)|客户id是?(\d+)")
        customer_id_match = customer_id_pattern.search(processed_query)
        if customer_id_match:
            # 返回客户ID作为本端
            return f"客户{customer_id_match.group(1) or customer_id_match.group(2) or customer_id_match.group(3)}"

        # 4. 去除开头的模糊匹配标记
        if processed_query.startswith("模糊匹配"):
            fuzzy_target = self._extract_fuzzy_target(processed_query)
            if fuzzy_target:
                return fuzzy_target
            processed_query = processed_query[4:].strip()
            # 提取其他客户名称
            customer_keywords = ["客户", "终端用户", "家宽账号", "企宽账号", "宽带账号", "账号", "用户", "用户名"]
            for keyword in customer_keywords:
                if keyword in processed_query:
                    # 提取包含该关键词的短语
                    customer_pattern = re.compile(r"(.*?" + keyword + r".*?)(?=流出|流入|流向|$|\s+的|\s+下)")
                    customer_match = customer_pattern.search(processed_query)
                    if customer_match:
                        if keyword == "客户" and "这个客户" in customer_match.group(1):
                            return customer_match.group(1).split("这个客户")[0].strip()
                        result = customer_match.group(1).strip()
                        # 去除关键词后面的多余内容
                        if keyword in result:
                            keyword_idx = result.find(keyword)
                            return result[:keyword_idx + len(keyword)].strip()
                        return result

        # 5. 检查是否有IP范围，如"192.0.2.3到170"
        ip_range_pattern = re.compile(r"(\d{1,3}\.\d{1,3}\.\d{1,3})\.(\d{1,3})到(\d{1,3})")
        ip_range_match = ip_range_pattern.search(processed_query)
        if ip_range_match:
            prefix = ip_range_match.group(1)
            start = ip_range_match.group(2)
            end = ip_range_match.group(3)
            return f"{prefix}.{start}-{prefix}.{end}"

        # 6. 检查是否有网段表达，如"192.0.2.6段"
        segment_match = re.search(r"(\d{1,3}(?:\.\d{1,3}){1,3})段", processed_query)
        if segment_match:
            return f"{segment_match.group(1)}段"

        # 7. 检查是否有多个IP地址列表，如"192.0.2.2、192.0.2.10还有192.0.2.9"
        ip_matches = self.ip_pattern.findall(processed_query)
        if ip_matches and len(ip_matches) >= 2:
            use_bracket = "这几个地址" in processed_query or "地址" in processed_query
            return self._format_ip_list(ip_matches, bracket=use_bracket)
        elif ip_matches:
            # 单个IP地址
            return ip_matches[0]

        # 7. 检查是否有客户名称（如【示例单位】）
        customer_pattern = re.compile(r"【(.*?)】")
        customer_match = customer_pattern.search(processed_query)
        if customer_match:
            return customer_match.group(1)

        # 8. 检查是否有"本端业务类型+本端"的格式，如"家宽IP-192.0.2.7"
        source_type_source_pattern = re.compile(r"([^-]+)-(.*?)(?=流出|流入|流向|$)")
        source_type_source_match = source_type_source_pattern.search(processed_query)
        if source_type_source_match:
            return self._clean_entity_phrase(source_type_source_match.group(2).strip())

        # 9. 检查是否有客户/账号相关关键词
        customer_keywords = ["客户", "终端用户", "家宽账号", "企宽账号", "宽带账号", "账号", "用户", "用户名"]
        for keyword in customer_keywords:
            if keyword in processed_query:
                # 提取包含该关键词的短语
                customer_pattern = re.compile(r"(.*?" + keyword + r".*?)(?=流出|流入|流向|$|\s+的|\s+下)")
                customer_match = customer_pattern.search(processed_query)
                if customer_match:
                    if keyword == "客户" and "这个客户" in customer_match.group(1):
                        return customer_match.group(1).split("这个客户")[0].strip()
                    result = customer_match.group(1).strip()
                    result = self._clean_entity_phrase(result)
                    # 去除关键词后面的多余内容
                    if keyword in result:
                        keyword_idx = result.find(keyword)
                        return result[:keyword_idx + len(keyword)].strip()
                    if keyword == "账号" and any(name in result for name in ["小明家", "示例家庭"]) and "账号" not in result:
                        return result + "账号"
                    return result

        if "下" in processed_query and any(kw in processed_query for kw in ["客户", "账号"]):
            # 提取"下"前面的内容作为本端
            before_down = processed_query.split("下")[0].strip()
            if before_down and before_down not in ["流入", "流出", "流向", "到", "流出到", "流入到", "流速", "流量", "统计", "分析"]:
                # 去除"这个客户"等后缀
                if "这个客户" in before_down:
                    return before_down.replace("这个客户", "").strip()
                return before_down

        if "客户" in processed_query:
            # 提取"客户"前面的内容作为本端
            customer_idx = processed_query.find("客户")
            if customer_idx > 0:
                customer_name = processed_query[:customer_idx].strip()
                if customer_name and customer_name not in ["流入", "流出", "流向", "到", "流出到", "流入到", "流速", "流量", "统计", "分析"]:
                    return customer_name

        # 12. 特殊处理：如"小明家这个账号"、"示例家庭企宽账号"
        account_special_patterns = [
            r"(小明家|示例家庭).*?账号",
            r"(.*?家).*?账号"
        ]
        for pattern in account_special_patterns:
            account_match = re.search(pattern, processed_query)
            if account_match:
                return account_match.group(1).strip() + "账号"

        # 13. 提取查询中的名词短语作为本端，排除纯时间、纯数字和纯时间单位的情况
        # 首先移除时间范围
        time_range = self._extract_time_range(query, query_lower)
        if time_range:
            processed_query = processed_query.replace(time_range, "").strip()

        # 然后移除时间粒度
        time_granularity = self._extract_time_granularity(query_lower)
        for granularity_keyword in self.time_granularity_keywords.get(time_granularity, []):
            if granularity_keyword in processed_query:
                processed_query = processed_query.replace(granularity_keyword, "").strip()

        # 移除流向关键词
        for direction_keywords_list in self.direction_keywords.values():
            for keyword in direction_keywords_list:
                if keyword in processed_query:
                    processed_query = processed_query.replace(keyword, "").strip()

        # 移除数据类型关键词
        for data_type_keywords_list in self.data_type_keywords.values():
            for keyword in data_type_keywords_list:
                if keyword in processed_query:
                    processed_query = processed_query.replace(keyword, "").strip()

        # 移除上行下行关键词
        for up_down_keywords_list in self.up_down_keywords.values():
            for keyword in up_down_keywords_list:
                if keyword in processed_query:
                    processed_query = processed_query.replace(keyword, "").strip()

        # 移除流速相关关键词
        flow_rate_keywords = ["流速", "流量", "统计", "分析", "均值", "峰值", "占比", "排名", "明细"]
        for keyword in flow_rate_keywords:
            if keyword in processed_query:
                processed_query = processed_query.replace(keyword, "").strip()

        # 移除TOPIP和清单等关键词
        top_keywords = ["TOPIP", "topip", "清单", "详情", "数据"]
        for keyword in top_keywords:
            if keyword in processed_query:
                processed_query = processed_query.replace(keyword, "").strip()

        if processed_query in ["IDC+MAN", "IDC", "MAN", "城域网"]:
            return ""
        if processed_query and processed_query not in ["流入", "流出", "流向", "到", "流出到", "流入到", "流速", "流量", "统计", "分析"]:
            # 对提取到的本端进行后处理：分离地域信息和业务类型
            geographic_info, _, _ = extract_geographic_info_and_business_type(processed_query)
            return geographic_info if geographic_info else processed_query

        # 14. 从历史中获取本端
        for item in history:
            if isinstance(item, dict) and "intermediate_result" in item:
                ir = item["intermediate_result"]
                # 优先从新的attributes结构中获取
                if "attributes" in ir and ir["attributes"].get("本端"):
                    source_value = str(ir["attributes"]["本端"])
                    # 对历史中的本端也进行地域信息分离
                    geographic_info, _, _ = extract_geographic_info_and_business_type(source_value)
                    return geographic_info if geographic_info else source_value

        # 15. 默认返回空
        return ""

    def _extract_destination_after_direction_marker(self, query: str) -> str:
        """从“流出到/流入到/流向/到”后提取明确对端，优先于省内/省外泛化词。"""
        if not query:
            return ""

        ip_range_in_query = re.search(r"\d{1,3}(?:\.\d{1,3}){2}\.\d{1,3}到\d{1,3}", query)
        for marker in ["流出到", "流入到", "流出至", "流入至", "流至", "流向", "到"]:
            if marker not in query:
                continue
            if marker == "到" and ip_range_in_query and not any(m in query for m in ["流出到", "流入到", "流向"]):
                continue

            destination = query.split(marker, 1)[1].strip()
            if not destination:
                continue
            if re.match(r"^\d+\.\d+\.\d+$|^\d{4}-\d{2}-\d{2}$", destination):
                continue

            destination = re.split(
                r"[,，。！？]|\s+流量|\s+统计|\s+分析|\s+数据|\s+且|\s+并|\s+剔除|\s+按|\s+要求|"
                r"\s+流速|\s+流量值|的?流入|的?流出|流入|流出|均值|\s*峰值|\s*TOPIP|"
                r"\s*清单|\s*详情|\s*占比|IDC|MAN|城域网",
                destination,
                1,
                flags=re.IGNORECASE,
            )[0].strip()
            destination = self._clean_entity_phrase(destination)

            if not destination or destination in ["流入", "流出", "流量", "统计", "分析", "数据"]:
                continue
            if "ip路由" in destination or "端口" in destination:
                return ""
            return destination

        return ""

    def _extract_parallel_region_destinations(self, query: str) -> str:
        """识别“省外流出，省内流入”这类并列地域+流向诉求。"""
        if not query:
            return ""
        normalized = query.replace("外省", "省外").replace("本省", "省内")
        has_outside = "省外" in normalized
        has_inside = "省内" in normalized
        if not (has_outside and has_inside):
            return ""
        if not re.search(r"省外\s*(流入|流出)", normalized) or not re.search(r"省内\s*(流入|流出)", normalized):
            return ""

        destinations = []
        for destination in ["省外", "省内"]:
            if destination in normalized and destination not in destinations:
                destinations.append(destination)
        return "、".join(destinations)

    def _extract_destination_end(self, query: str, query_lower: str, history: List[dict]) -> str:
        """提取对端"""
        if self._contains_destination_type_info(query) and self._is_business_type_only_text(query):
            return ""
        if self._extract_router_device_customer_scope(query):
            query = self._remove_router_device_customer_scope(query)
            query_lower = query.lower()
        # 结算类按本端范围统计，不把时间范围后的描述误抽为对端。
        if "结算" in query_lower:
            return ""

        _, lai_destination = self._extract_source_destination_from_laiyuan(query)
        if lai_destination:
            return lai_destination

        # 明确方向目标优先，如“省内流出到上海”；不能让前面的“省内”覆盖真实对端。
        _, directional_destination = self._extract_direction_endpoint_pair(query)
        if directional_destination:
            return directional_destination

        explicit_direction_destination = self._extract_destination_after_direction_marker(query)
        if explicit_direction_destination:
            return explicit_direction_destination

        parallel_region_destinations = self._extract_parallel_region_destinations(query)
        if parallel_region_destinations:
            return parallel_region_destinations

        generic_region_destinations = self._extract_generic_region_destinations(query_lower)
        if generic_region_destinations:
            return generic_region_destinations

        # 跨省优先（若未出现省内/省外分项）
        if "跨省" in query_lower and not any(k in query_lower for k in ["省外", "外省", "省内", "本省"]):
            return "跨省"
        if "省内" in query_lower:
            return "省内"
        if "省外" in query_lower or "外省" in query_lower:
            return "省外" if "省外" in query_lower else "外省"
        # 对端限制场景：优先省外
        if "对端限制" in query_lower:
            if "省外" in query_lower or "外省" in query_lower or "跨省" in query_lower:
                return "省外" if "省外" in query_lower else "外省"
        # 被拉流场景：如包含外省则对端为外省，否则不填
        if ("被" in query_lower and "拉流" in query_lower):
            if "外省" in query_lower or "省外" in query_lower:
                return "外省" if "外省" in query_lower else "省外"
            return ""

        # 显式角色句式，如“南京作为目的端的IDC+MAN...”
        role_marked_destination = self._extract_role_marked_endpoint(query, "对端")
        if role_marked_destination:
            return role_marked_destination

        # 0. 处理“A和B交互流量统计”场景
        if "交互" in query and "和" in query:
            right_part = query.split("和", 1)[1]
            if "交互" in right_part:
                right_part = right_part.split("交互", 1)[0].strip()
            right_part = right_part.replace("城域网", "").strip()
            cleaned = self._clean_entity_phrase(right_part)
            if cleaned:
                return cleaned

        # 0.1 处理“分别统计/分别流入/分别流出”场景
        if "分别" in query and ("流入" in query or "流出" in query):
            split_mark = "流入" if "流入" in query else "流出"
            parts = query.split(split_mark, 1)
            if len(parts) == 2:
                dest_part = parts[1].strip()
                # 截断到关键分隔符
                dest_part = re.split(r"[，、,]|均值|统计|情况|--", dest_part)[0].strip()
                dest_part = self._clean_entity_phrase(dest_part)
                if dest_part:
                    return dest_part
        # 1. 检查是否有明确的对端信息在补充回答中
        for item in history:
            if isinstance(item, str) and "对端是" in item:
                # 从补充回答中提取对端信息
                end_part = item.split("对端是")[-1].strip()
                if end_part:
                    return end_part

        # 2. 检查是否为时间范围查询，如果是则不提取对端
        time_patterns = [
            r"(从\s*.*?\s*到\s*.*?)(?=流量|统计|分析|数据|$)",
            r"(\d{4}\.\d{1,2}\.\d{1,2}\s*到\s*\d{4}\.\d{1,2}\.\d{1,2})",
            r"(\d{4}-\d{1,2}-\d{1,2}\s*到\s*\d{4}-\d{1,2}-\d{1,2})",
            r"(\d{1,2}月\d{1,2}日\s*到\s*\d{1,2}月\d{1,2}日)",
            r"(\d{1,2}月\s*到\s*\d{1,2}月)",  # 新增：检测月份范围格式
            r"(\d{1,2}月-\d{1,2}月)",  # 新增：检测月份范围格式（短横线）
            r"(\d{1,2}号\s*到\s*\d{1,2}号)",  # 新增：检测日期范围格式，如"1号到3号"
            r"(\d{1,2}号-\d{1,2}号)"  # 新增：检测日期范围格式（短横线）
        ]
        # 检查是否包含时间范围
        has_time_range = False
        for pattern in time_patterns:
            time_match = re.search(pattern, query)
            if time_match:
                has_time_range = True
                break

        # 3. 优先处理"从...到..."格式，提取对端
        from_to_pattern = re.compile(r"从(.*?)到(.*?)(?=流量|统计|分析|数据|$)")
        from_to_match = from_to_pattern.search(query)
        if from_to_match:
            destination = from_to_match.group(2).strip()
            # 检查是否为日期，如果是则不提取作为对端
            if not re.match(r"^\d+\.\d+\.\d+$|^\d{4}-\d{2}-\d{2}$", destination):
                # 去除后续的修饰词
                destination = re.split(r"[,，。！？]|\s+流量|\s+统计|\s+分析|\s+数据", destination)[0].strip()
                if destination and destination not in ["流入", "流出", "流量", "统计", "分析", "数据", "到", "流向", "流出到", "流入到", "流速", "流量值", "均值", "峰值"]:
                    return destination

        # 4. 提取"到"、"流向"、"流出到"、"流入到"等关键词后的内容
        direction_markers = ["流出到", "流入到", "流出至", "流入至", "流至", "流向", "到"]
        ip_range_in_query = re.search(r"\d{1,3}(?:\.\d{1,3}){2}\.\d{1,3}到\d{1,3}", query)
        for marker in direction_markers:
            if marker in query:
                if marker == "到" and ip_range_in_query and not any(m in query for m in ["流出到", "流入到", "流向"]):
                    continue
                parts = query.split(marker)
                if len(parts) >= 2:
                    destination = parts[1].strip()

                    # 检查是否为日期范围，如果是则不提取作为对端
                    date_patterns = [
                        r"^\d+\.\d+\.\d+$|^\d{4}-\d{2}-\d{2}$",
                        r"^\d{1,2}月\d{1,2}日",
                        r"^\d{1,2}日\s*账号",
                        r"^\d{1,2}日\s*的",  # 处理"30日的"格式
                        r"^\d{1,2}月$",  # 新增：检测单独的月份，如"12月"
                        r"^\d{1,2}月\s*到\s*\d{1,2}月$",  # 新增：检测月份范围
                        r"^\d{1,2}月-\d{1,2}月$",  # 新增：检测月份范围（短横线）
                        r"^\d{1,2}号$",  # 新增：检测单独的日期，如"3号"
                        r"^\d{1,2}号\s*到\s*\d{1,2}号$",  # 新增：检测日期范围，如"1号到3号"
                        r"^\d{1,2}号-\d{1,2}号$"  # 新增：检测日期范围（短横线）
                    ]

                    is_date = any(re.match(pattern, destination) for pattern in date_patterns)

                    if is_date or has_time_range:
                        continue

                    # 去除后续的修饰词和条件
                    destination = re.split(r"[,，。！？]|\s+流量|\s+统计|\s+分析|\s+数据|\s+且|\s+并|\s+剔除|\s+按|\s+要求|\s+流速|\s+流量值|\s+均值|\s+峰值|\s+TOPIP|\s+清单|\s+详情|\s+占比|IDC|MAN|城域网", destination)[0].strip()

                    # 端口/IP路由详情不作为对端
                    if "ip路由" in destination or "端口" in destination:
                        return ""

                    # 特殊处理：如果是运营商关键词，直接返回
                    operator_keywords = ["联通", "电信", "移动"]
                    for operator in operator_keywords:
                        if operator in destination:
                            return operator

                    # 特殊处理：如果是地域关键词，直接返回
                    region_keywords = ["省外", "省内", "省际", "跨省", "外省", "本省"]
                    for region in region_keywords:
                        if region in destination:
                            return region

                    if destination and destination not in ["流入", "流出", "流量", "统计", "分析", "数据", "且", "并", "剔除", "按", "要求", "到", "流向", "流出到", "流入到", "流速", "流量值", "均值", "峰值"]:
                        return self._clean_entity_phrase(destination)

        # 5. 检查是否有明确的流向关键词，如"流出到外省"中的"外省"
        # 5. 拉流相关提前处理
        if "拉流" in query_lower:
            # 拉流IP场景默认不填对端
            if "拉流ip" in query_lower:
                return ""
            # 拉流+地市IP场景：优先抽取地市
            city_ip_match = re.search(r"拉流([\u4e00-\u9fa5]{2,3})ip", query, flags=re.IGNORECASE)
            if city_ip_match:
                return city_ip_match.group(1)
            # 其他拉流场景尝试提取地域（如“外省拉流某地IP”）
            geo, _, _ = extract_geographic_info_and_business_type(query)
            if geo:
                parts = [p for p in re.split(r"[，,、]", geo) if p]
                if parts:
                    candidate = parts[-1]
                    if candidate in ["外省", "省外"]:
                        return "省外" if "省外" in query_lower else "外省"
                    if candidate in ["本省"]:
                        return "省内"
                    return candidate
            if "外省" in query_lower or "省外" in query_lower:
                return "省外" if "省外" in query_lower else "外省"

        # 6. 检查是否有明确的流向关键词，如"流出到外省"中的"外省"
        province_keywords = ["省外", "省内", "省际", "跨省", "外省", "本省"]
        matched_provinces = [keyword for keyword in province_keywords if keyword in query_lower]
        if matched_provinces:
            normalized = []
            for k in matched_provinces:
                if k == "外省":
                    normalized.append("省外" if "省外" in query_lower else "外省")
                elif k == "本省":
                    normalized.append("省内")
                else:
                    normalized.append(k)
            if len(matched_provinces) > 1:
                # 去重保序
                uniq = []
                for it in normalized:
                    if it not in uniq:
                        uniq.append(it)
                return "、".join(uniq)
            return normalized[0]
        # 检查是否有运营商关键词
        operator_keywords = ["联通", "电信", "移动"]
        operator_matches = [keyword for keyword in operator_keywords if keyword in query_lower]
        if operator_matches:
            return operator_matches[0]

        # 6. 检查是否有"流入"或"流出"关键词后的地域信息
        flow_geo_pattern = re.compile(r"(流入|流出)(.*?)(?=流量|统计|分析|数据|$)")
        flow_geo_match = flow_geo_pattern.search(query)
        if flow_geo_match:
            geo_info = flow_geo_match.group(2).strip()
            # 去除后续的修饰词
            geo_info = re.split(r"[,，。！？]|\s+流量|\s+统计|\s+分析|\s+数据|\s+TOPIP|\s+清单", geo_info)[0].strip()
            geo_info = self._clean_entity_phrase(geo_info)
            if "ip路由" in geo_info or "端口" in geo_info:
                geo_info = ""
            if any(k in geo_info for k in ["95", "峰值", "均值", "流速"]):
                geo_info = ""
            if geo_info and geo_info not in ["流入", "流出", "流量", "统计", "分析", "数据", "到", "流向", "流出到", "流入到", "流速", "流量值", "均值", "峰值"]:
                return geo_info

        # 7. 从历史中获取对端
        for item in history:
            if isinstance(item, dict) and "intermediate_result" in item:
                ir = item["intermediate_result"]
                # 优先从新的attributes结构中获取
                if "attributes" in ir and ir["attributes"].get("对端"):
                    dest = ir["attributes"]["对端"]
                    if isinstance(dest, list):
                        dest = " ".join([str(d) for d in dest if d])
                    return str(dest)

        # 8. 检查查询中是否有"对端"相关词汇
        if "对端" in query_lower:
            # 提取"对端"后的内容
            end_part = query_lower.split("对端")[-1].strip()
            # 去除"是"、"为"等词
            if end_part.startswith("是"):
                end_part = end_part[1:].strip()
            elif end_part.startswith("为"):
                end_part = end_part[1:].strip()
            # 去除后续的修饰词
            end_part = re.split(r"[,，。！？]|\s+流量|\s+统计|\s+分析|\s+数据", end_part)[0].strip()
            if end_part:
                return end_part

        # 9. 检查是否有明确的对端关键词
        end_keywords = ["相关网络", "网络", "相关系统", "系统", "相关设备", "设备"]
        for keyword in end_keywords:
            if keyword in query_lower:
                return keyword

        # 10. 检查是否为PCDN相关查询
        if "PCDN" in query or "pcdn" in query_lower:
            return "PCDN域名"

        # 11. 检查是否为简短的地理位置描述（如用户直接输入"省外"、"江苏"、"南京"等）
        cleaned_query = query.strip()
        if 2 <= len(cleaned_query) <= 4 and not any(char.isdigit() for char in cleaned_query):
            if self._matches_short_geographic_input(cleaned_query):
                return cleaned_query

        # 13. 默认返回空
        return ""

    def _extract_generic_region_destinations(self, query_lower: str) -> str:
        """识别“省内省际”“省内省外”等未带逐项流向的泛化对端组合。"""
        region_keywords = ["省外", "省内", "省际", "跨省", "外省", "本省"]
        normalized = []
        for keyword in region_keywords:
            if keyword not in query_lower:
                continue
            if keyword == "外省":
                value = "省外" if "省外" in query_lower else "外省"
            elif keyword == "本省":
                value = "省内"
            else:
                value = keyword
            if value not in normalized:
                normalized.append(value)

        if len(normalized) > 1:
            return "、".join(normalized)
        return ""

    def _extract_time_range(self, query: str, query_lower: str) -> str:
        """提取时间范围"""
        cleaned_query = query.strip()
        # 如果输入本身就是简洁的时间表达，直接返回原文（避免不必要的归一化）
        if re.fullmatch(r"\d{1,2}月", cleaned_query):
            return cleaned_query
        if re.fullmatch(r"\d{1,2}-\d{1,2}月", cleaned_query):
            return cleaned_query
        if re.fullmatch(r"\d{1,2}月-\d{1,2}月", cleaned_query):
            return cleaned_query
        if re.fullmatch(r"\d{1,2}号-\d{1,2}号", cleaned_query):
            return cleaned_query
        if "过去一个星期" in query_lower:
            return "过去一个星期"
        if "最近一个星期" in query_lower:
            return "最近一个星期"
        if "近一个星期" in query_lower:
            return "近一个星期"
        if "最近一个月" in query_lower:
            return "最近一个月"

        relative_year_chinese_month_match = re.search(r"(今年|去年|前年|明年)\s*(一|二|三|四|五|六|七|八|九|十|十一|十二)\s*(?:月|月份)", query_lower)
        if relative_year_chinese_month_match:
            return f"{relative_year_chinese_month_match.group(1)}{relative_year_chinese_month_match.group(2)}月份"

        relative_year_month_match = re.search(r"(今年|去年|前年|明年)\s*(\d{1,2})\s*(?:月|月份)", query_lower)
        if relative_year_month_match:
            return f"{relative_year_month_match.group(1)}{relative_year_month_match.group(2)}月份"

        natural_time_phrases = [
            "今天", "昨天", "明天", "前天", "后天",
            "本周至今", "本月至今", "今年至今",
            "上周", "本周", "这周", "下周",
            "上月", "本月", "这个月", "本个月", "下月", "上个月", "下个月",
            "上季度", "本季度", "下季度",
            "去年", "今年", "前年", "明年",
        ]
        for phrase in natural_time_phrases:
            if phrase in query_lower:
                return phrase

        date_token = (
            r"(?:"
            r"\d{4}[./-]\d{1,2}[./-]\d{1,2}|"
            r"\d{4}[./-]\d{1,2}月?|"
            r"\d{4}年\d{1,2}月\d{1,2}[日号]?|"
            r"\d{4}年\d{1,2}月|"
            r"\d{8}|"
            r"\d{1,2}月\d{1,2}[日号]?|"
            r"\d{1,2}[./]\d{1,2}|"
            r"\d{1,2}月|"
            r"\d{1,2}[号日]"
            r")"
        )
        range_connector = r"(?:到|至|-|~|～|—|–)"

        date_range_match = re.search(
            rf"(?:从\s*)?({date_token})\s*{range_connector}\s*({date_token})",
            query,
        )
        if date_range_match:
            return f"{date_range_match.group(1)}到{date_range_match.group(2)}"

        full_date_to_bare_day_match = re.search(
            r"((?:\d{4}[./-]\d{1,2}[./-]\d{1,2})|(?:\d{4}年\d{1,2}月\d{1,2}[日号]?))\s*(到|至|~|～|—|–)\s*(\d{1,2})(?:[日号])?",
            query,
        )
        if full_date_to_bare_day_match:
            return f"{full_date_to_bare_day_match.group(1)}到{full_date_to_bare_day_match.group(3)}"

        single_full_date_match = re.search(
            r"(\d{4}[./-]\d{1,2}[./-]\d{1,2}|\d{4}[./-]\d{1,2}月?|\d{4}年\d{1,2}月\d{1,2}[日号]?|\d{4}年\d{1,2}月|\d{8})",
            query,
        )
        if single_full_date_match:
            return single_full_date_match.group(0).strip()

        single_year_match = re.search(r"(?<!\d)(\d{4})年(?!\d)", query)
        if single_year_match:
            return f"{single_year_match.group(1)}年"

        # 1. 优先匹配季度格式，如"第三季度"、"1-3季度"
        quarter_patterns = [
            (r"第(一|二|三|四)季度", "第{0}季度"),
            (r"第(\d+)季度", "第{0}季度"),
            (r"(\d+-\d+)季度", "{0}季度"),
            (r"(\d+)季度到(\d+)季度", "{0}季度到{1}季度"),
        ]

        for pattern, template in quarter_patterns:
            quarter_match = re.search(pattern, query)
            if quarter_match:
                groups = quarter_match.groups()
                if len(groups) == 1:
                    return template.format(groups[0])
                elif len(groups) == 2:
                    return template.format(groups[0], groups[1])

        # 1.1 匹配短年份表达，如"23年一年"
        short_year_with_one_year = re.search(r"(\d{2})年一年", query)
        if short_year_with_one_year:
            return short_year_with_one_year.group(0)
        short_year_only = re.search(
            r"(?<!\d)(\d{2})年(?:一年)?(?!\d|月)",
            query,
        )
        if short_year_only:
            return f"{short_year_only.group(1)}年"

        # 2. 优先匹配完整的时间范围格式，如"2024.4.1到2024.5.31"、"2024.1.1到5月"
        complete_time_patterns = [
            (r"(\d{4}\.\d{1,2}\.\d{1,2}\s*(?:到|至|-|~|—|–)\s*\d{4}\.\d{1,2}\.\d{1,2})", "{0}"),
            (r"(\d{4}\.\d{1,2}\.\d{1,2}\s*到\s*\d{4}\.\d{1,2}\.\d{1,2})", "{0}"),
            (r"(\d{4}\.\d{1,2}\.\d{1,2}\s*到\s*\d{1,2}[月日])", "{0}"),
            (r"(\d{4}\.\d{1,2}\.\d{1,2}\s*到\s*\d{1,2}月\d{1,2}日)", "{0}"),
            (r"(\d{4}\.\d{1,2}\.\d{1,2}\s*到\s*\d{1,2}\.\d{1,2})", "{0}"),
        ]

        for pattern, template in complete_time_patterns:
            complete_time_match = re.search(pattern, query)
            if complete_time_match:
                return re.sub(r"\s*(?:至|-|~|—|–)\s*", "到", complete_time_match.group(0).strip(), count=1)

        # 3. 匹配简写年份格式，如"25年3月到4月"
        short_year_pattern = re.compile(r"(\d{2})年(\d{1,2}月)到(\d{1,2}月)")
        short_year_match = short_year_pattern.search(query)
        if short_year_match:
            year = short_year_match.group(1)
            start_month = short_year_match.group(2)
            end_month = short_year_match.group(3)
            return f"{year}年{start_month}到{end_month}"

        # 4. 优先匹配短横线格式，如"3-9号"、"3-9"、"1月-3月"、"3-12月"
        # 调整正则表达式顺序，让月份格式优先匹配
        dash_range_pattern = re.compile(r"(\d{1,2}月-\d{1,2}月|\d{1,2}-\d{1,2}月|\d{1,2}-\d{1,2}[号日]?)")
        dash_range_match = dash_range_pattern.search(query)
        if dash_range_match:
            range_text = dash_range_match.group(0).strip()
            # 标准化格式：将短横线转换为"到"
            range_text = range_text.replace("-", "到")

            # 针对不同格式进行标准化处理
            if "月" in range_text:
                # 月份格式："1月-3月" → "1月到3月"（不需要添加"号"）
                # 处理"3-12月"格式：补充起始月份信息
                if "月" in range_text and "到" in range_text:
                    parts = range_text.split("到")
                    if len(parts) == 2:
                        start_part = parts[0]
                        end_part = parts[1]
                        # 如果起始部分没有"月"字，但结束部分有"月"字，则补充起始月份
                        if "月" not in start_part and "月" in end_part:
                            # 提取起始月份数字
                            start_month_match = re.search(r"(\d{1,2})", start_part)
                            if start_month_match:
                                start_month = start_month_match.group(1) + "月"
                                range_text = start_month + "到" + end_part
                return range_text
            else:
                # 日期格式："3-9号" → "3号到9号"
                if "号" not in range_text and "日" not in range_text:
                    range_text = range_text.replace("到", "号到") + "号"
                # 特殊处理："3-9号" → "3号到9号"
                if "号" in range_text and "到" in range_text:
                    parts = range_text.split("到")
                    if len(parts) == 2:
                        start_part = parts[0]
                        end_part = parts[1]
                        if "号" not in start_part and "日" not in start_part:
                            start_part = start_part + "号"
                        range_text = start_part + "到" + end_part
                return range_text

        # 5. 优先匹配"X月X日到X月X日"格式，如"3月10日到30日"
        month_day_range_pattern = re.compile(r"(\d{1,2}月\d{1,2}日到\d{1,2}月\d{1,2}日|\d{1,2}月\d{1,2}日到\d{1,2}日)")
        month_day_range_match = month_day_range_pattern.search(query)
        if month_day_range_match:
            range_text = month_day_range_match.group(0).strip()
            return range_text

        # 6. 优先匹配"X号到Y号"格式，如"3号到9号"
        day_range_pattern = re.compile(r"(\d{1,2}[号日]到\d{1,2}[号日])")
        day_range_match = day_range_pattern.search(query)
        if day_range_match:
            return day_range_match.group(0).strip()

        # 7. 处理"X月X日到Y日"格式，如"3月10日到30日"
        month_day_to_day_pattern = re.compile(r"(\d{1,2}月\d{1,2}日到\d{1,2}日)")
        month_day_to_day_match = month_day_to_day_pattern.search(query)
        if month_day_to_day_match:
            range_text = month_day_to_day_match.group(0).strip()
            return range_text

        # 8. 优先匹配"X月到Y月"格式，如"3月到5月"
        month_range_pattern = re.compile(r"(\d{1,2}月到\d{1,2}月)")
        month_range_match = month_range_pattern.search(query)
        if month_range_match:
            return month_range_match.group(0).strip()

        # 9. 优先匹配"X号至Y号"格式，如"3号至9号"
        day_to_pattern = re.compile(r"(\d{1,2}[号日]至\d{1,2}[号日])")
        day_to_match = day_to_pattern.search(query)
        if day_to_match:
            range_text = day_to_match.group(0).strip()
            # 标准化格式：将"至"转换为"到"
            range_text = range_text.replace("至", "到")
            return range_text

        # 10. 处理"X到Y号"格式，如"3到9号"
        day_to_day_pattern = re.compile(r"(\d{1,2}到\d{1,2}[号日])")
        day_to_day_match = day_to_day_pattern.search(query)
        if day_to_day_match:
            range_text = day_to_day_match.group(0).strip()
            # 标准化格式："3到9号" → "3号到9号"
            range_text = range_text.replace("到", "号到")
            return range_text

        # 11. 处理相对时间表达，如"最近一周"、"过去两个月"
        relative_time_patterns = [
            (rf"最近\s*({CHINESE_TIME_NUM})(个)?\s*(天|日|周|星期|月|季度|季|年)", "最近{0}{1}{2}"),
            (rf"过去\s*({CHINESE_TIME_NUM})(个)?\s*(天|日|周|星期|月|季度|季|年)", "过去{0}{1}{2}"),
            (r"上(周|月|季度|年)", "上{0}"),
            (r"本(周|月|季度|年)", "本{0}"),
            (r"这(周|月|季度|年)", "这{0}"),
            (rf"近\s*({CHINESE_TIME_NUM})(个)?\s*(天|日|周|星期|月|季度|季|年)", "近{0}{1}{2}"),  # 保持原始：近一星期 → 近一星期
        ]

        for pattern, template in relative_time_patterns:
            relative_match = re.search(pattern, query)
            if relative_match:
                groups = relative_match.groups()
                if "{2}" in template:
                    num = groups[0] if len(groups) > 0 else ""
                    mid = "个" if len(groups) > 1 and groups[1] else ""
                    unit = groups[2] if len(groups) > 2 else ""
                    return template.format(num, mid, unit)
                return template.format(*[g for g in groups if g is not None])

        # 12. 处理"从...到..."的复杂时间范围，如"从上周三到这周三"
        from_to_complex_pattern = re.compile(r"(从\s*[上下本这]?[周月季年]?[一二三四五六日天]?到[上下本这]?[周月季年]?[一二三四五六日天])")
        from_to_complex_match = from_to_complex_pattern.search(query)
        if from_to_complex_match:
            return from_to_complex_match.group(0).strip()

        # 13. 更精确的复杂时间范围匹配
        complex_time_patterns = [
            (r"从上周三到这周三", "上周三到这周三"),
            (r"从上周三到本周三", "上周三到本周三"),
            (r"从上周三到周三", "上周三到周三"),
            (r"从上周一到这周五", "上周一到这周五"),
            (r"从上周一到周五", "上周一到周五"),
            (r"从上周一到本周五", "上周一到本周五"),
        ]

        for pattern, replacement in complex_time_patterns:
            if re.search(pattern, query):
                return replacement

        # 14. 处理常见相对时间短语
        common_relative_patterns = [
            (r"最近一周", "最近一周"),
            (r"最近一星期", "最近一星期"),
            (r"近一周", "近一周"),
            (r"近一星期", "近一星期"),
            (r"最近一个月", "最近一个月"),
            (r"最近三个月", "最近三个月"),
            (r"过去一周", "过去一周"),
            (r"过去一星期", "过去一星期"),
            (r"过去一个月", "过去一个月"),
            (r"过去三个月", "过去三个月"),
        ]

        for pattern, replacement in common_relative_patterns:
            if re.search(pattern, query_lower):
                return replacement

        # 15. 匹配多个月份，如"1月份和3月份"
        multi_month_pattern = re.compile(r"(\d+月份和\d+月份|\d+月和\d+月)")
        multi_month_match = multi_month_pattern.search(query)
        if multi_month_match:
            return multi_month_match.group(0).replace("和", "、")

        # 16. 处理简单的日期格式，如"4号"、"3月"等（降低优先级）
        simple_date_pattern = re.compile(r"(\d{1,2}[号日]|\d{1,2}月)")
        simple_date_match = simple_date_pattern.search(query)
        if simple_date_match:
            return simple_date_match.group(0).strip()

        # 17. 匹配完整的"从...到..."格式
        from_to_pattern = re.compile(r"(从\s*\d{4}\.\d{1,2}\.\d{1,2}\s*到\s*\d{4}\.\d{1,2}\.\d{1,2})")
        from_to_match = from_to_pattern.search(query)
        if from_to_match:
            time_range = from_to_match.group(0).strip()
            return time_range

        # 18. 匹配常见时间短语，如"过去两个月"、"近三个月"、"最近一个月"等
        common_time_pattern = re.compile(r"(过去\d+[个两]?月|过去\d+天|过去\d+小时|近\d+[个两]?月|近\d+天|近\d+小时|最近\d+[个两]?月|最近\d+天|最近\d+小时|前\d+[个两]?月|前\d+天|前\d+小时)")
        common_time_match = common_time_pattern.search(query_lower)
        if common_time_match:
            time_text = common_time_match.group(0).strip()
            # 标准化：近三个月 → 最近三个月
            if "近" in time_text and "最近" not in time_text:
                time_text = time_text.replace("近", "最近")
            return time_text

        # 19. 特殊处理常见时间短语
        special_time_phrases = ["过去两个月", "近两个月", "最近两个月", "过去三个月", "近三个月", "最近三个月"]
        for phrase in special_time_phrases:
            if phrase in query_lower:
                # 标准化：近三个月 → 最近三个月
                if phrase.startswith("近"):
                    return "最近" + phrase[1:]
                return phrase

        # 20. 默认返回空
        return ""

    def _extract_source_type(self, source: str, query_lower: str) -> str:
        """提取本端业务类型"""
        explicit_source_type = re.search(
            r"(?:本端|源端)(?:类型|业务类型)?\s*(?:是|为|:|：|=)?\s*(idc\+man|idc|man|城域网)",
            query_lower,
            flags=re.IGNORECASE,
        )
        if explicit_source_type:
            return self._normalize_business_type(explicit_source_type.group(1))

        if not source:
            return ""

        source_lower = source.lower()
        if "交互" in query_lower and "和" in query_lower:
            source_phrase = query_lower.split("和", 1)[0]
            interaction_source_type = self._normalize_business_type(source_phrase)
            if interaction_source_type:
                return interaction_source_type
        source_type_from_flow_phrase = self._extract_type_from_flow_phrase(
            query_lower,
            source,
            endpoint_role="source",
        )
        if source_type_from_flow_phrase:
            return source_type_from_flow_phrase
        explicit_prefix_type = self._extract_prefixed_entity_type(query_lower, source)

        # 1. 优先读取本端文本里的显式类型
        embedded_type = self._normalize_business_type(source_lower)
        if embedded_type:
            return embedded_type

        # 2. 客户/IP相关对象不做地域默认；只有显式类型时才返回
        if self._is_customer_or_ip_like(source) or self.ip_pattern.search(source):
            return explicit_prefix_type
        if "ip" in source_lower:
            return explicit_prefix_type

        # 2.1 特殊：外省城域网流入到场景，本端业务类型为MAN
        if source == "外省" and "城域网" in query_lower and "流入到" in query_lower:
            return "MAN"

        if "来自" in query_lower:
            right_part = query_lower.split("来自", 1)[1]
            if source in {"省外", "外省"} and "城域网" in right_part:
                return "MAN"
            typed_source_phrase = re.split(
                r"的?(?:流入|流出)|流量|统计|分析|数据|[,，。！？；;]",
                right_part,
                1,
            )[0].strip()
            phrase_type = self._normalize_business_type(typed_source_phrase)
            if phrase_type:
                return phrase_type
            source_phrase = self._split_endpoint_tail(right_part)
            phrase_type = self._extract_type_from_endpoint_phrase(source, source_phrase)
            if phrase_type:
                return phrase_type

        # 3. 细分场景：如果出现“IDC流出/流入、MAN流出/流入”，按出现顺序收集
        type_matches = []
        for m in re.finditer(r"(IDC\+MAN|IDC|MAN|城域网)(?=流出|流入)", query_lower, flags=re.IGNORECASE):
            t = m.group(1).upper()
            t = "IDC+MAN" if t == "IDC+MAN" else ("MAN" if t in ["MAN", "城域网"] else ("IDC" if t == "IDC" else "MAN"))
            if t not in type_matches:
                type_matches.append(t)
        if type_matches:
            return "、".join(type_matches)

        # 城域网流入/流出默认作为MAN类型
        if any(k in query_lower for k in ["城域网流入", "城域网流出", "城域网流入到"]):
            return "MAN"

        # 3.9 细分场景：外省、异网、省内分别统计类型
        if source and (("外省" in source) or ("省外" in source)) and "异网" in source and "省内" in source and "分别" in query_lower:
            return "IDC+MAN、城域网、IDC"

        # 4. 地域本端仅提取用户明确给出的业务类型
        if self._looks_like_geographic_text(source):
            # 只在本端片段内读取显式类型，避免把“到外省IDC”里的对端业务类型误给本端。
            source_segment = query_lower
            for marker in ["流出到", "流入到", "流出至", "流入至", "流至", "流向", "到"]:
                if marker in source_segment:
                    source_segment = source_segment.split(marker, 1)[0]
                    break

            ordered_types = []
            for m in re.finditer(r"idc\+man|idc|man|城域网", source_segment, flags=re.IGNORECASE):
                t = m.group(0).upper()
                if t == "IDC+MAN":
                    norm = "IDC+MAN"
                elif t == "IDC":
                    norm = "IDC"
                elif t == "MAN":
                    norm = "MAN"
                else:
                    norm = "MAN"
                if norm not in ordered_types:
                    ordered_types.append(norm)
            if ordered_types:
                return "、".join(ordered_types)
            return ""

        # 5. 检查是否有"本端业务类型+本端"的格式，如"家宽IP-192.0.2.7"
        source_type_pattern = re.compile(r"([^-]+)-(.*?)(?=流出|流入|流向|$)")
        source_type_match = source_type_pattern.search(query_lower)
        if source_type_match:
            source_type = source_type_match.group(1).strip()
            if "idc" in source_type.lower() and ("man" in source_type.lower() or "城域网" in source_type.lower()):
                return "IDC+MAN"
            elif "idc" in source_type.lower():
                return "IDC"
            elif "man" in source_type.lower() or "城域网" in source_type.lower():
                return "MAN"

        # 6. 默认返回空
        return ""

    def _extract_destination_type(self, destination: str, source: str, query_lower: str) -> str:
        """提取对端业务类型"""
        explicit_destination_type = re.search(
            r"(?:对端|目的端|目标端)(?:类型|业务类型)?\s*(?:是|为|:|：|=)?\s*(idc\+man|idc|man|城域网)",
            query_lower,
            flags=re.IGNORECASE,
        )
        if explicit_destination_type:
            return self._normalize_business_type(explicit_destination_type.group(1))

        if not destination:
            return ""

        destination_lower = destination.lower()
        if "交互" in query_lower and "和" in query_lower:
            destination_phrase = query_lower.split("和", 1)[1].split("交互", 1)[0]
            interaction_destination_type = self._normalize_business_type(destination_phrase)
            if interaction_destination_type:
                return interaction_destination_type
        generic_destination = any(
            keyword in destination for keyword in ["省外", "外省", "省内", "本省"]
        )
        source_type_attached_before_destination = False
        if source and generic_destination:
            source_type_attached_before_destination = bool(
                re.search(
                    rf"{re.escape(str(source).lower())}\s*"
                    rf"(?:idc\+man|idc|man|城域网)\s*"
                    rf"{re.escape(destination_lower)}",
                    query_lower,
                )
            )

        destination_type_from_flow_phrase = ""
        if not source_type_attached_before_destination:
            destination_type_from_flow_phrase = self._extract_type_from_flow_phrase(
                query_lower,
                destination,
                endpoint_role="destination",
            )
        if destination_type_from_flow_phrase:
            return destination_type_from_flow_phrase
        has_type_hint = bool(re.search(r"idc\+man|idc|man|城域网", query_lower, flags=re.IGNORECASE))

        embedded_type = self._normalize_business_type(destination_lower)
        if embedded_type:
            return embedded_type

        # 拉流场景也不隐式补业务类型
        if "拉流" in query_lower:
            return ""
        # PCDN域名不设置类型
        if destination == "PCDN域名" or "pcdn" in query_lower:
            return ""
        # 1. 客户/IP相关对象默认留空
        if any(k in destination_lower for k in ["客户", "账号", "用户", "家宽", "企宽", "宽带"]) or self.ip_pattern.search(destination):
            return ""
        if "ip路由" in destination_lower or "端口" in destination_lower:
            return ""

        # “A来自B”中，对端是A；B旁边的类型不能跨越“来自”污染A。
        if "来自" in query_lower and self._looks_like_geographic_text(destination):
            left_part = query_lower.split("来自", 1)[0]
            destination_phrase = re.split(r"[,，。！？]", left_part)[-1].strip()
            phrase_type = self._extract_type_from_endpoint_phrase(destination, destination_phrase)
            if phrase_type:
                return phrase_type
            return ""

        # 3. 检查对端中是否包含类型信息
        destination_lower = destination.lower()
        if "idc" in destination_lower:
            return "IDC"
        elif "城域网" in destination_lower:
            return "城域网"
        elif "man" in destination_lower:
            return "MAN"

        # 3.1 目的端紧跟城域网
        if destination and f"{destination}城域网" in query_lower:
            return "城域网"

        # 4. 仅当当前对端就是省内/省外泛化地域时，读取对应地域旁的类型。
        if any(k in destination for k in ["省外", "外省", "省内", "本省"]):
            dest_types = []
            for m in re.finditer(r"(省外|外省|省内|本省).*?(IDC\+MAN|IDC|MAN)", query_lower, flags=re.IGNORECASE):
                if (
                    self._normalize_region_value(m.group(1))
                    != self._normalize_region_value(destination)
                ):
                    continue
                t = m.group(2).upper()
                if t == "IDC+MAN":
                    norm = "IDC+MAN"
                elif t == "IDC":
                    norm = "IDC"
                else:
                    norm = "MAN"
                if norm not in dest_types:
                    dest_types.append(norm)
            if dest_types:
                return "、".join(dest_types)

        # 5. 地域对端仅提取用户明确给出的邻近业务类型
        if self._looks_like_geographic_text(destination):
            adjacent_destination_type = re.search(
                rf"{re.escape(destination)}\s*(idc\+man|idc|man|城域网)",
                query_lower,
                flags=re.IGNORECASE,
            )
            if adjacent_destination_type:
                return self._normalize_business_type(adjacent_destination_type.group(1))
            return ""

        # 6. 默认返回空
        return ""

    def _extract_time_granularity(self, query_lower: str) -> str:
        """提取时间粒度"""
        explicit_granularity = re.search(
            r"时间粒度\s*(?:是|为|:|：|=)?\s*(逐时|小时|时|天|日|月|季度|全部)",
            query_lower,
        )
        if explicit_granularity:
            return {
                "逐时": "逐时",
                "小时": "逐时",
                "时": "逐时",
                "天": "天",
                "日": "天",
                "月": "月",
                "季度": "季度",
                "全部": "全部",
            }[explicit_granularity.group(1)]

        if any(keyword in query_lower for keyword in ["每日", "每天", "逐日", "逐天", "按日"]):
            return "天"

        # 1. 检查关键词
        for granularity, keywords in self.time_granularity_keywords.items():
            for keyword in keywords:
                if keyword in query_lower:
                    return granularity

        return ""

    def _strip_time_grouping_clauses(self, value: Any) -> str:
        """从历史分组字段中移除时间粒度表达，只保留业务维度分组。"""
        clauses = [
            clause.strip()
            for clause in re.split(r"[；;]", self._coerce_text_value(value))
            if clause.strip()
        ]
        business_clauses = [
            clause
            for clause in clauses
            if not re.fullmatch(
                r"(?:时间粒度\s*(?:是|为|:|：|=)?\s*)?"
                r"(?:按)?(?:月|月份|天|日|小时|时|季度|周|逐时)"
                r"(?:统计|聚合|分组)?|"
                r"每(?:月|天|日|小时|季度|周)(?:统计|聚合)?|"
                r"逐(?:时|小时|天|日|月)(?:统计|聚合)?",
                clause,
                flags=re.IGNORECASE,
            )
        ]
        return "；".join(business_clauses)

    def _extract_grouping_expression(self, query: str) -> str:
        """原样提取业务 group by 表达；时间分组由“时间粒度”承载。"""
        if not query:
            return ""
        patterns = [
            r"按\s*AS\s*和\s*地市路由(?:统计|聚合|分组)?",
        ]
        matches = []
        for pattern in patterns:
            for match in re.finditer(pattern, query, flags=re.IGNORECASE):
                matches.append((match.start(), match.group(0)))
        if not matches:
            return ""
        matches.sort(key=lambda item: item[0])
        return matches[0][1]

    def _extract_exclusion_expression(self, query: str) -> str:
        """原样提取包含剔除或保留语义的完整分句。"""
        if not query:
            return ""
        endpoint_clauses = []
        endpoint_pattern = re.compile(
            r"(本端|对端)\s*"
            r"((?:不需要|无需|无须|不用|不)?\s*"
            r"(?:剔除|排除|过滤|去掉|不要|不包含|不含)"
            r"[^，,。；;！？\n]*)"
        )
        for match in endpoint_pattern.finditer(query):
            clause = f"{match.group(1)}{match.group(2)}".strip()
            clause = re.sub(r"\s+", "", clause)
            if clause and clause not in endpoint_clauses:
                endpoint_clauses.append(clause)
        if endpoint_clauses:
            return "；".join(endpoint_clauses)

        marker_pattern = re.compile(
            r"不需要剔除|无需剔除|无须剔除|不用剔除|不剔除|"
            r"不需要排除|无需排除|无须排除|不用排除|不排除|"
            r"不需要过滤|无需过滤|无须过滤|不用过滤|不过滤|"
            r"剔除|排除|过滤|去掉|不要|不包含|不含",
        )
        marker = marker_pattern.search(query)
        if not marker:
            return ""

        clause_start = marker.start()
        clause_end_candidates = [
            position
            for separator in ["，", ",", "。", "；", ";", "！", "？", "\n", "且", "并且", "后"]
            if (position := query.find(separator, marker.end())) >= 0
        ]
        clause_end = min(clause_end_candidates) if clause_end_candidates else len(query)
        clause = query[clause_start:clause_end].strip()
        clause = re.sub(
            r"的?(?:按月|按天|按日|按小时|逐时|月均|日均|天均|小时均)(?:统计|聚合|分组)?(?:流量|流速|数据)?$",
            "",
            clause,
        ).strip()
        return re.sub(
            r"的(?:IP|ip)?(?:流入|流出)(?:流量|流速|数据)?$",
            "",
            clause,
        ).strip()

    def _should_use_llm_for_traffic_combinations(self, query: str) -> bool:
        text = query or ""
        if not text:
            return False
        if any(keyword in text for keyword in ["分别", "细分", "细化", "区分", "对比"]):
            return any(keyword in text for keyword in ["流入", "流出", "IDC", "MAN", "城域网", "省外", "外省", "省内"])
        region_direction_count = len(
            re.findall(r"(?:省外|外省|省内|本省|省际|跨省).{0,12}?(?:流入|流出)", text)
        )
        return region_direction_count >= 2

    def _extract_traffic_combinations_by_llm(self, query: str) -> List[Dict[str, str]]:
        """使用模型抽取多组合/细分诉求，输出最终本端视角的结构化组合。"""
        if not self._should_use_llm_for_traffic_combinations(query):
            return []

        messages = [
            {
                "role": "system",
                "content": (
                    "你是流量分析流量分析的“流量组合”抽取器，只处理多组合、细分、分别统计、对比类问题。\n"
                    "目标：把用户问题中的多个统计桶抽成结构化列表，字段只能包含："
                    "本端、本端业务类型、对端、对端业务类型、流向。\n"
                    "字段含义必须使用最终查询视角：\n"
                    "- 本端：被查询的主体/公共端/用户权限侧；对端：另一侧。\n"
                    "- 流向：必须从本端视角定义。对端流入本端=流入；本端流出到对端=流出。\n"
                    "- “A、B、C分别流入D”中，D是本端，A/B/C分别是对端，流向=流入。\n"
                    "- “D分别流出到A、B、C”中，D是本端，A/B/C分别是对端，流向=流出。\n"
                    "- “省外流出、省内流入”这类省内/省外桶，若问题已给出公共本端，则对端分别为省外/省内。\n"
                    "业务类型规则：\n"
                    "- IDC、MAN、城域网、IDC+MAN是业务类型，不属于端点名称；城域网归一为MAN。\n"
                    "- 紧邻端点的类型要绑定到该端点，例如外省IDC+MAN -> 对端=省外，对端业务类型=IDC+MAN；"
                    "江苏IDC -> 本端=江苏，本端业务类型=IDC。\n"
                    "完整范围保留规则：\n"
                    "- 端点必须保留用户原文中的完整查询范围，不能把“江苏各个地市/江苏各地市”缩成“江苏”。\n"
                    "- 如果公共本端是“江苏各个地市”，每个组合的本端也应写“江苏各个地市”。\n"
                    "归一化规则：外省归一为省外，本省归一为省内；只输出用户问题明确包含的组合。\n"
                    "不是多组合/细分/分别统计问题时，isCombination=false 且流量组合为空。\n"
                    "严格输出JSON，不要解释：\n"
                    "{\"isCombination\":true,\"流量组合\":["
                    "{\"本端\":\"江苏\",\"本端业务类型\":\"IDC\",\"对端\":\"省外\","
                    "\"对端业务类型\":\"IDC+MAN\",\"流向\":\"流入\"}]}"
                ),
            },
            {"role": "user", "content": query or ""},
        ]

        try:
            raw = chat_with_qwen(
                messages,
                model_name=self.model_name,
                api_key=self.api_key,
                temperature=0,
            )
            parsed = safe_json_loads(raw)
        except Exception as exc:
            log.warning("流量组合LLM抽取失败，使用兼容回退: %s", exc)
            return []

        if isinstance(parsed, list):
            raw_combinations = parsed
        elif isinstance(parsed, dict):
            if parsed.get("isCombination") is False:
                return []
            raw_combinations = (
                parsed.get("流量组合")
                or parsed.get("traffic_combinations")
                or parsed.get("combinations")
                or []
            )
        else:
            return []

        combinations = self._normalize_traffic_combinations(raw_combinations)
        return combinations if len(combinations) >= 2 else []

    def _unique_combination_values(self, combinations: List[Dict[str, str]], key: str) -> List[str]:
        values = []
        for item in combinations or []:
            if not isinstance(item, dict):
                continue
            value = self._coerce_text_value(item.get(key))
            if value and value not in values:
                values.append(value)
        return values

    def _apply_traffic_combination_context(self, result: Dict[str, Any], combinations: List[Dict[str, str]]) -> None:
        if not combinations:
            return

        sources = self._unique_combination_values(combinations, "本端")
        if len(sources) == 1:
            account_match = re.fullmatch(r"(?:家宽|企宽|宽带)?账号为(.+)", sources[0])
            if account_match:
                normalized_source = account_match.group(1).strip()
                for item in combinations:
                    if self._coerce_text_value(item.get("本端")) == sources[0]:
                        item["本端"] = normalized_source
                sources[0] = normalized_source
            if self._is_finer_endpoint_scope(result.get("本端"), sources[0]):
                for item in combinations:
                    if self._coerce_text_value(item.get("本端")) == sources[0]:
                        item["本端"] = result["本端"]
            else:
                result["本端"] = self._normalize_region_value(sources[0])

        destinations = [
            self._normalize_region_value(value)
            for value in self._unique_combination_values(combinations, "对端")
        ]
        if destinations:
            result["对端"] = "、".join(destinations)

        source_types = self._unique_combination_values(combinations, "本端业务类型")
        if len(source_types) == 1:
            result["本端业务类型"] = self._normalize_business_type(source_types[0]) or source_types[0]

        destination_types = self._unique_combination_values(combinations, "对端业务类型")
        if len(destination_types) == 1:
            result["对端业务类型"] = self._normalize_business_type(destination_types[0]) or destination_types[0]
        elif len(destination_types) > 1:
            result["对端业务类型"] = ""

        directions = self._unique_combination_values(combinations, "流向")
        if len(directions) == 1:
            result["流向"] = directions[0]
        elif len(directions) > 1:
            result["流向"] = directions

    def _is_finer_endpoint_scope(self, current_value: Any, candidate_value: Any) -> bool:
        current = self._coerce_text_value(current_value)
        candidate = self._coerce_text_value(candidate_value)
        if not current or not candidate or current == candidate:
            return False
        if candidate in current:
            return True
        if any(marker in current for marker in ["各地市", "各个地市", "全部地市", "各省", "全国各省", "多个", "所有"]):
            current_compact = re.sub(r"(?:各个?|全部)?地市|各省|全国各省|多个|所有", "", current)
            candidate_compact = re.sub(r"(?:各个?|全部)?地市|各省|全国各省|多个|所有", "", candidate)
            return bool(current_compact and current_compact == candidate_compact)
        return False

    def _extract_traffic_combinations(self, query: str) -> List[Dict[str, str]]:
        """按原文顺序保留端点业务类型、对端地域与流向的配对关系。"""
        if not query:
            return []

        if re.search(r"(?:细化|细分).*(?:省外|外省)上下行", query):
            return [
                {"对端": "省外", "流向": "流入"},
                {"对端": "省外", "流向": "流出"},
            ]

        llm_combinations = self._extract_traffic_combinations_by_llm(query)
        if llm_combinations:
            return llm_combinations

        if self._is_multi_source_inflow_query(query):
            combinations = [
                {"对端": "省外", "流向": "流入"},
                {"对端": "异网", "流向": "流入"},
                {"对端": "省内专线", "对端业务类型": "专线", "流向": "流入"},
                {"对端": "省内城域网", "对端业务类型": "MAN", "流向": "流入"},
                {"对端": "省内IDC", "对端业务类型": "IDC", "流向": "流入"},
            ]
            if re.search(
                r"(?:外省|省外)\s*(?:为|是|:|：|=)?\s*IDC\s*\+\s*MAN",
                query,
                flags=re.IGNORECASE,
            ):
                combinations[0]["对端业务类型"] = "IDC+MAN"
            return combinations

        typed_combinations = []
        typed_pattern = re.compile(
            r"(IDC|MAN)\s*(流入|流出)(?:到|至|向)?\s*"
            r"(省外|外省|省内|本省)\s*(IDC\+MAN|IDC|MAN)",
            flags=re.IGNORECASE,
        )
        for match in typed_pattern.finditer(query):
            destination = match.group(3).replace("外省", "省外").replace("本省", "省内")
            typed_combinations.append(
                {
                    "本端业务类型": match.group(1).upper(),
                    "对端": destination,
                    "对端业务类型": match.group(4).upper(),
                    "流向": match.group(2),
                }
            )
        if len(typed_combinations) >= 2:
            return typed_combinations

        compact_query = re.sub(r"\s+", "", query)
        if (
            "省内" in compact_query
            and "省际" in compact_query
            and "流入" in compact_query
            and "流出" in compact_query
        ):
            return [
                {"对端": "省内", "流向": "流入"},
                {"对端": "省内", "流向": "流出"},
                {"对端": "省际", "流向": "流入"},
                {"对端": "省际", "流向": "流出"},
            ]

        combinations = []
        pattern = re.compile(r"(省外|外省|省内|本省)\s*(流入|流出)")
        for match in pattern.finditer(query):
            destination = match.group(1).replace("外省", "省外").replace("本省", "省内")
            combinations.append({"对端": destination, "流向": match.group(2)})
        return combinations if len(combinations) >= 2 else []

    def _is_multi_source_inflow_query(self, query: str) -> bool:
        return all(
            keyword in (query or "")
            for keyword in ["外省", "异网", "省内专线", "省内城域网", "省内IDC", "分别流入"]
        )

    def _extract_multi_source_inflow_destination(self, query: str) -> str:
        destination_match = re.search(r"分别流入\s*([^，。；\s]+)", query or "")
        destination = destination_match.group(1) if destination_match else ""
        return re.sub(
            r"(?:均值流速|平均流速|流量|流速)(?:情况|统计|数据)?$",
            "",
            destination,
        ).strip()

    def _extract_speed_unit(self, query: str) -> str:
        """仅提取用户明确给出的流速单位。"""
        match = re.search(
            r"(?<![A-Za-z])(Gbps|Mbps|Kbps|bps)(?![A-Za-z])",
            query or "",
            flags=re.IGNORECASE,
        )
        if not match:
            return ""
        canonical_units = {
            "gbps": "Gbps",
            "mbps": "Mbps",
            "kbps": "Kbps",
            "bps": "bps",
        }
        return canonical_units[match.group(1).lower()]

    def _extract_flow_direction(self, query_lower: str) -> str:
        """提取流向"""
        explicit_direction = re.search(r"流向\s*(?:是|为|:|：|=)?\s*(流入|流出)", query_lower)
        if explicit_direction:
            return explicit_direction.group(1)

        # “A流入到/至B”描述的是 A -> B；端点抽取以 A 为本端时，流向应为流出。
        if re.search(r"流入(?:到|至)", query_lower):
            return "流出"

        # 异常流量场景优先
        if "被拉流" in query_lower or re.search(r"被.*拉流", query_lower):
            return "被拉流"
        if "拉流" in query_lower:
            return "拉流"
        if "pcdn" in query_lower:
            return ["流入", "流出"]
        if "结算" in query_lower:
            return ["流入", "流出"]
        if "ip+username" in query_lower or "最新的ip" in query_lower:
            return ""
        if "上下行" in query_lower or "上行下行" in query_lower:
            return ["流入", "流出"]

        # 1. 优先检查双向流量关键词（流入流出、双向、交互）
        for keyword in self.direction_keywords.get("流入流出", []):
            if keyword in query_lower:
                return ["流入", "流出"]

        # 2. 检查单向流量关键词
        # 先检查流入，再检查流出（避免"流出流入"被误判为流出）
        has_inflow = False
        has_outflow = False

        for keyword in self.direction_keywords.get("流入", []):
            if keyword in query_lower:
                has_inflow = True
                break

        for keyword in self.direction_keywords.get("流出", []):
            if keyword in query_lower:
                has_outflow = True
                break

        if has_inflow and has_outflow:
            return ["流入", "流出"]
        elif has_inflow:
            return "流入"
        elif has_outflow:
            return "流出"

        # 3. 未明确流向时默认查询双向。
        return ["流入", "流出"]

    def _extract_data_type(self, query_lower: str) -> str:
        """识别指标类型；月均等时间口径由“时间粒度”单独承载。"""
        if re.search(r"95\s*(?:峰值|峰)|95th|95%", query_lower, flags=re.IGNORECASE):
            return "95峰值"
        if "峰值" in query_lower or re.search(r"(?<!95)峰(?!值)", query_lower):
            return "峰值"
        return "均值流速"

    def _extract_exclusion_conditions(self, query_lower: str) -> str:
        """提取剔除条件"""
        exclusion_conditions = []
        query_lower = str(query_lower or "").strip()
        effective_query = re.sub(
            r"(?:不|无需|无须|不用|不需要)\s*(?:剔除|排除|过滤|去掉)"
            r".*?(?=[,，。！？；;]|但(?:是)?|同时|且|并|$)",
            "",
            query_lower,
        )

        # 检查"剔除"或"排除"关键字
        exclusion_keywords = ["剔除", "排除", "过滤", "去掉", "不要", "提出", "除了", "不含"]
        for keyword in exclusion_keywords:
            if keyword in effective_query:
                idx = effective_query.index(keyword)
                # 提取后续内容，直到遇到标点、流量关键词或结束
                exclusion_part = effective_query[idx+len(keyword):]
                # 分割多个剔除条件
                # 停止条件：遇到标点、流量相关关键词或其他条件关键词
                stop_pattern = r"[,，。！？]|\s+流量|\s+统计|\s+分析|\s+数据|\s+且|\s+并|\s+按|\s+要求|\s+月均|\s+均值"
                # 只提取第一个停止条件之前的内容
                exclusion_part = re.split(stop_pattern, exclusion_part)[0].strip()
                if exclusion_part:
                    exclusion_part = re.sub(r"^(条件|过滤条件|排除条件)?\s*(?:是|为|:|：|=)", "", exclusion_part).strip()
                    # 分割多个剔除条件，使用和、或、顿号等分隔符
                    conditions = re.split(r"和|或|、|，", exclusion_part)
                    for cond in conditions:
                        cond = cond.strip()
                        if cond:
                            # 去除条件中的"了"、"的"等助词
                            cond = re.sub(r"[了的]", "", cond)
                            # 去除条件中的"的"字结尾
                            if cond.endswith("的"):
                                cond = cond[:-1]
                            # 标准化常见剔除条件
                            if "天翼云" in cond and "cdn" in cond.lower():
                                exclusion_conditions.append("天翼云CDN")
                            elif "天翼云" in cond:
                                exclusion_conditions.append("天翼云")
                            elif "天翼看家" in cond:
                                exclusion_conditions.append("天翼看家")
                            else:
                                exclusion_conditions.append(cond)

        # 特殊处理：如果同时包含"天翼云"和"天翼看家"，确保两者都被提取
        if "天翼云" in effective_query and "天翼看家" in effective_query:
            if "天翼云" not in exclusion_conditions:
                exclusion_conditions.append("天翼云")
            if "天翼看家" not in exclusion_conditions:
                exclusion_conditions.append("天翼看家")

        if not exclusion_conditions:
            return ""
        if len(exclusion_conditions) == 1:
            return exclusion_conditions[0]
        return exclusion_conditions

    def _extract_fuzzy_matching(self, query_lower: str) -> str:
        """提取模糊匹配标志"""
        if "模糊匹配" in query_lower:
            target = self._extract_fuzzy_target(query_lower)
            return target if target else "True"
        return "False"

    def _extract_supplementary_info(self, query: str) -> str:
        """提取补充信息"""
        supplementary_info = []
        query_lower = query.lower()

        def normalize(value: str) -> str:
            value = str(value or "").strip()
            return re.sub(
                r"^(?:输出|返回|生成|展示|转成|转为|改成|改为|换成|画|看|对应的?)",
                "",
                value,
            ).strip()

        def add(value: str) -> None:
            value = normalize(value)
            value = str(value or "").strip()
            if not value:
                return
            if any(existing == value or value in existing for existing in supplementary_info):
                return
            supplementary_info[:] = [
                existing
                for existing in supplementary_info
                if existing not in value
            ]
            supplementary_info.append(value)

        chart_keywords = [
            "趋势图", "折线图", "曲线图", "柱状图", "条形图",
            "饼图", "散点图", "面积图", "热力图", "图表",
        ]
        for keyword in chart_keywords:
            if keyword in query:
                add(keyword)

        # 检查特殊输出/展示要求。清单、详情等已有结构化字段，不放这里。
        output_keywords = ["趋势", "报表汇总", "明细数据", "详情数据", "汇总", "分布", "报表"]
        for keyword in output_keywords:
            if keyword == "趋势" and any("趋势图" in item for item in supplementary_info):
                continue
            if keyword in query_lower:
                add(keyword)

        # 检查特殊细分要求
        breakdown_keywords = ["细化", "细分", "区分", "分别统计"]
        for keyword in breakdown_keywords:
            if keyword in query_lower:
                add(keyword)
                break

        return "、".join(supplementary_info)

    def smart_merge_attributes(self, existing_attributes: Dict[str, Any], user_input: str, history: List[dict] = None) -> Dict[str, Any]:
        """智能合并属性：只更新用户补充的属性，保留已有属性

        Args:
            existing_attributes: 已有的属性字典
            user_input: 用户补充的输入
            history: 历史对话记录

        Returns:
            智能合并后的属性字典
        """
        if history is None:
            history = []

        # 1. 智能识别用户补充的属性类型
        existing_attributes = self._normalize_attribute_values(existing_attributes)
        merged_attributes = existing_attributes.copy()
        traffic_combinations = self._extract_traffic_combinations(user_input)
        if traffic_combinations:
            merged_attributes["流量组合"] = traffic_combinations
        ranking_object, ranking_count = self._extract_ip_ranking(user_input)
        if ranking_object:
            merged_attributes["排名对象"] = ranking_object
            merged_attributes["排名数量"] = ranking_count

        # 2. 根据用户输入内容，智能判断补充的属性类型
        supplemented_attributes = self._identify_supplemented_attributes(user_input, history)
        fallback_attributes = None

        # 3. 只更新用户明确补充的属性
        for key in supplemented_attributes:
            if key not in {
                "时间", "时间粒度", "本端", "对端", "本端业务类型",
                "对端业务类型", "分组方式", "剔除条件", "流向"
            } and fallback_attributes is None:
                fallback_attributes = self.extract_attributes(user_input, history)

            value = self._extract_merge_value(key, user_input, history, fallback_attributes)

            # 只有当提取到有效值时才更新
            if value and value != existing_attributes.get(key, ""):
                merged_attributes[key] = value
                self._sync_endpoint_type(merged_attributes, key, value, user_input)

        for endpoint_key in ("本端", "对端"):
            endpoint_value = merged_attributes.get(endpoint_key, "")
            if endpoint_value:
                endpoint_value = self._normalize_endpoint_role_value(endpoint_value)
                endpoint_value = self._normalize_region_value(endpoint_value)
            if endpoint_value and self._looks_like_time_value(endpoint_value):
                endpoint_value = ""
            if not endpoint_value:
                endpoint_value = self._recover_endpoint_from_history(endpoint_key, history)
                self._sync_endpoint_type(merged_attributes, endpoint_key, endpoint_value, user_input)
            merged_attributes[endpoint_key] = endpoint_value

        return merged_attributes

    def _contains_time_info(self, user_input: str) -> bool:
        """检查用户输入是否包含时间信息"""
        for pattern in TIME_INFO_PATTERNS:
            if re.search(pattern, user_input):
                return True
        return False

    def _get_requested_attributes_from_history(self, history: List[dict]) -> List[str]:
        """从历史对话中分析系统要求补充的属性"""
        requested_attributes = []

        for item in reversed(history):
            if isinstance(item, dict):
                prompt = item.get("analysis_result", "")
                if not prompt and item.get("role") == "assistant":
                    prompt = item.get("content", "")
                if not prompt:
                    continue

                # 分析提示词，确定要求补充的属性
                if any(word in prompt for word in ["时间", "月份", "年份", "日期", "时间范围"]):
                    requested_attributes.append("时间")
                if any(word in prompt for word in ["本端", "源端", "来源", "本端信息"]):
                    requested_attributes.append("本端")
                if any(word in prompt for word in ["对端", "目标", "目的地", "对端信息"]):
                    requested_attributes.append("对端")
                if any(word in prompt for word in ["时间粒度", "统计粒度", "按什么时间"]):
                    requested_attributes.append("时间粒度")
                if "分组方式" in prompt:
                    requested_attributes.append("分组方式")

                # 如果找到了要求，就停止搜索更早的历史
                if requested_attributes:
                    break

        return list(set(requested_attributes))

    def _identify_supplemented_attributes(self, user_input: str, history: List[dict]) -> List[str]:
        """智能识别用户补充的属性类型"""
        supplemented_attributes = []

        # 1. 首先检查历史对话中系统要求补充的属性
        requested_attributes = self._get_requested_attributes_from_history(history)

        if (
            "对端" in requested_attributes
            and self._matches_short_geographic_input(user_input)
        ):
            return ["对端"]
        if (
            "本端" in requested_attributes
            and self._matches_short_geographic_input(user_input)
        ):
            return ["本端"]

        # 2. 检查用户输入是否包含对应属性的信息
        for attr in requested_attributes:
            if attr == "时间":
                if self._contains_time_info(user_input):
                    supplemented_attributes.append(attr)
            elif self._contains_attribute_info(attr, user_input):
                supplemented_attributes.append(attr)

        if self._contains_source_type_info(user_input):
            supplemented_attributes.append("本端业务类型")
        if self._contains_destination_type_info(user_input):
            supplemented_attributes.append("对端业务类型")
        if self._contains_time_granularity_info(user_input):
            supplemented_attributes.append("时间粒度")
        if self._contains_exclusion_expression(user_input):
            supplemented_attributes.append("剔除条件")
        if self._contains_data_type_info(user_input):
            supplemented_attributes.append("数据类型")
        explicit_direction = self._extract_explicit_followup_direction(user_input.lower())
        if explicit_direction:
            supplemented_attributes.append("流向")

        # 3. 如果没有明确的历史要求，根据内容智能判断
        if not supplemented_attributes:
            # 时间属性不再用规则判断“像不像时间”，直接交给时间专用LLM抽取。
            supplemented_attributes.append("时间")

            # 检查本端信息
            if self._contains_source_info(user_input):
                supplemented_attributes.append("本端")

            # 检查对端信息
            if self._contains_destination_info(user_input):
                supplemented_attributes.append("对端")

        return list(dict.fromkeys(supplemented_attributes))

    def _contains_attribute_info(self, attribute: str, user_input: str) -> bool:
        """检查用户输入是否包含特定属性的信息"""
        if attribute == "时间":
            return self._contains_time_info(user_input)
        elif attribute == "本端":
            return self._contains_source_info(user_input)
        elif attribute == "对端":
            return self._contains_destination_info(user_input)
        elif attribute == "时间粒度":
            return self._contains_time_granularity_info(user_input)
        elif attribute == "分组方式":
            return bool(self._extract_grouping_expression(user_input))
        elif attribute == "剔除条件":
            return self._contains_exclusion_expression(user_input)
        return False

    def _contains_time_granularity_info(self, user_input: str) -> bool:
        """检查用户输入是否包含时间粒度信息"""
        return bool(
            any(keyword in user_input for keyword in TIME_GRANULARITY_INPUT_KEYWORDS)
            or re.search(
                r"时间粒度\s*(?:是|为|:|：|=)?\s*(?:逐时|小时|时|天|日|月|季度|周)",
                user_input,
            )
        )

    def _contains_exclusion_expression(self, user_input: str) -> bool:
        return bool(self._extract_exclusion_expression(user_input))

    def _contains_data_type_info(self, user_input: str) -> bool:
        return bool(
            re.search(
                r"95\s*(?:峰值|峰)|95th|95%|峰值|峰流量|均值流速|平均流速",
                user_input or "",
                flags=re.IGNORECASE,
            )
        )

    def _looks_like_time_only_input(self, user_input: str) -> bool:
        """判断输入是否基本只是时间补充，避免“到”被误识别为对端。"""
        text = (user_input or "").strip()
        if not text or not self._contains_time_info(text):
            return False
        time_range = self._extract_time_range(text, text.lower())
        if not time_range:
            return False
        compact_text = re.sub(r"[\s，,。；;：:]", "", text)
        compact_time = re.sub(r"[\s，,。；;：:]", "", time_range)
        return compact_text in {
            compact_time,
            f"从{compact_time}",
            f"时间{compact_time}",
            f"时间范围{compact_time}",
        }

    def _contains_source_info(self, user_input: str) -> bool:
        """检查用户输入是否包含本端信息"""
        return any(keyword in user_input for keyword in SOURCE_INFO_KEYWORDS)

    def _contains_destination_info(self, user_input: str) -> bool:
        """检查用户输入是否包含对端信息"""
        if self._contains_destination_type_info(user_input) and self._is_business_type_only_text(user_input):
            return False

        # 1. 检查方向性关键词
        if any(keyword in user_input for keyword in DESTINATION_DIRECTION_KEYWORDS):
            return True

        # 2. 检查常见的地区/地域信息（如省外、省内、地市、省份等）
        if any(keyword in user_input for keyword in REGION_INFO_KEYWORDS):
            return True

        # 3. 检查是否为简短的地理位置描述（通常1-4个字符）
        # 如"省外"、"省内"、"北京"、"上海"等
        return self._matches_short_geographic_input(user_input)
