"""二级场景分类。"""

import re

import toml

from config import CommonConfig
from models import build_qwen_chain
from .attribute_extraction_service import CITY_NAMES, PROVINCE_NAMES
from utils.json_utils import safe_json_loads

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

log = CommonConfig.log

# 场景映射字典
SCENE_MAPPING = {
    "流量流向分析": {
        "地域流量分析": ["地市", "省际"],
        "客户流量分析": ["客户", "账号"],
        "IP流量分析": ["IP", "端口", "网段"]
    },
    "流量成分分析": {
        "流量成分分析": ["终端用户"]
    },
    "异常流量分析": {
        "PCDN流量分析": ["账号"],
        "IP流量分析": ["IP"],
        "客户流量分析": ["客户"]
    }
}

IP_PATTERN = re.compile(r'\d{1,3}(?:\.\d{1,3}){3}')
CIDR_PATTERN = re.compile(r'\d{1,3}(?:\.\d{1,3}){1,3}(?:/\d{1,2})?')
SPECIAL_REGION_TERMS = ['外省', '省内', '省外', '本省', '全国', '跨省', '省际', '国际', '海外']
LOCATION_TERMS = sorted(set(PROVINCE_NAMES + CITY_NAMES + SPECIAL_REGION_TERMS), key=len, reverse=True)
LOCATION_PATTERN = re.compile('|'.join(re.escape(term) for term in LOCATION_TERMS))
CUSTOMER_PATTERN = re.compile(r'【.*?】')
ORG_NAME_PATTERN = re.compile(
    r'[\u4e00-\u9fa5A-Za-z0-9（）()·]{2,}?(?:股份有限公司|有限责任公司|有限公司|集团公司|'
    r'网络科技公司|科技公司|信息技术公司|集团|公司|企业|学校|医院|银行|大学|学院|'
    r'研究院|研究所|委员会|管理局|公安局|气象局|司法局|财政局|税务局|交通局|教育局|中心|协会)'
)
ACCOUNT_PATTERN = re.compile(r'账号[^，。！？]*|客户id[^，。！？]*|客户ID[^，。！？]*')
SCENE_TOKEN_PATTERN = re.compile(
    r'客户|账号|IP|ip|地址|网段|端口|路由器|地域|地市|省份|省际|家企宽|结算详情|气象局|公安局|示例家庭|客户id|客户ID|公司|有限公司|集团|企业|IDC\+MAN|IDC|MAN|联通|外省|省内|省外|全国|跨省|异网|专线|城域网|AI|服务器|集群'
)
DESTINATION_KEYWORDS = ['到', '流入', '流出到', '流向', '对端', '流入到', '流出']
SOURCE_KEYWORDS = ['从', '本端', '源', '查询', '统计']
REGION_KEYWORDS = LOCATION_TERMS
CUSTOMER_KEYWORDS = ['气象局', '公安局', '客户id', '客户ID', '示例家庭', '账号', '客户', '有限公司', '公司', '集团', '企业']
CUSTOMER_SCENE_KEYWORDS = [
    '气象局', '公安局', '客户id', '客户id为', '客户id:', '客户ID', '客户ID为', '客户ID:',
    '示例家庭', '账号', '客户', '有限公司', '公司', '集团', '企业'
]
ACCOUNT_SCENE_KEYWORDS = ['账号', '家企宽账号', '企宽账号', '宽带账号', '账号id', '账号id:', '小明家', '示例家庭']
REGION_SCENE_KEYWORDS = ['地域', '地市', '省份', '省际', '家企宽', '结算详情', '各个地市']
ABNORMAL_SCENE_KEYWORDS = ['拉流', 'PCDN', 'pcdn']
IP_RELAX_TERMS = ["广东ip", "浙江ip", "山东ip", "江苏ip", "单ip", "topip", "对应ip", "ip地址", "ip+username"]
NON_IP_DETAIL_TERMS = ["客户", "账号", "示例家庭", "家企宽", "气象局", "公安局"]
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

class SceneClassifier:
    """
    二级场景分类器：地域流量分析、客户流量分析、IP流量分析
    基于历史对话和实体识别分词列表，通过通义千问判断本端(source)与目的端(destination)。
    """
    def __init__(self, llm_chain: LLMChain):
        self.chain = llm_chain

    def _extract_keywords(self, text: str):
        ip_matches = IP_PATTERN.findall(text)
        cidr_matches = CIDR_PATTERN.findall(text)
        location_matches = LOCATION_PATTERN.findall(text)
        org_matches = self._extract_customer_matches(text)
        keyword_matches = SCENE_TOKEN_PATTERN.findall(text)
        return list(set(ip_matches + cidr_matches + location_matches + org_matches + keyword_matches))

    def _build_result(self, status_code, secondary_scene, prompt, keywords, source, destination):
        def normalize_endpoint(value):
            if isinstance(value, list):
                return "、".join(str(item).strip() for item in value if str(item).strip())
            return str(value or "").strip()

        return {
            'status_code': status_code,
            'secondary_scene': secondary_scene,
            'prompt': prompt,
            'intermediate_result': {
                'keywords': keywords,
                'attributes': {
                    '本端': normalize_endpoint(source),
                    '对端': normalize_endpoint(destination)
                }
            }
        }

    def _contains_any(self, text, keywords):
        return any(keyword in text for keyword in keywords)

    def _dedupe_matches(self, matches):
        deduped = []
        for match in matches:
            if match and match not in deduped:
                deduped.append(match)
        return deduped

    def _extract_customer_matches(self, text):
        matches = CUSTOMER_PATTERN.findall(text) + ORG_NAME_PATTERN.findall(text)
        cleaned = []
        for match in matches:
            value = re.sub(
                r"^(请帮我|帮我查询下|帮我查询|请查询|查询|统计|分别统计|分析|模糊匹配)\s*",
                "",
                match.strip(),
            )
            if value:
                cleaned.append(value)
        return self._dedupe_matches(cleaned)

    def _extract_unknown_customer_subject(self, text):
        source_text = str(text or "").strip()
        if "模糊匹配" in source_text:
            source_text = source_text.split("模糊匹配", 1)[1].strip()
        source_text = re.sub(
            r"^(请帮我|帮我查询下|帮我查询|请查询|查询|统计|分别统计|分析|模糊匹配)\s*",
            "",
            source_text,
        )
        candidate = UNKNOWN_SUBJECT_STOP_PATTERN.split(source_text, 1)[0].strip()
        candidate = re.sub(r"^[：:，,\s]+", "", candidate)
        candidate = BUSINESS_TYPE_PATTERN.sub("", candidate).strip()
        if not candidate:
            return ""
        if candidate in UNKNOWN_SUBJECT_NOISE:
            return ""
        if candidate in LOCATION_TERMS or candidate in PROVINCE_NAMES or candidate in CITY_NAMES:
            return ""
        if any(marker in candidate for marker in ["各地市", "各个地市", "地市", "各省", "省内", "省外", "外省", "本省", "全国", "跨省", "省际"]):
            return ""
        if any(marker in candidate.lower() for marker in ["ip", "ipv4", "ipv6", "账号", "端口", "路由", "as"]):
            return ""
        if re.search(r"\d{1,3}(?:\.\d{1,3}){1,3}", candidate):
            return ""
        if re.search(r"^\d+$", candidate):
            return ""
        return candidate if len(candidate) >= 2 else ""

    def _extract_endpoint_matches(self, text, candidates):
        return self._dedupe_matches([match for match in candidates if match and match in text])

    def _prefer_customer_endpoint_matches(self, endpoints, customer_matches):
        customer_set = set(customer_matches)
        preferred = [endpoint for endpoint in endpoints if endpoint in customer_set]
        return preferred or endpoints

    def _clean_direction_endpoint_text(self, text):
        cleaned = str(text or "").strip()
        cleaned = re.sub(r"^(查询|请查询|帮我查询下|帮我查询|请帮我|告诉我|统计|分析)\s*", "", cleaned)
        cleaned = re.split(r"的?流量|流量|统计|分析|数据|[,，。！？；;]", cleaned, 1)[0].strip()
        return cleaned

    def _as_endpoint_list(self, value):
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        value = str(value or "").strip()
        if not value:
            return []
        return [item.strip() for item in re.split(r"[、,，]+", value) if item.strip()]

    def _endpoint_from_attributes(self, attributes):
        attributes = attributes or {}
        return (
            self._as_endpoint_list(attributes.get("本端")),
            self._as_endpoint_list(attributes.get("对端")),
        )

    def _looks_like_time_endpoint(self, value):
        text = str(value or "").strip()
        if not text:
            return False
        return bool(
            re.search(r"\d{4}[-./年]\d{1,2}|(?:近|最近|过去)\s*\d*|[一二三四五六七八九十两]+个?[年月日天]|昨天|今天|上月|本月", text)
        )

    def _looks_like_ip_endpoint(self, value):
        text = str(value or "").strip()
        if not text:
            return False
        if any(keyword in text for keyword in ["客户", "用户", "账号"]):
            return False
        return bool(IP_PATTERN.search(text) or CIDR_PATTERN.search(text) or re.search(r"\bip\b|IP|网段|端口|路由", text))

    def _looks_like_geo_endpoint(self, value):
        text = str(value or "").strip()
        if not text or self._looks_like_time_endpoint(text):
            return False
        if any(keyword in text for keyword in ["客户", "用户", "账号"]):
            return False
        return bool(LOCATION_PATTERN.search(text) or any(
            marker in text for marker in ["省内", "省外", "外省", "本省", "跨省", "省际", "各地市", "各个地市", "地市", "各省", "省份"]
        ))

    def _looks_like_customer_endpoint(self, value):
        text = str(value or "").strip()
        if not text or self._looks_like_time_endpoint(text):
            return False
        if self._looks_like_ip_endpoint(text) or self._looks_like_geo_endpoint(text):
            return False
        if any(keyword in text for keyword in ["客户", "用户", "账号", "学校", "中心", "大本营", "研究生"]):
            return True
        return bool(text and text not in UNKNOWN_SUBJECT_NOISE)

    def get_secondary_scene(self, user_input, history_chat, tokens=None, primary_scene=None, extracted_attributes=None):
        """
        二级场景分类函数：规则先行、大模型兜底，基于关键词和规则判断确定二级场景

        Args:
            user_input: 用户输入文本
            history_chat: 历史对话记录
            tokens: 实体识别返回的分词列表
            primary_scene: 一级场景（可选，用于特殊规则判断）
            extracted_attributes: 属性抽取结果。主链路传入后，二级场景直接复用其中的本端/对端。

        Returns:
            包含二级场景分类结果的字典
        """
        # 特殊规则：如果一级场景是"异常流量分析"且包含"PCDN"，直接返回"PCDN流量分析"
        if primary_scene == "异常流量分析" and "pcdn" in user_input.lower():
            log.info(f"检测到异常流量分析+PCDN，直接识别为PCDN流量分析")
            return self._build_result(200, "PCDN流量分析", "", tokens if tokens else [], [], [])

        # 如果tokens为空，使用简单规则提取关键词
        if tokens is None or not tokens:
            tokens = self._extract_keywords(user_input)

        log.info(f"使用的关键词: {tokens}")

        # 1. 主链路优先复用属性抽取的本端/对端，避免二级场景另起一套端点规则。
        source, destination = self._endpoint_from_attributes(extracted_attributes)
        rule_success = bool(source or destination)

        # 2. 兼容直接调用二级分类器的场景：未传入属性结果时才使用旧规则/LLM兜底。
        if not rule_success:
            source, destination, rule_success = self._rule_based_extraction(user_input, tokens)

        if not rule_success:
            log.info("规则识别失败，使用大模型兜底")
            try:
                llm_source, llm_destination = self._llm_based_extraction(user_input, history_chat, tokens)
                if llm_source:
                    source = llm_source
                if llm_destination:
                    destination = llm_destination
            except Exception as e:
                log.error(f"大模型兜底失败: {e}")

        # 3. 场景分类：基于关键词的规则分类
        secondary_scene = self._rule_based_scene_classification(
            user_input,
            tokens,
            primary_scene,
            extracted_attributes=extracted_attributes,
        )

        # 4. 完整性检查：确保本端和目的端都识别出来
        status_code, prompt = self._completeness_check(source, destination, user_input)

        log.info(f"场景分类结果: 场景={secondary_scene}, 状态码={status_code}, 本端={source}, 目的端={destination}")

        # 5. 构建返回结果
        return self._build_result(status_code, secondary_scene, prompt, tokens, source, destination)

    def _rule_based_extraction(self, user_input, tokens):
        """
        基于规则的本端和目的端识别

        Args:
            user_input: 用户输入文本
            tokens: 分词列表

        Returns:
            source: 本端信息列表
            destination: 目的端信息列表
            success: 是否成功识别
        """
        source = []
        destination = []
        success = False

        user_input_lower = user_input.lower()

        # 提取IP地址
        ip_matches = IP_PATTERN.findall(user_input)

        # 提取地名
        location_matches = LOCATION_PATTERN.findall(user_input)

        # 提取客户名称（如【示例单位】、示例信息技术有限公司）
        customer_matches = self._extract_customer_matches(user_input)

        # 提取账号信息
        account_matches = ACCOUNT_PATTERN.findall(user_input)

        # 提取网段信息
        cidr_matches = CIDR_PATTERN.findall(user_input)

        # 提取关键词
        keyword_matches = SCENE_TOKEN_PATTERN.findall(user_input)

        # 合并所有提取的信息
        all_matches = ip_matches + location_matches + customer_matches + account_matches + cidr_matches + keyword_matches

        # 改进的规则：从...到... 格式
        if '从' in user_input and '到' in user_input:
            parts = user_input.split('从')
            if len(parts) > 1:
                to_parts = parts[1].split('到')
                if len(to_parts) > 1:
                    source_text = to_parts[0].strip()
                    destination_text = to_parts[1].strip()

                    # 从提取的信息中匹配本端和目的端
                    for match in all_matches:
                        if match in source_text:
                            source.append(match)
                        if match in destination_text:
                            destination.append(match)

                    if source and destination:
                        success = True

        # 改进的规则：A到B / A流出到B / A流入到B / A流向B 格式
        if not success:
            for marker in ['流出到', '流入到', '流向', '到']:
                if marker not in user_input:
                    continue
                left_text, right_text = user_input.split(marker, 1)
                source_text = self._clean_direction_endpoint_text(left_text)
                destination_text = self._clean_direction_endpoint_text(right_text)
                source = self._extract_endpoint_matches(source_text, all_matches)
                destination = self._extract_endpoint_matches(destination_text, all_matches)
                if source and destination:
                    success = True
                    break

        # 如果上述规则失败，尝试基于关键词的规则
        if not success:
            # 检查是否有明确的目的端关键词
            # 如果有明确的目的端关键词
            for keyword in DESTINATION_KEYWORDS:
                if keyword in user_input:
                    # 提取目的端
                    parts = user_input.split(keyword)
                    if len(parts) > 1:
                        destination_text = parts[1].strip()
                        for match in all_matches:
                            if match in destination_text and match not in destination:
                                destination.append(match)

            # 如果有明确的本端关键词
            for keyword in SOURCE_KEYWORDS:
                if keyword in user_input:
                    # 提取本端
                    parts = user_input.split(keyword)
                    if len(parts) > 1:
                        source_text = parts[1].strip()
                        for match in all_matches:
                            if match in source_text and match not in source:
                                source.append(match)

            # 如果提取到了本端或目的端，认为成功
            if source or destination:
                success = True

        # 如果仍然没有识别出来，使用改进的默认规则
        if not success:
            # 检查是否有地域关键词
            for keyword in REGION_KEYWORDS:
                if keyword in user_input:
                    if not source:
                        source.append(keyword)
                    elif not destination:
                        destination.append(keyword)

            # 检查是否有客户关键词
            for keyword in CUSTOMER_KEYWORDS:
                if keyword in user_input:
                    if not source:
                        source.append(keyword)
                    elif not destination:
                        destination.append(keyword)

            # 检查是否有IP关键词
            if ip_matches:
                if not source:
                    source.extend(ip_matches)
                elif not destination:
                    destination.extend(ip_matches)

            # 检查是否有网段关键词
            if cidr_matches:
                if not source:
                    source.extend(cidr_matches)
                elif not destination:
                    destination.extend(cidr_matches)

            # 如果至少识别出了一个，认为部分成功
            if source or destination:
                success = True

        # 改进的补充逻辑：基于上下文补充缺失的部分
        if source and not destination:
            # 根据本端类型补充目的端
            source_str = ' '.join(source)
            if any(keyword in source_str for keyword in ['外省', '省外', '跨省']):
                destination = ['本省']
            elif any(keyword in source_str for keyword in ['省内']):
                destination = ['外省']
            else:
                destination = ['省内']
            success = True
        elif destination and not source:
            # 根据目的端类型补充本端
            destination_str = ' '.join(destination)
            if any(keyword in destination_str for keyword in ['外省', '省外', '跨省']):
                source = ['本省']
            elif any(keyword in destination_str for keyword in ['省内']):
                source = ['外省']
            else:
                source = ['本省']
            success = True

        if customer_matches:
            source = self._prefer_customer_endpoint_matches(source, customer_matches)
            destination = self._prefer_customer_endpoint_matches(destination, customer_matches)

        return source, destination, success

    def _llm_based_extraction(self, user_input, history_chat, tokens):
        """
        基于大模型的本端和目的端识别（兜底方案）

        Args:
            user_input: 用户输入文本
            history_chat: 历史对话记录
            tokens: 分词列表

        Returns:
            source: 本端信息列表
            destination: 目的端信息列表
        """
        source = []
        destination = []

        try:
            # 使用现有的LLM链进行提取
            llm_inputs = {
                "user_input": user_input,
                "history": str(history_chat),
                "tokens": str(tokens)
            }

            # 使用现有的LLM链（如果可用）
            if hasattr(self, 'chain') and self.chain:
                raw_output = self.chain.run(**llm_inputs)
                log.info(f"大模型提取结果: {raw_output}")

                # 解析结果
                result = safe_json_loads(raw_output) or {}

                if result.get("source"):
                    source = [result["source"]] if isinstance(result["source"], str) else result["source"]
                if result.get("destination"):
                    destination = [result["destination"]] if isinstance(result["destination"], str) else result["destination"]

        except Exception as e:
            log.error(f"大模型提取失败: {e}")

        return source, destination

    def _rule_based_scene_classification(self, user_input, tokens, primary_scene=None, extracted_attributes=None):
        """
        基于规则的场景分类

        Args:
            user_input: 用户输入文本
            tokens: 分词列表
            primary_scene: 一级场景（可选，用于限制可选的二级场景）

        Returns:
            secondary_scene: 二级场景名称
        """
        user_input_lower = user_input.lower()

        # 如果提供了一级场景，获取该一级场景下的可选二级场景
        valid_secondary_scenes = None
        if primary_scene and primary_scene in SCENE_MAPPING:
            valid_secondary_scenes = list(SCENE_MAPPING[primary_scene].keys())
            log.info(f"一级场景：{primary_scene}，可选二级场景：{valid_secondary_scenes}")

        # IP流量分析关键词
        has_ip = bool(IP_PATTERN.search(user_input_lower))
        has_ip_keyword = self._contains_any(user_input_lower, ['ip', 'IP', '地址', '网段', '端口', '路由器'])

        # 客户流量分析关键词
        has_customer_keyword = self._contains_any(user_input_lower, CUSTOMER_SCENE_KEYWORDS)

        # 检查是否有客户名称格式，如【示例单位】或公司/组织名称
        has_customer_name = bool(CUSTOMER_PATTERN.search(user_input) or ORG_NAME_PATTERN.search(user_input))

        attribute_source, attribute_destination = self._endpoint_from_attributes(extracted_attributes)
        attribute_endpoints = attribute_source + attribute_destination
        has_attribute_endpoint = bool(attribute_endpoints)
        has_attribute_ip = any(self._looks_like_ip_endpoint(endpoint) for endpoint in attribute_endpoints)
        has_attribute_geo = any(self._looks_like_geo_endpoint(endpoint) for endpoint in attribute_endpoints)
        has_attribute_customer = any(self._looks_like_customer_endpoint(endpoint) for endpoint in attribute_endpoints)

        # 未知开放客户名由属性抽取的大模型提供，二级场景不再用字符串截断规则猜客户。
        has_unknown_customer_subject = False

        # 账号相关关键词
        has_account = self._contains_any(user_input_lower, ACCOUNT_SCENE_KEYWORDS)

        # 地域流量分析关键词
        has_region_keyword = self._contains_any(user_input_lower, REGION_SCENE_KEYWORDS)

        # 异常流量分析关键词
        has_abnormal_traffic = self._contains_any(user_input_lower, ABNORMAL_SCENE_KEYWORDS)

        # 严格按照优先级规则进行场景分类
        # 最高优先级：异常流量分析 - 包含拉流或PCDN关键词
        if has_abnormal_traffic:
            if "PCDN" in user_input or "pcdn" in user_input_lower:
                secondary_scene = "PCDN流量分析"
            else:
                # 拉流相关问题，根据是否包含客户关键词决定二级场景
                if has_customer_keyword or has_account:
                    secondary_scene = "客户流量分析"
                else:
                    secondary_scene = "IP流量分析"
            log.info(f"识别为异常流量分析场景：{secondary_scene}")
        elif has_attribute_customer or has_customer_keyword or has_customer_name:
            if "端口" in user_input_lower and not has_attribute_customer:
                secondary_scene = "IP流量分析"
            else:
                secondary_scene = "客户流量分析"
        elif has_attribute_ip:
            secondary_scene = "IP流量分析"
        elif has_attribute_geo:
            secondary_scene = "地域流量分析"
        # 次高优先级：客户流量分析 - 包含客户ID、气象局、公安局等关键词或客户名称格式
        elif has_customer_keyword or has_customer_name or has_unknown_customer_subject:
            # 特殊处理：如果同时包含端口关键词，优先识别为IP流量分析
            if "端口" in user_input_lower:
                secondary_scene = "IP流量分析"
            else:
                secondary_scene = "客户流量分析"
        # 次高优先级：客户流量分析 - 包含账号相关关键词
        elif has_account:
            # 特殊处理：如果同时包含端口关键词，优先识别为IP流量分析
            if "端口" in user_input_lower:
                secondary_scene = "IP流量分析"
            else:
                secondary_scene = "客户流量分析"
        # 次高优先级：IP流量分析 - 包含具体IP地址
        elif has_ip:
            # 只要包含IP地址，优先识别为IP流量分析，无论是否包含其他关键词
            secondary_scene = "IP流量分析"
            log.info(f"识别为IP流量分析，匹配IP地址：{IP_PATTERN.findall(user_input_lower)}")
        # 次高优先级：IP流量分析 - 包含IP相关关键词
        elif has_ip_keyword:
            secondary_scene = "IP流量分析"
        # 最低优先级：地域流量分析 - 包含地域相关关键词或其他情况
        elif has_region_keyword:
            secondary_scene = "地域流量分析"
        # 默认情况：地域流量分析
        else:
            secondary_scene = "地域流量分析"

        # 根据一级场景验证和修正二级场景
        if valid_secondary_scenes:
            if secondary_scene not in valid_secondary_scenes:
                log.warning(f"二级场景 {secondary_scene} 不在一级场景 {primary_scene} 的可选列表中，需要修正")
                # 根据一级场景选择默认的二级场景
                if primary_scene == "流量成分分析":
                    secondary_scene = "流量成分分析"
                elif primary_scene == "异常流量分析":
                    # 异常流量分析下，优先选择PCDN流量分析
                    if "pcdn" in user_input_lower:
                        secondary_scene = "PCDN流量分析"
                    # 拉流相关问题的处理
                    elif "拉流" in user_input_lower:
                        # 检查是否包含客户相关关键词
                        if has_customer_keyword or has_account:
                            secondary_scene = "客户流量分析"
                        else:
                            secondary_scene = "IP流量分析"
                    else:
                        # 异常流量分析默认选择客户流量分析
                        if has_customer_keyword or has_account:
                            secondary_scene = "客户流量分析"
                        else:
                            secondary_scene = "IP流量分析"
                elif primary_scene == "流量流向分析":
                    # 流量流向分析下，根据关键词选择
                    if has_ip or has_ip_keyword:
                        secondary_scene = "IP流量分析"
                    elif has_customer_keyword or has_customer_name or has_unknown_customer_subject or has_account:
                        secondary_scene = "客户流量分析"
                    elif has_region_keyword:
                        secondary_scene = "地域流量分析"
                    else:
                        secondary_scene = "地域流量分析"

                log.info(f"修正后的二级场景：{secondary_scene}")

        return secondary_scene

    def _completeness_check(self, source, destination, user_input):
        """
        完整性检查：确保本端和目的端都识别出来

        Args:
            source: 本端信息列表
            destination: 目的端信息列表
            user_input: 用户输入文本

        Returns:
            status_code: 状态码（200表示完整，201表示需要补充）
            prompt: 提示信息
        """
        user_input_lower = user_input.lower()

        # 检查本端和目的端是否为空
        if not source and not destination:
            return 201, "请补充本端和对端信息。"
        elif not source:
            return 201, "请补充本端信息。"
        elif not destination:
            return 201, "请补充对端信息。"

        # 检查本端和目的端是否具体
        source_str = ' '.join(source) if isinstance(source, list) else str(source)
        destination_str = ' '.join(destination) if isinstance(destination, list) else str(destination)

        # 改进的IP检查逻辑：只有当用户明确要求具体IP时才需要补充
        if 'ip' in user_input_lower and not IP_PATTERN.search(source_str + destination_str):
            # 特殊处理：如果是"广东IP"、"浙江IP"等地域+IP组合，不要求补充具体IP
            if self._contains_any(user_input_lower, IP_RELAX_TERMS):
                return 200, ""
            # 如果用户查询的是客户、账号等非具体IP场景，也不需要补充具体IP
            elif self._contains_any(user_input_lower, NON_IP_DETAIL_TERMS):
                return 200, ""
            # 如果本端或目的端包含地域信息，也不需要补充具体IP
            elif self._contains_any(source_str + destination_str, REGION_KEYWORDS):
                return 200, ""
            else:
                return 201, "请补充具体的IP地址。"

        # 改进的网段检查逻辑：只有当用户明确要求具体网段时才需要补充
        if '网段' in user_input_lower and not re.search(r'\d+', source_str + destination_str):
            # 如果用户查询的是客户、账号等非具体网段场景，也不需要补充具体网段
            if self._contains_any(user_input_lower, NON_IP_DETAIL_TERMS):
                return 200, ""
            # 如果本端或目的端包含地域信息，也不需要补充具体网段
            elif self._contains_any(source_str + destination_str, REGION_KEYWORDS):
                return 200, ""
            else:
                return 201, "请补充具体的网段信息。"

        # 所有检查通过
        return 200, ""


def build_scene_chain(api_key: str = None, model_name: str = None) -> LLMChain:
    """
    构建 LangChain 链，用于先总结历史对话与当前输入，再从 tokens 中提取 source 与 destination，并生成补充提示。
    输出 JSON 格式：
    {"source": ..., "destination": ..., "prompt": ...}
    """
    # 读取 TOML
    with open('./prompts/scene_prompt.toml', 'r', encoding='utf-8') as f:
        cfg = toml.load(f)
    log.debug("二级场景 prompt 已加载")

    prompt = ChatPromptTemplate.from_messages([
        SystemMessagePromptTemplate.from_template(cfg['second_scene']['template_system_second']),
        HumanMessagePromptTemplate.from_template(cfg['second_scene']['template_user_second'])
    ])
    return build_qwen_chain(prompt, api_key=api_key, model_name=model_name, temperature=0)
