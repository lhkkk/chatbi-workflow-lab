# -*- coding: utf-8 -*-


import os
import re
import time

from flask import Flask, request
from config import CommonConfig
from models import chat_with_qwen
from prompts import state_prompt
from service.attribute_extraction_service import AttributeExtractor
from service.attribute_correction_service import AttributeCorrectionService
from service.fill_template_pipeline_service import fill_template_pipeline_from_attributes
from service.permission_service import build_permission_denied_response, check_permission, normalize_endpoint_perspective
from service.primary_scene_classification import PrimarySceneClassification
from service.query_dimension_service import GroupingInferenceService, merge_grouping_expression
from service.scene_classification_service import SceneClassifier, build_scene_chain
from service.third_scene_classification_service import ThirdSceneClassifier, build_third_chain
from utils.api_case_utils import convert_keys_to_camel_case, convert_keys_to_snake_case
from utils.json_utils import safe_json_loads


log = CommonConfig.log
app = Flask(__name__)

QWEN_API_KEY = CommonConfig.QWEN_API_KEY
DEFAULTS_PATH = os.path.join(os.path.dirname(os.path.realpath(__file__)), "defaults.toml")
MODEL_NAME = CommonConfig.QWEN_MODEL
DEFAULT_THIRD_SCENE = {
    "地域流量分析": "地市",
    "IP流量分析": "IP",
    "客户流量分析": "客户",
    "PCDN流量分析": "账号",
    "流量成分分析": "终端用户",
}
BUSINESS_KEYWORDS = [
    "流量", "统计", "查询", "分析", "流向", "结算", "端口", "网段", "账号", "客户",
    "省内", "省外", "跨省", "地市", "pcdn", "拉流", "被拉流", "top", "排名", "占比",
    "流入", "流出", "外省", "本省", "ip", "IP", "topip", "TOPIP", "清单", "详情",
    "家宽", "企宽",
]
GENERIC_QUERY_KEYWORDS = ["查询", "统计", "分析", "查看", "帮我查", "帮我看", "请查", "请帮我"]
DOMAIN_BUSINESS_KEYWORDS = [
    keyword for keyword in BUSINESS_KEYWORDS
    if keyword not in {"查询", "统计", "分析"}
]
GENERAL_CHITCHAT_KEYWORDS = [
    "天气", "气温", "温度", "下雨", "降雨量", "空气质量", "几点", "现在时间",
    "笑话", "讲个笑话", "故事", "你好", "在吗",
]
PERSONAL_MOBILE_CHITCHAT_KEYWORDS = [
    "手机卡", "手机流量", "套餐流量", "流量套餐", "流量包", "话费", "欠费",
    "充值", "手机号", "号码", "sim卡", "SIM卡", "移动数据", "流量超",
    "流量用超", "流量不够", "超套餐",
]
NETWORK_ANALYSIS_CONTEXT_KEYWORDS = [
    "ngfa", "ip", "idc", "man", "省内", "省外", "跨省", "地市", "客户",
    "账号", "流入", "流出", "流向", "pcdn", "拉流", "端口", "网段",
    "专线", "城域网", "结算",
]
NEW_TASK_SIGNAL_KEYWORDS = [
    "另一个问题", "另外一个问题", "换个问题", "新问题", "新的问题", "新任务",
    "重新开始", "重新提问", "重新问", "再问一个", "再查一个新的", "另起一个",
]
LEADING_NEW_TASK_PREFIXES = [
    "另一个问题", "另外一个问题", "换个问题", "新问题", "新的问题",
    "重新开始", "重新提问", "重新问", "再问一个", "再查一个新的", "另起一个",
]
MODIFICATION_KEYWORDS = [
    "改成", "改为", "改下", "改一下", "换成", "换为", "调整为", "只看", "只查",
    "转成", "转为", "画图", "趋势图", "折线图", "柱状图", "饼图", "图表", "趋势",
    "不要", "排除", "剔除", "改查", "改看", "按天", "按月", "按小时",
    "错了", "不对", "应该是", "应为", "不是", "反了", "颠倒", "互换",
]
CONFIRMATION_KEYWORDS = [
    "确认", "就这个", "这个就行", "是的", "对", "对的", "好的", "可以", "没问题",
]
KNOWN_THIRD_SCENES = {
    "IP", "端口", "网段", "路由器", "CR路由器", "客户", "账号",
    "地市", "省际", "省外", "省内", "跨省", "终端用户",
}
INITIAL_TASK_STATUS_CODES = {100, 101}
SCENE_FLOW_STATUS_CODES = {100, 101, 200, 201}
TIME_PATTERN = re.compile(
    r"\d{4}[./-]\d{1,2}[./-]\d{1,2}\s*(?:到|至|-|~|～|—|–)\s*\d{4}[./-]\d{1,2}[./-]\d{1,2}|"
    r"\d{4}年\d{1,2}月\d{1,2}[日号]?\s*(?:到|至|-|~|～|—|–)\s*\d{4}年\d{1,2}月\d{1,2}[日号]?|"
    r"\d{8}\s*(?:到|至|-|~|～|—|–)\s*\d{8}|"
    r"\d{4}[年./-]?\d{0,2}[月./-]?\d{0,2}[日号]?|"
    r"\d{8}|"
    r"\d{1,2}月\d{1,2}[日号]?\s*(?:到|至|-|~|～|—|–)\s*\d{1,2}月?\d{0,2}[日号]?|"
    r"\d{1,2}[月号日]|"
    r"第(\d+|一|二|三|四)季度|"
    r"近\s*(\d+|一|二|两|三|四|五|六|七|八|九|十|半|几)(个)?\s*(天|日|周|星期|月|季度|季|年)|"
    r"最近\s*(\d+|一|二|两|三|四|五|六|七|八|九|十|半|几)(个)?\s*(天|日|周|星期|月|季度|季|年)|"
    r"过去\s*(\d+|一|二|两|三|四|五|六|七|八|九|十|半|几)(个)?\s*(天|日|周|星期|月|季度|季|年)|"
    r"上个月|这个月|本个月|下个月|上月|本月|下月|上周|本周|这周|下周|"
    r"上季度|本季度|下季度|去年|今年|前年|明年|昨天|今天|明天|前天|后天|"
    r"本月至今|今年至今|本周至今|季度"
)
IP_PATTERN = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
PARAMETER_KEYWORDS = [
    "时间", "本端", "对端", "省外", "省内", "跨省", "地市", "客户", "账号",
    "客户id", "客户ID", "账号id", "账号ID", "端口", "网段", "ip", "IP",
    "剔除", "排除", "按天", "按月", "按小时",
]
CAPABILITY_QUESTION_KEYWORDS = [
    "有哪些维度", "有那些维度", "有哪些指标", "有那些指标", "维度和指标",
    "支持哪些维度", "支持那些维度", "支持哪些指标", "支持那些指标",
    "能查哪些", "可以查哪些", "能分析哪些", "支持什么指标",
]


def _default_third_scene(second_scene: str) -> str:
    """为二级场景提供默认的三级场景兜底值。"""
    return DEFAULT_THIRD_SCENE.get(second_scene, "")


def _parse_payload(content):
    """把模型或历史消息里的字符串 payload 解析成字典。"""
    if not isinstance(content, str):
        return None
    parsed = safe_json_loads(content)
    return parsed if isinstance(parsed, dict) else None


def _contains_business_keyword(text: str) -> bool:
    """判断输入里是否已经出现业务分析相关关键词。"""
    text_lower = text.lower()
    return any(keyword in text_lower for keyword in DOMAIN_BUSINESS_KEYWORDS)


def _looks_like_general_chitchat(text: str) -> bool:
    """识别明确不属于 流量分析 流量分析的通用问题。"""
    text_lower = (text or "").lower()
    if not text_lower:
        return False
    if (
        any(keyword.lower() in text_lower for keyword in PERSONAL_MOBILE_CHITCHAT_KEYWORDS) and
        not any(keyword.lower() in text_lower for keyword in NETWORK_ANALYSIS_CONTEXT_KEYWORDS)
    ):
        return True
    if any(keyword in text_lower for keyword in DOMAIN_BUSINESS_KEYWORDS):
        return False
    return any(keyword in text_lower for keyword in GENERAL_CHITCHAT_KEYWORDS)


def _has_strong_new_task_signal(text: str) -> bool:
    """识别用户是否显式表达了“我要换个新问题”。"""
    return any(keyword in text for keyword in NEW_TASK_SIGNAL_KEYWORDS)


def _strip_new_task_prefix(text: str) -> str:
    """去掉“换个问题/重新开始”这类新任务前缀，保留真正的问题内容。"""
    cleaned = (text or "").strip()
    for prefix in LEADING_NEW_TASK_PREFIXES:
        pattern = rf"^\s*{re.escape(prefix)}[\s，,：:。；;、]*"
        cleaned = re.sub(pattern, "", cleaned, count=1)
    return cleaned.strip() or text


def _looks_like_confirmation(text: str) -> bool:
    """判断当前输入是否只是确认上一轮结果。"""
    compact = text.strip()
    return compact in CONFIRMATION_KEYWORDS


def _looks_like_modification(text: str) -> bool:
    """判断当前输入是否在修改上一轮查询条件。"""
    return any(keyword in text for keyword in MODIFICATION_KEYWORDS)


def _looks_like_parameter_value(text: str) -> bool:
    """判断短输入更像补充参数，而不是发起完整新问题。"""
    text_lower = text.lower()
    if TIME_PATTERN.search(text) or IP_PATTERN.search(text):
        return True
    if re.search(r"(客户id|客户ID|账号id|账号ID)\s*[:为]?\s*\w+", text):
        return True
    return any(keyword in text_lower for keyword in [keyword.lower() for keyword in PARAMETER_KEYWORDS])


def _looks_like_full_query(text: str) -> bool:
    """判断输入是否已经具备一条完整查询语句的形态。"""
    text_lower = text.lower()
    business_hits = sum(1 for keyword in DOMAIN_BUSINESS_KEYWORDS if keyword in text_lower)
    return (
        (any(verb in text for verb in GENERIC_QUERY_KEYWORDS) and business_hits > 0) or
        (business_hits >= 2 and len(text.strip()) >= 8)
    )


def _looks_like_202_missing_attribute_supplement(text: str, missing_attributes) -> bool:
    """202缺参态优先识别明显补充值，避免“到上海的流出流量”被当新任务。"""
    compact = (text or "").strip()
    if not compact or not missing_attributes:
        return False
    if _has_strong_new_task_signal(compact):
        return False
    if any(verb in compact for verb in GENERIC_QUERY_KEYWORDS):
        return False

    missing_text = "、".join(str(item) for item in missing_attributes)
    if "时间" in missing_text and TIME_PATTERN.search(compact):
        return True
    if "对端" in missing_text or "本端" in missing_text:
        if IP_PATTERN.search(compact):
            return True
        if re.search(r"(?:到|至|向|往|对端|本端|目的端|目标端)\s*[\u4e00-\u9fa5A-Za-z0-9_.-]+", compact):
            return True
        if any(keyword in compact for keyword in ["省外", "外省", "省内", "本省", "跨省", "省际"]):
            return True
        if re.search(r"(北京|天津|上海|重庆|江苏|浙江|安徽|福建|江西|山东|河南|湖北|湖南|广东|广西|海南|四川|贵州|云南|陕西|甘肃|青海|宁夏|新疆|西藏|内蒙古|南京|苏州|无锡|常州|南通|扬州|镇江|泰州|徐州|盐城|淮安|连云港|宿迁)", compact):
            return True
        if any(keyword in compact for keyword in ["客户", "账号", "用户"]):
            return True
    return False


def _looks_like_system_prompt_echo(text: str) -> bool:
    """识别前端/用户误把系统补问文案作为新输入提交的情况。"""
    compact = re.sub(r"\s+", "", text or "")
    if not compact:
        return False
    prompt_starts = (
        "麻烦补充下",
        "请补充",
        "请输入",
        "需要补充",
        "请确认当前属性",
    )
    prompt_markers = (
        "对端信息",
        "本端信息",
        "时间范围",
        "具体月份",
        "具体年份",
        "属性和最终问题",
    )
    return compact.startswith(prompt_starts) and any(marker in compact for marker in prompt_markers)


def _looks_like_third_scene_answer(text: str) -> bool:
    """判断输入是否只是对 205 三级场景补问的回答。"""
    compact = (text or "").strip()
    return (
        compact in KNOWN_THIRD_SCENES or
        (len(compact) <= 8 and any(scene in compact for scene in KNOWN_THIRD_SCENES))
    )


def _shortcut_new_task_decision(status_code, user_input, intermediate_result):
    """用规则快速判断当前输入更像延续任务还是新任务。"""
    text = (user_input or "").strip()
    missing_attributes = intermediate_result.get("missing_attributes", []) or []

    if not text:
        return {"decision": "延续任务", "reason": "空输入默认视为延续任务", "confidence": 0.99}

    if _has_strong_new_task_signal(text):
        return None

    if status_code == 203 and _looks_like_confirmation(text):
        return {"decision": "延续任务", "reason": "用户在确认上一轮结果", "confidence": 0.99}

    if status_code == 203 and _looks_like_modification(text):
        return {"decision": "延续任务", "reason": "用户在修改上一轮查询条件", "confidence": 0.97}

    if status_code == 203 and _looks_like_full_query(text):
        return {"decision": "新任务", "reason": "上一任务已生成问题，当前输入是一条完整新查询", "confidence": 0.96}

    if status_code == 203 and _looks_like_parameter_value(text):
        return {"decision": "延续任务", "reason": "用户在调整上一轮查询参数", "confidence": 0.93}

    if status_code == 204 and _looks_like_full_query(text):
        return {"decision": "新任务", "reason": "修改态收到完整新查询，按新任务重跑", "confidence": 0.95}

    if status_code == 204 and _looks_like_modification(text):
        return {"decision": "延续任务", "reason": "用户在修改同一条查询条件", "confidence": 0.97}

    if status_code == 205:
        if text in KNOWN_THIRD_SCENES or (len(text) <= 8 and any(scene in text for scene in KNOWN_THIRD_SCENES)):
            return {"decision": "延续任务", "reason": "用户在补充三级场景", "confidence": 0.99}

    if status_code == 202:
        if _looks_like_202_missing_attribute_supplement(text, missing_attributes):
            return {"decision": "延续任务", "reason": "用户在补充当前缺失属性", "confidence": 0.98}
        if _looks_like_full_query(text):
            return {"decision": "新任务", "reason": "补参态收到完整新查询，按新任务重跑", "confidence": 0.95}
        if missing_attributes and _looks_like_parameter_value(text) and not _looks_like_full_query(text):
            return {"decision": "延续任务", "reason": "用户在补充缺失属性", "confidence": 0.97}
        if len(text) <= 20 and _looks_like_parameter_value(text) and not _looks_like_full_query(text):
            return {"decision": "延续任务", "reason": "短输入更像参数补充而非新任务", "confidence": 0.93}

    if status_code in [200, 201] and not _looks_like_full_query(text):
        return {"decision": "延续任务", "reason": "当前处于场景补全过程，输入更像补充说明", "confidence": 0.9}

    return None


def _extract_history_keywords(history_chat):
    """从历史消息里的 intermediate_result 中提取关键词。"""
    history_keywords = []
    for item in history_chat:
        if isinstance(item, dict) and 'intermediate_result' in item:
            hist_ir = item['intermediate_result']
            if isinstance(hist_ir, dict) and 'keywords' in hist_ir:
                history_keywords.extend(hist_ir['keywords'])
    return history_keywords


def _resolve_keywords(status_code, current_keywords, history_chat):
    """根据状态决定关键词是重置还是与历史关键词合并。"""
    history_keywords = _extract_history_keywords(history_chat)

    if status_code in INITIAL_TASK_STATUS_CODES:
        log.info('新会话/新任务，清空关键词')
        return current_keywords

    log.info(f'当前关键词：{current_keywords}，历史关键词：{history_keywords}')
    keywords = list(set(history_keywords + current_keywords))
    log.info(f'叠加后的关键词：{keywords}')
    return keywords


def _build_chitchat_response(session_id, result):
    """构造闲聊场景下的统一返回结构。"""
    return {
        "session_id": session_id,
        "status_code": 400,
        "primary_scene": "闲聊",
        "secondary_scene": "闲聊",
        "third_scene": "",
        "keywords": {},
        "analysis_result": result.get('response', '这是ngfa专业流量分析场景，请勿闲聊。请提出具体的流量分析请求。'),
        "questions": [],
        "is_new_task": False
    }


def _looks_like_capability_question(text: str) -> bool:
    """识别“有哪些维度/指标”这类能力咨询，避免误入补参流程。"""
    cleaned = (text or "").strip()
    if not cleaned:
        return False
    return any(keyword in cleaned for keyword in CAPABILITY_QUESTION_KEYWORDS)


def _build_capability_response(session_id):
    """返回当前输入理解链路支持的查询维度和指标说明。"""
    return {
        "session_id": session_id,
        "status_code": 400,
        "primary_scene": "能力咨询",
        "secondary_scene": "能力咨询",
        "third_scene": "",
        "keywords": {},
        "analysis_result": (
            "当前支持按时间、时间粒度、本端、对端、本端业务类型、对端业务类型、分组方式、剔除条件、流向等"
            "维度理解查询；数据类型支持95峰值、峰值，其他情况统一为均值流速。场景上支持流量流向分析、"
            "流量成分分析、异常流量分析，"
            "并可细分到地域、IP、客户、账号、端口、网段等对象。"
        ),
        "questions": [],
        "is_new_task": False,
    }


def _try_handle_chitchat(session_id, history_chat, user_input):
    """优先交给大模型判断是否为闲聊，规则只作为模型异常时的兜底。"""
    llm_prompt = [{"role": "user", "content": state_prompt.chat_prompt.format(history_chat, user_input)}]
    try:
        result_str = chat_with_qwen(llm_prompt, model_name=MODEL_NAME, api_key=QWEN_API_KEY)
    except Exception as exc:
        log.warning("闲聊模型调用失败，回退规则判断: %s", exc)
        result_str = ""
    result = _parse_payload(result_str)
    if result is None:
        log.error(f'闲聊判断解析结果失败，原始结果：{result_str}')
        if _looks_like_general_chitchat(user_input):
            log.info('闲聊模型解析失败，命中规则兜底闲聊')
            return _build_chitchat_response(
                session_id,
                {
                    'response': '这是ngfa专业流量分析场景，请勿闲聊。请提出具体的流量分析请求。',
                    'reason': '模型解析失败，规则兜底识别为通用问题',
                },
            )
        log.info('闲聊检测结果：非闲聊')
        return None

    if result.get('type') == '闲聊':
        log.info(f'闲聊检测结果：闲聊，原因：{result.get("reason", "未知")}')
        return _build_chitchat_response(session_id, result)

    log.info('闲聊检测结果：非闲聊')
    return None


def _apply_new_task_reset(user_input):
    """切换新任务时重置上下文，并清洗用户输入。"""
    log.info('检测到用户切换到新任务，重置上下文并按101流程处理')
    return {
        "status_code": 101,
        "user_input": _strip_new_task_prefix(user_input),
        "history_chat": [],
        "req_primary_scene": None,
        "secondary_scene": "",
        "intermediate_result": {},
        "questions": [],
    }


def _classify_primary_scene(user_input, history_chat):
    """执行一级场景分类并记录日志。"""
    primary_scene_classify = PrimarySceneClassification()
    final_primary_scene = primary_scene_classify.classify(user_input, history_chat)
    log.info(f'一级场景分类结果：{final_primary_scene}')
    return final_primary_scene


def _find_historical_primary_scene(history_chat, req_primary_scene):
    """优先从请求或历史 assistant 消息中恢复一级场景。"""
    historical_primary_scene = req_primary_scene or None
    if historical_primary_scene:
        log.info(f'使用请求中的一级场景：{historical_primary_scene}')

    for item in reversed(history_chat):
        if not isinstance(item, dict):
            continue
        if item.get('primary_scene'):
            historical_primary_scene = item['primary_scene']
            log.info(f'从历史对话中获取一级场景：{historical_primary_scene}')
            break
        if item.get('role') == 'assistant' and item.get('content'):
            content_dict = _parse_payload(item['content'])
            if content_dict and content_dict.get('primary_scene'):
                historical_primary_scene = content_dict['primary_scene']
                log.info(f'从历史对话assistant消息中获取一级场景：{historical_primary_scene}')
                break

    return historical_primary_scene


def _resolve_primary_scene(status_code, req_primary_scene, user_input, history_chat):
    """根据当前状态决定是重新分类一级场景还是沿用历史场景。"""
    if status_code in INITIAL_TASK_STATUS_CODES:
        log.info('新会话/新任务，进行一级场景分类')
        return _classify_primary_scene(user_input, history_chat)

    log.info(f'延续任务(status_code={status_code})，从历史对话中获取一级场景')
    historical_primary_scene = _find_historical_primary_scene(history_chat, req_primary_scene)
    if historical_primary_scene:
        log.info(f'沿用历史一级场景：{historical_primary_scene}')
        return historical_primary_scene

    log.warning('历史对话中未找到一级场景，进行分类')
    return _classify_primary_scene(user_input, history_chat)


def _judge_new_task(history_chat, status_code, req_primary_scene, secondary_scene, intermediate_result, questions, user_input):
    """组合规则和模型结果，判断当前轮是否进入新任务。"""
    has_structured_context = bool(
        req_primary_scene or
        secondary_scene or
        (intermediate_result and isinstance(intermediate_result, dict) and len(intermediate_result) > 0) or
        questions
    )

    if status_code in INITIAL_TASK_STATUS_CODES:
        return {"decision": "新任务", "reason": "首次交互或已进入新任务状态", "confidence": 1.0}

    if not history_chat and not has_structured_context:
        return {"decision": "新任务", "reason": "缺少历史对话和结构化上下文，按新任务处理", "confidence": 0.95}

    shortcut = _shortcut_new_task_decision(status_code, user_input, intermediate_result)
    if shortcut:
        return shortcut

    task_llm_prompt = [{
        "role": "user",
        "content": state_prompt.new_task_prompt.format(
            history_chat,
            status_code,
            req_primary_scene or "",
            secondary_scene or "",
            intermediate_result.get("attributes", {}),
            intermediate_result.get("missing_attributes", []),
            user_input
        )
    }]
    try:
        raw_result = chat_with_qwen(task_llm_prompt, model_name=MODEL_NAME, api_key=QWEN_API_KEY)
    except Exception as exc:
        log.warning("新任务模型调用失败，回退规则判断: %s", exc)
        raw_result = ""
    parsed = _parse_payload(raw_result)
    if parsed and parsed.get("decision") in {"新任务", "延续任务"}:
        try:
            confidence = float(parsed.get("confidence", 0.0) or 0.0)
        except Exception:
            confidence = 0.0
        return {
            "decision": parsed["decision"],
            "reason": parsed.get("reason", ""),
            "confidence": confidence,
        }

    if _has_strong_new_task_signal(user_input):
        return {"decision": "新任务", "reason": "命中新任务强信号词", "confidence": 0.9}

    return {"decision": "延续任务", "reason": "模型解析失败，按延续任务保守处理", "confidence": 0.6}


def _normalize_algorithm_request(payload):
    """把后端传入的接口字段转换成算法内部 snake_case。"""
    if not isinstance(payload, dict):
        return {}
    return convert_keys_to_snake_case(payload)


def _build_algorithm_response(payload):
    """算法接口统一按后端约定输出 camelCase。"""
    return convert_keys_to_camel_case(payload)


def _find_invalid_ipv4(text):
    invalid = []
    for candidate in re.findall(r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])", text or ""):
        if any(int(part) > 255 for part in candidate.split(".")):
            invalid.append(candidate)
    return invalid


@app.route("/algorithm/analyze", methods=["POST"])
def analyze():
    """
    算法主入口，负责完成状态判断、场景识别、属性抽取和问题生成。
    """
    start_time = time.time()
    raw_req_data = request.json or {}
    log.info('请求体：{}'.format(raw_req_data))
    req_data = _normalize_algorithm_request(raw_req_data)

    session_id = req_data.get('session_id', 'default-session')
    status_code = req_data.get('status_code', 100)
    user_input = req_data.get('user_input', '')
    auth = req_data.get('auth') or {"province": "ALL", "city": "ALL"}
    history_chat = req_data.get('history_input', []) or []
    req_primary_scene = req_data.get('primary_scene')
    secondary_scene = req_data.get('secondary_scene', '')
    requested_third_scene = (req_data.get('third_scene') or '').strip()
    intermediate_result = req_data.get('intermediate_result', {}) or {}
    questions = req_data.get('questions', [])

    current_keywords = intermediate_result.get('keywords', []) or []
    log.info(f'当前状态码：{status_code}，用户输入：{user_input}')

    if _looks_like_system_prompt_echo(user_input):
        log.warning("检测到系统补问文案被作为用户输入提交：%s", user_input)
        return _build_algorithm_response({
            "session_id": session_id,
            "status_code": 400,
            "analysis_result": "检测到输入内容像系统补问提示，请直接输入原始查询问题或补充具体值。",
            "primary_scene": "",
            "secondary_scene": "",
            "third_scene": "",
            "intermediate_result": {},
            "is_new_task": True,
            "questions": [],
        })

    invalid_ips = _find_invalid_ipv4(user_input)
    if invalid_ips:
        invalid_text = "、".join(invalid_ips)
        return _build_algorithm_response({
            "session_id": session_id,
            "status_code": 400,
            "analysis_result": f"IP地址格式不正确：{invalid_text}，请检查并重新输入。",
            "primary_scene": "",
            "secondary_scene": "",
            "third_scene": "",
            "intermediate_result": {},
            "is_new_task": True,
            "questions": [],
        })

    request_attributes = {}
    if isinstance(intermediate_result, dict):
        request_attributes = intermediate_result.get("attributes") or {}
    skip_request_permission_check = (
        status_code not in INITIAL_TASK_STATUS_CODES
        and _looks_like_full_query(user_input)
    )
    if not skip_request_permission_check:
        permission_result = check_permission(auth, user_input, request_attributes)
        if not permission_result.get("allowed", True):
            log.warning('权限校验失败：%s', permission_result)
            denied_payload = build_permission_denied_response(session_id, permission_result["analysis_result"])
            return _build_algorithm_response(denied_payload)

    if _looks_like_capability_question(user_input):
        log.info('识别为能力咨询问题，直接返回支持维度和指标说明')
        return _build_algorithm_response(_build_capability_response(session_id))

    skip_chitchat = status_code == 205 and _looks_like_third_scene_answer(user_input)
    if not skip_chitchat:
        chitchat_response = _try_handle_chitchat(session_id, history_chat, user_input)
        if chitchat_response:
            return _build_algorithm_response(chitchat_response)

    correction_service = AttributeCorrectionService(
        api_key=QWEN_API_KEY,
        model_name=MODEL_NAME,
    )
    grouping_service = GroupingInferenceService(
        api_key=QWEN_API_KEY,
        model_name=MODEL_NAME,
    )
    correction_result = None
    new_task_result = _judge_new_task(
        history_chat,
        status_code,
        req_primary_scene,
        secondary_scene,
        intermediate_result,
        questions,
        user_input,
    )
    is_new_task = new_task_result["decision"] == "新任务"
    log.info(
        f'新任务判断结果：{new_task_result["decision"]}，'
        f'置信度：{new_task_result.get("confidence", 0.0):.2f}，'
        f'原因：{new_task_result.get("reason", "")}'
    )

    if status_code == 203 and not is_new_task and not _looks_like_confirmation(user_input):
        current_attributes = {}
        if isinstance(intermediate_result, dict):
            current_attributes = intermediate_result.get("attributes") or {}
        correction_result = correction_service.interpret(
            user_input=user_input,
            current_attributes=current_attributes,
            questions=questions,
        )
        correction_result["original_input"] = user_input
        log.info("203确认反馈解析结果：%s", correction_result)
        if correction_result.get("intent") == "new_task":
            is_new_task = True
            new_task_result = {
                "decision": "新任务",
                "reason": correction_result.get("reason", "确认反馈模型识别为新任务"),
                "confidence": correction_result.get("confidence", 0.0),
            }

    if status_code not in INITIAL_TASK_STATUS_CODES and is_new_task:
        reset_state = _apply_new_task_reset(user_input)
        status_code = reset_state["status_code"]
        user_input = reset_state["user_input"]
        history_chat = reset_state["history_chat"]
        req_primary_scene = reset_state["req_primary_scene"]
        secondary_scene = reset_state["secondary_scene"]
        intermediate_result = reset_state["intermediate_result"]
        questions = reset_state["questions"]
        current_keywords = []
        correction_result = None

    if (
        status_code == 203
        and not is_new_task
        and correction_result
        and correction_result.get("intent") == "modify"
    ):
        log.info('203确认态收到结构化属性纠正，切换到204修改流程')
        status_code = 204

    keywords = _resolve_keywords(status_code, current_keywords, history_chat)
    final_primary_scene = _resolve_primary_scene(status_code, req_primary_scene, user_input, history_chat)

    extractor = AttributeExtractor()

    def build_intermediate(base=None, attributes=None, missing_attributes=None):
        """组装统一的 intermediate_result 结构。"""
        merged = dict(base or {})
        merged["keywords"] = keywords
        if attributes is not None:
            merged["attributes"] = attributes
        if missing_attributes is not None:
            merged["missing_attributes"] = missing_attributes
        return merged

    def build_response(
        response_status_code,
        analysis_result,
        response_secondary_scene,
        response_third_scene="",
        response_intermediate_result=None,
        response_questions=None,
            third_scene_confidence=None,
    ):
        """构造算法层统一响应体。"""
        response_attributes = {}
        if isinstance(response_intermediate_result, dict):
            response_attributes = response_intermediate_result.get("attributes") or {}
        permission_result = check_permission(auth, user_input, response_attributes)
        if not permission_result.get("allowed", True):
            denied_payload = build_permission_denied_response(session_id, permission_result["analysis_result"])
            return _build_algorithm_response(denied_payload)

        payload = {
            "session_id": session_id,
            "status_code": response_status_code,
            "analysis_result": analysis_result,
            "primary_scene": final_primary_scene,
            "secondary_scene": response_secondary_scene,
            "third_scene": response_third_scene,
            "intermediate_result": response_intermediate_result if response_intermediate_result is not None else build_intermediate(),
            "is_new_task": is_new_task,
            "questions": response_questions or [],
        }
        if third_scene_confidence is not None:
            payload["third_scene_confidence"] = third_scene_confidence
        return _build_algorithm_response(payload)

    def classify_secondary_scene(extracted_attributes=None):
        """执行二级场景分类，并补齐关键词到中间结果。"""
        second_chain = build_scene_chain(QWEN_API_KEY, model_name=MODEL_NAME) if QWEN_API_KEY else None
        second_cls = SceneClassifier(second_chain)
        result = second_cls.get_secondary_scene(
            user_input,
            history_chat,
            primary_scene=final_primary_scene,
            extracted_attributes=extracted_attributes,
        )
        normalized_intermediate = dict(result.get("intermediate_result") or {})
        normalized_intermediate["keywords"] = keywords
        if extracted_attributes:
            normalized_intermediate["attributes"] = extracted_attributes
        result["intermediate_result"] = normalized_intermediate
        return result

    def classify_third_scene(second_scene_value, fields):
        """执行三级场景分类，并把关键词写回字段上下文。"""
        normalized_fields = dict(fields or {})
        normalized_fields["keywords"] = keywords
        third_chain = build_third_chain(QWEN_API_KEY, model_name=MODEL_NAME) if QWEN_API_KEY else None
        third_cls = ThirdSceneClassifier(third_chain, threshold=0.5)
        result = third_cls.classify_third_scene(
            second_scene=second_scene_value,
            user_input=user_input,
            history=history_chat,
            tokens=keywords,
            fields=normalized_fields,
            primary_scene=final_primary_scene
        )
        result["intermediate_result"] = normalized_fields
        return result

    def build_need_third_scene_response(
        response_secondary_scene,
        response_third_scene,
        third_result,
        base_intermediate=None,
        attributes=None,
    ):
        """构造“需要用户补充三级场景”的响应。"""
        preserved_intermediate = dict(third_result.get('intermediate_result') or {})
        if base_intermediate:
            preserved_intermediate.update(base_intermediate)
        return build_response(
            205,
            third_result['prompt'],
            response_secondary_scene,
            response_third_scene,
            build_intermediate(preserved_intermediate, attributes=attributes),
            third_scene_confidence=third_result.get("confidence"),
        )

    def resolve_followup_third_scene(current_secondary_scene, base_intermediate, allow_reclassify=False):
        """续接任务时决定沿用请求中的三级场景，还是重新判断三级场景。"""
        resolved_third_scene = requested_third_scene
        if resolved_third_scene or not allow_reclassify:
            return resolved_third_scene or _default_third_scene(current_secondary_scene), None

        third_result = classify_third_scene(current_secondary_scene, base_intermediate)
        log.info(f'重新获取的三级场景结果：{third_result}')
        resolved_third_scene = third_result.get('chosen_third_scene') or _default_third_scene(current_secondary_scene)
        return resolved_third_scene, third_result

    def extract_or_merge_attributes(base_intermediate, existing_log_message=None, result_log_message=None):
        """根据是否已有属性，决定执行增量合并还是重新抽取。"""
        existing_attributes = (base_intermediate or {}).get('attributes', {}) or {}
        if existing_attributes:
            if existing_log_message:
                log.info(f'{existing_log_message}：{existing_attributes}')
            attributes = extractor.smart_merge_attributes(existing_attributes, user_input, history_chat)
        else:
            attributes = extractor.extract_attributes(user_input, history_chat)

        if result_log_message:
            log.info(f'{result_log_message}：{attributes}')
        return attributes

    def generate_from_attributes(
        response_secondary_scene,
        response_third_scene,
        attributes,
        base_intermediate,
        success_message='问题生成，请用户确认',
        third_scene_confidence=None,
    ):
        """基于属性结果继续做缺参判断和最终问题生成。"""
        attributes = normalize_endpoint_perspective(attributes, user_input, auth)
        grouping_result = grouping_service.infer(user_input, attributes)
        attributes["分组方式"] = merge_grouping_expression(
            attributes.get("分组方式"),
            grouping_result.get("dimensions", []),
        )
        log.info("分组维度推断结果：%s", grouping_result)
        log.info(f'属性提取结果：{attributes}')
        missing_check = extractor.check_necessary_attributes(attributes)
        log.info(f'属性检查结果：{missing_check}')

        if missing_check['has_missing']:
            return build_response(
                202,
                missing_check['prompt'],
                response_secondary_scene,
                response_third_scene,
                build_intermediate(base_intermediate, attributes=attributes, missing_attributes=missing_check['missing']),
                third_scene_confidence=third_scene_confidence,
            )

        out = fill_template_pipeline_from_attributes(
            attributes=attributes,
            secondary_scene=response_secondary_scene,
            third_scene=response_third_scene,
            keywords=keywords,
            defaults_path=DEFAULTS_PATH,
            n_rewrites=1,
            api_key=QWEN_API_KEY,
            model_name=MODEL_NAME,
        )
        log.info(f'问题生成结果：{out}')

        if out.get('status_code') == 200:
            return build_response(
                203,
                success_message,
                response_secondary_scene,
                response_third_scene,
                build_intermediate(base_intermediate, attributes=attributes, missing_attributes=[]),
                response_questions=out.get('rewrites', []),
                third_scene_confidence=third_scene_confidence,
            )

        return build_response(
            202,
            out.get('prompt', '请补充或确认关键信息'),
            response_secondary_scene,
            response_third_scene,
            build_intermediate(base_intermediate, attributes=attributes),
            third_scene_confidence=third_scene_confidence,
        )

    def handle_scene_flow():
        """处理 100/101/200/201 这类场景识别主流程。"""
        log.info('处理场景判断流程')
        extracted_attributes = extractor.extract_attributes(user_input, history_chat)
        secondary_result = classify_secondary_scene(extracted_attributes)
        log.info(f'二级场景判断结果：{secondary_result}')
        resolved_secondary_scene = secondary_result["secondary_scene"]

        if secondary_result['status_code'] == 201:
            resolved_third_scene = _default_third_scene(resolved_secondary_scene)
            return generate_from_attributes(
                resolved_secondary_scene,
                resolved_third_scene,
                extracted_attributes,
                secondary_result['intermediate_result'],
            )

        third_result = classify_third_scene(resolved_secondary_scene, secondary_result["intermediate_result"])
        log.info(f'三级场景判断结果：{third_result}')
        resolved_third_scene = third_result.get("chosen_third_scene") or _default_third_scene(resolved_secondary_scene)

        if third_result['status_code'] == 205:
            attributes = normalize_endpoint_perspective(extracted_attributes, user_input, auth)
            return build_need_third_scene_response(
                resolved_secondary_scene,
                resolved_third_scene,
                third_result,
                attributes=attributes,
            )

        return generate_from_attributes(
            resolved_secondary_scene,
            resolved_third_scene,
            extracted_attributes,
            third_result['intermediate_result'],
            third_scene_confidence=third_result.get("confidence"),
        )

    def handle_attribute_completion():
        """处理 202 状态下的补参流程。"""
        log.info('处理任务字段补全')
        resolved_third_scene, third_result = resolve_followup_third_scene(
            secondary_scene,
            intermediate_result,
            allow_reclassify=True,
        )
        if third_result and third_result['status_code'] == 205:
            return build_need_third_scene_response(
                secondary_scene,
                resolved_third_scene,
                third_result,
                base_intermediate=intermediate_result,
                attributes=(intermediate_result or {}).get('attributes'),
            )

        attributes = extract_or_merge_attributes(
            intermediate_result,
            existing_log_message='已有的属性',
            result_log_message='合并后的属性',
        )
        return generate_from_attributes(
            secondary_scene,
            resolved_third_scene,
            attributes,
            intermediate_result,
        )

    def handle_confirmation():
        """处理 203 状态下的确认流程。"""
        log.info('处理字段确认')
        if correction_result and correction_result.get("intent") in {"clarify", "other"}:
            return build_response(
                203,
                correction_result.get("clarification_prompt") or (
                    "请确认当前属性和最终问题是否正确；如需修改，请说明具体字段和正确值。"
                ),
                secondary_scene,
                requested_third_scene,
                build_intermediate(intermediate_result),
                response_questions=questions,
            )
        return build_response(
            203,
            '问题生成，请用户确认',
            secondary_scene,
            requested_third_scene,
            build_intermediate(intermediate_result),
            response_questions=questions,
        )

    def handle_third_scene_completion():
        """处理 205 状态下的三级场景补全流程。"""
        log.info('处理三级场景补全')
        resolved_third_scene, _ = resolve_followup_third_scene(secondary_scene, intermediate_result)
        if _looks_like_third_scene_answer(user_input):
            attributes = dict((intermediate_result or {}).get('attributes') or {})
        else:
            attributes = extract_or_merge_attributes(intermediate_result)
        return generate_from_attributes(
            secondary_scene,
            resolved_third_scene,
            attributes,
            intermediate_result,
        )

    def handle_modification():
        """处理 204 状态下的查询修改流程。"""
        log.info('处理用户修改')
        has_structured_correction = correction_result and correction_result.get("intent") == "modify"
        if not has_structured_correction and _looks_like_full_query(user_input):
            log.info('204修改态收到完整查询，按新任务场景流程重跑，避免与上一题属性串扰')
            return handle_scene_flow()

        resolved_third_scene, _ = resolve_followup_third_scene(secondary_scene, intermediate_result)
        modification_intermediate = dict(intermediate_result or {})
        success_message = '问题已修改，请用户确认'
        if has_structured_correction:
            existing_attributes = modification_intermediate.get("attributes") or {}
            attributes, correction_audit = correction_service.apply_patch(
                existing_attributes,
                correction_result,
            )
            modification_intermediate["correction"] = correction_audit
            changed_fields = list(correction_audit.get("updated_fields", {}).keys())
            if changed_fields:
                success_message = (
                    f'已根据您的反馈修改{"、".join(changed_fields)}，'
                    '请再次确认属性和最终问题'
                )
            log.info('结构化纠正后的属性：%s', attributes)
        else:
            attributes = extract_or_merge_attributes(
                intermediate_result,
                result_log_message='用户修改后的属性',
            )
        return generate_from_attributes(
            secondary_scene,
            resolved_third_scene,
            attributes,
            modification_intermediate,
            success_message=success_message,
        )

    try:
        if status_code in SCENE_FLOW_STATUS_CODES:
            return handle_scene_flow()

        if status_code == 202:
            return handle_attribute_completion()

        if status_code == 203:
            return handle_confirmation()

        if status_code == 205:
            return handle_third_scene_completion()

        if status_code == 204:
            return handle_modification()

        log.warning(f'收到未处理的状态码：{status_code}')
        return build_response(
            500,
            f'未知状态码：{status_code}',
            secondary_scene,
            requested_third_scene,
            build_intermediate(intermediate_result),
        )

    except Exception as e:
        log.error(f'处理过程中发生错误：{e}', exc_info=True)
        return build_response(
            500,
            '处理失败，请检查本地服务和模型配置。',
            secondary_scene,
            requested_third_scene,
            build_intermediate(intermediate_result),
        )

    finally:
        end_time = time.time()
        log.info(f'算法处理分析用户问题耗时:{end_time-start_time:.2f}s')


if __name__ == '__main__':
    app.run(debug=False, host=CommonConfig.ALGO_HOST, port=CommonConfig.ALGO_PORT)
