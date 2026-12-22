# -*- coding: utf-8 -*-
"""Interpret user feedback after a generated question as a safe attribute patch."""

import json
import re
from copy import deepcopy
from typing import Any, Callable, Dict, Iterable, Optional

from config import CommonConfig
from models import chat_with_qwen
from utils.json_utils import safe_json_loads


log = CommonConfig.log

CORRECTION_INTENTS = {"confirm", "modify", "new_task", "clarify", "other"}
MERGEABLE_FIELDS = {"返回字段", "补充信息"}
EDITABLE_FIELDS = {
    "本端",
    "对端",
    "本端业务类型",
    "对端业务类型",
    "时间",
    "时间粒度",
    "分组方式",
    "剔除条件",
    "流量组合",
    "流向",
    "数据类型",
    "流速单位",
    "排名对象",
    "排名数量",
    "返回字段",
    "补充信息",
    "路由端口查询",
    "路由端口条件",
    "模糊匹配",
}
LEGACY_FIELD_ALIASES = {
    "本端类型": "本端业务类型",
    "对端类型": "对端业务类型",
    "源端": "本端",
    "目的端": "对端",
    "目标端": "对端",
}
CONFIRMATION_TEXTS = {
    "确认", "就这个", "这个就行", "是的", "对", "对的", "好的", "可以", "没问题",
}
NEW_TASK_SIGNALS = {
    "另一个问题", "另外一个问题", "换个问题", "新问题", "新的问题", "新任务",
    "重新开始", "重新提问", "重新问", "再问一个", "再查一个新的", "另起一个",
}


CORRECTION_PROMPT = """
你是 流量分析 流量分析系统的“确认反馈与属性纠正解析器”。

系统已经根据上一轮属性生成了一个标准问题。现在需要判断用户最新回复属于哪一种情况：

1. confirm：明确确认当前属性和标准问题，无需修改。
2. modify：纠正同一个查询中的一个或多个属性。
3. new_task：提出另一条可以独立成立的新查询，不能继承上一题属性。
4. clarify：明确表示当前结果不对，但没有给出足够的新值，需要继续追问。
5. other：既不是确认、属性纠正、新任务，也无法形成明确澄清。

重要规则：
- 不得根据常识猜测用户未明确提供的属性值。
- modify 只能输出用户明确要求变化的字段，未提及字段不得放入 updates 或 clears。
- “不是A，是B”“应该是B”“改成B”应输出 B。
- “本端和对端反了”使用 operations 中的 swap_endpoints，不要自行编造端点。
- 用户提出完整的新查询时必须输出 new_task，不得把它当成上一题的批量修改。
- 完整新查询通常以“查询/统计/分析/帮我查/看一下”等开头，并包含新的查询对象、时间、范围、方向、指标、分组等条件；即使其中某些字段与上一题相同，也必须输出 new_task。
- 如果用户输入是一整句完整查询，而不是“把/将/改成/换成/不要/加上/对端错了/时间错了”等明确修改表达，必须输出 new_task。
- 不得把完整查询中出现的时间、流向、分组、对端等拆成 updates 后继续继承上一题未提及字段；完整查询未提及的旧属性应视为不应继承，这是 new_task 信号。
- 例：当前问题是“示例甲到浙江今年7月份95峰值”，用户输入“查询自定义客户【示例甲】在最近半年按月统计省内省外流出95峰值流量” -> new_task，不是 modify，不能保留旧对端浙江。
- 例：当前问题是“示例甲最近半年省内省外流出95峰值”，用户输入“查询对端as为123的客户的省内流入流出流量，按月统计” -> new_task，不是 modify，不能继承旧本端、旧时间或旧指标。
- 例：用户输入“对端改成浙江”“时间换成7月”“流向改为流出” -> modify。
- 用户只说“错了”“不是这个”但没有给出正确值时输出 clarify。
- updates 字段名只能来自给定白名单。
- 流向可以是“流入”/“流出”字符串，也可以在用户明确要求双向时输出 ["流入","流出"]。
- “趋势图/折线图/图表/趋势/画图/转成趋势图”属于补充信息或展示要求，应输出 updates {{"补充信息":"趋势图"}}，不得把这些内容写入“数据类型”。
- 对“返回字段”“补充信息”这类可能多值的字段，必须用 merge_modes 说明是替换还是追加：
  - 用户说“改成/改为/换成/转成/替换为”时，merge_modes 对应字段输出 "replace"。
  - 用户说“加上/增加/追加/也要/再加/同时保留”时，merge_modes 对应字段输出 "append"。
  - 例：原来是折线图，用户说“改成趋势图” -> updates {{"补充信息":"趋势图"}}, merge_modes {{"补充信息":"replace"}}。
  - 例：原来是折线图，用户说“再加一个趋势图” -> updates {{"补充信息":"趋势图"}}, merge_modes {{"补充信息":"append"}}。
- 数据类型只能表示指标口径，如“均值流速”“95峰值”“峰值”“占比”；未明确要求修改指标时必须保持原数据类型。
- 流量组合必须是对象数组；路由端口查询必须是布尔值；其他字段通常使用字符串。

当前属性：
{attributes}

当前标准问题：
{question}

用户最新回复：
{user_input}

允许修改的字段：
{editable_fields}

严格输出 JSON，不要输出 Markdown 或额外文字：
{{
  "intent": "confirm|modify|new_task|clarify|other",
  "updates": {{}},
  "clears": [],
  "operations": [],
  "merge_modes": {{}},
  "reason": "一句话理由",
  "confidence": 0.0,
  "clarification_prompt": ""
}}
""".strip()


def _stringify_question(questions: Any) -> str:
    if isinstance(questions, (list, tuple)):
        return "\n".join(str(item) for item in questions if str(item).strip())
    return str(questions or "").strip()


def _normalize_field_name(field_name: Any) -> str:
    normalized = str(field_name or "").strip()
    return LEGACY_FIELD_ALIASES.get(normalized, normalized)


def _normalize_flow_value(value: Any) -> Any:
    """Normalize flow direction updates while preserving single-value compatibility."""
    if isinstance(value, (list, tuple, set)):
        directions = []
        for item in value:
            normalized = _normalize_flow_value(item)
            if isinstance(normalized, list):
                for direction in normalized:
                    if direction not in directions:
                        directions.append(direction)
            elif normalized and normalized not in directions:
                directions.append(normalized)
        if len(directions) == 1:
            return directions[0]
        return directions or None

    text = str(value or "").strip()
    if not text:
        return None
    if "流入" in text and "流出" in text:
        first_in = text.find("流入")
        first_out = text.find("流出")
        return ["流入", "流出"] if first_in < first_out else ["流出", "流入"]
    if "流入" in text:
        return "流入"
    if "流出" in text:
        return "流出"
    return None


def _normalize_supplementary_info(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    chart_keywords = [
        "趋势图", "折线图", "曲线图", "柱状图", "条形图",
        "饼图", "散点图", "面积图", "热力图", "图表",
    ]
    for keyword in chart_keywords:
        if keyword in text:
            return keyword
    if "趋势" in text:
        return "趋势"
    return text


def _normalize_updates(updates: Any) -> Dict[str, Any]:
    if not isinstance(updates, dict):
        return {}

    normalized = {}
    for field_name, value in updates.items():
        field_name = _normalize_field_name(field_name)
        if field_name not in EDITABLE_FIELDS or value is None:
            continue
        if field_name == "流量组合":
            if not isinstance(value, list):
                continue
            value = [item for item in value if isinstance(item, dict)]
        elif field_name == "路由端口查询":
            if not isinstance(value, bool):
                continue
        elif field_name == "模糊匹配":
            if not isinstance(value, (bool, str)):
                continue
        elif field_name == "流向":
            value = _normalize_flow_value(value)
            if not value:
                continue
        elif field_name == "数据类型":
            value = str(value).strip()
            if "图" in value or value == "趋势":
                supplementary_info = _normalize_supplementary_info(value)
                if supplementary_info:
                    normalized["补充信息"] = supplementary_info
                continue
            if value not in {"均值流速", "95峰值", "峰值", "占比"}:
                continue
        elif field_name == "补充信息":
            value = _normalize_supplementary_info(value)
            if not value:
                continue
        elif field_name == "返回字段":
            value = str(value or "").strip()
            if not value:
                continue
        elif isinstance(value, (dict, list, tuple, set)):
            continue
        else:
            value = str(value).strip()
            if not value:
                continue
        normalized[field_name] = value
    return normalized


def _normalize_merge_mode(value: Any) -> str:
    text = str(value or "").strip().lower()
    if text in {"append", "add", "merge", "追加", "增加", "合并"}:
        return "append"
    if text in {"replace", "set", "overwrite", "替换", "更换", "改成", "改为"}:
        return "replace"
    return ""


def _normalize_merge_modes(merge_modes: Any) -> Dict[str, str]:
    if not isinstance(merge_modes, dict):
        return {}
    normalized = {}
    for field_name, mode in merge_modes.items():
        field_name = _normalize_field_name(field_name)
        if field_name not in MERGEABLE_FIELDS:
            continue
        normalized_mode = _normalize_merge_mode(mode)
        if normalized_mode:
            normalized[field_name] = normalized_mode
    return normalized


def _infer_merge_mode(user_input: str, field_name: str) -> str:
    text = str(user_input or "").strip()
    if re.search(r"加上|增加|追加|也要|再加|再来|同时|一起|保留.*(?:并|和|及)", text):
        return "append"
    if re.search(r"改成|改为|换成|换为|转成|转为|替换|更换|不要.*要|不是.*是", text):
        return "replace"
    if field_name == "补充信息":
        return "replace"
    return "append"


def _normalize_clears(clears: Any) -> list:
    if not isinstance(clears, list):
        return []
    normalized = []
    for field_name in clears:
        field_name = _normalize_field_name(field_name)
        if field_name in EDITABLE_FIELDS and field_name not in normalized:
            normalized.append(field_name)
    return normalized


def _normalize_operations(operations: Any) -> list:
    if not isinstance(operations, list):
        return []
    return ["swap_endpoints"] if "swap_endpoints" in operations else []


def _confidence(value: Any) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except Exception:
        return 0.0


def _build_result(
    intent: str,
    reason: str,
    confidence: float,
    updates: Optional[Dict[str, Any]] = None,
    clears: Optional[Iterable[str]] = None,
    operations: Optional[Iterable[str]] = None,
    merge_modes: Optional[Dict[str, str]] = None,
    clarification_prompt: str = "",
    source: str = "rule",
) -> Dict[str, Any]:
    return {
        "intent": intent,
        "updates": dict(updates or {}),
        "clears": list(clears or []),
        "operations": list(operations or []),
        "merge_modes": dict(merge_modes or {}),
        "reason": reason,
        "confidence": _confidence(confidence),
        "clarification_prompt": clarification_prompt,
        "source": source,
    }


class AttributeCorrectionService:
    """Classify confirmation feedback and produce a constrained attribute patch."""

    def __init__(
        self,
        api_key: str = "",
        model_name: str = "",
        llm_call: Optional[Callable[..., str]] = None,
    ):
        self.api_key = api_key
        self.model_name = model_name
        self.llm_call = llm_call or chat_with_qwen

    def _rule_shortcut(self, user_input: str) -> Optional[Dict[str, Any]]:
        text = (user_input or "").strip()
        if not text:
            return _build_result(
                "clarify",
                "用户没有提供可处理的反馈",
                1.0,
                clarification_prompt="请确认当前属性和最终问题是否正确；如需修改，请说明具体字段和正确值。",
            )
        if text in CONFIRMATION_TEXTS:
            return _build_result("confirm", "用户明确确认当前结果", 1.0)
        if any(signal in text for signal in NEW_TASK_SIGNALS):
            return _build_result("new_task", "用户明确要求开始另一条查询", 0.99)
        return None

    def _rule_fallback(self, user_input: str) -> Dict[str, Any]:
        text = (user_input or "").strip()
        supplementary_info = _normalize_supplementary_info(text)
        if supplementary_info and re.search(r"(?:图|趋势)", supplementary_info):
            return _build_result(
                "modify",
                "模型不可用，按明确图形展示反馈修改补充信息",
                0.75,
                updates={"补充信息": supplementary_info},
                merge_modes={"补充信息": _infer_merge_mode(text, "补充信息")},
                source="rule_fallback",
            )

        if re.search(r"(本端|对端).{0,4}(反了|颠倒|互换|交换)", text):
            return _build_result(
                "modify",
                "用户明确要求交换本端和对端",
                0.9,
                operations=["swap_endpoints"],
                source="rule_fallback",
            )

        patterns = {
            "本端": r"(?:本端|源端)(?:错了|不对)?[\s，,：:]*(?:应该|应当)?(?:是|为|改成|改为|换成)?\s*([^，。；;]+)",
            "对端": r"(?:对端|目的端|目标端)(?:错了|不对)?[\s，,：:]*(?:应该|应当)?(?:是|为|改成|改为|换成)?\s*([^，。；;]+)",
            "时间": r"(?:时间|统计周期)(?:错了|不对)?[\s，,：:]*(?:应该|应当)?(?:是|为|改成|改为|换成)?\s*([^，。；;]+)",
            "流向": r"(?:流向)(?:错了|不对)?[\s，,：:]*(?:应该|应当)?(?:是|为|改成|改为|换成)?\s*(流入\s*(?:和|及|与|、|,|，)?\s*流出|流出\s*(?:和|及|与|、|,|，)?\s*流入|流入|流出)",
            "本端业务类型": r"(?:本端业务类型|本端类型)(?:错了|不对)?[\s，,：:]*(?:应该|应当)?(?:是|为|改成|改为|换成)?\s*(IDC\+MAN|IDC|MAN|城域网)",
            "对端业务类型": r"(?:对端业务类型|对端类型)(?:错了|不对)?[\s，,：:]*(?:应该|应当)?(?:是|为|改成|改为|换成)?\s*(IDC\+MAN|IDC|MAN|城域网)",
        }
        updates = {}
        for field_name, pattern in patterns.items():
            match = re.search(pattern, text, flags=re.IGNORECASE)
            if not match:
                continue
            value = match.group(1).strip()
            value = re.sub(r"^(?:是|为)", "", value).strip()
            if value:
                if field_name == "流向":
                    updates[field_name] = _normalize_flow_value(value)
                else:
                    updates[field_name] = "MAN" if value == "城域网" else value
        if updates:
            return _build_result(
                "modify",
                "模型不可用，使用明确字段表达进行纠正",
                0.75,
                updates=updates,
                source="rule_fallback",
            )

        if any(keyword in text for keyword in ["错了", "不对", "不是这个", "有问题"]):
            return _build_result(
                "clarify",
                "用户表示结果有误，但没有提供可确定的新属性值",
                0.9,
                clarification_prompt="请说明哪一项不正确，并给出正确值，例如“对端应为浙江”或“流向改为流入”。",
                source="rule_fallback",
            )

        return _build_result(
            "other",
            "无法判断用户是在确认、修改还是开始新查询",
            0.5,
            clarification_prompt="请确认当前结果，或明确说明要修改的属性；如需查询新问题，请直接输入完整问题。",
            source="rule_fallback",
        )

    def interpret(
        self,
        user_input: str,
        current_attributes: Optional[Dict[str, Any]],
        questions: Any,
    ) -> Dict[str, Any]:
        shortcut = self._rule_shortcut(user_input)
        if shortcut:
            return shortcut

        prompt = CORRECTION_PROMPT.format(
            attributes=json.dumps(current_attributes or {}, ensure_ascii=False),
            question=_stringify_question(questions),
            user_input=user_input or "",
            editable_fields="、".join(sorted(EDITABLE_FIELDS)),
        )
        try:
            raw_result = self.llm_call(
                [{"role": "user", "content": prompt}],
                model_name=self.model_name,
                api_key=self.api_key,
                temperature=0,
            )
            parsed = safe_json_loads(raw_result)
        except Exception as exc:
            log.warning("属性纠正模型调用失败，使用规则回退：%s", exc)
            parsed = None

        if not isinstance(parsed, dict) or parsed.get("intent") not in CORRECTION_INTENTS:
            log.warning("属性纠正模型返回不可解析，使用规则回退：%s", parsed)
            return self._rule_fallback(user_input)

        intent = parsed["intent"]
        updates = _normalize_updates(parsed.get("updates"))
        clears = _normalize_clears(parsed.get("clears"))
        operations = _normalize_operations(parsed.get("operations"))
        raw_merge_modes = (
            parsed.get("merge_modes")
            or parsed.get("mergeModes")
            or parsed.get("mergeMode")
            or {}
        )
        merge_modes = _normalize_merge_modes(raw_merge_modes)
        if (
            "补充信息" in updates
            and "补充信息" not in merge_modes
            and isinstance(raw_merge_modes, dict)
        ):
            data_type_mode = _normalize_merge_mode(raw_merge_modes.get("数据类型"))
            if data_type_mode:
                merge_modes["补充信息"] = data_type_mode
        for field_name in updates:
            if field_name in MERGEABLE_FIELDS and field_name not in merge_modes:
                merge_modes[field_name] = _infer_merge_mode(user_input, field_name)
        clarification_prompt = str(parsed.get("clarification_prompt") or "").strip()

        if intent == "modify" and not (updates or clears or operations):
            return _build_result(
                "clarify",
                parsed.get("reason") or "模型识别到修改意图，但没有得到明确修改值",
                parsed.get("confidence", 0.0),
                clarification_prompt=clarification_prompt or (
                    "请说明要修改的具体属性和正确值，例如“对端应为浙江”。"
                ),
                source="llm",
            )

        if intent in {"clarify", "other"} and not clarification_prompt:
            clarification_prompt = (
                "请确认当前结果，或明确说明要修改的属性和正确值；"
                "如需查询新问题，请直接输入完整问题。"
            )

        return _build_result(
            intent,
            str(parsed.get("reason") or "").strip(),
            parsed.get("confidence", 0.0),
            updates=updates,
            clears=clears,
            operations=operations,
            merge_modes=merge_modes,
            clarification_prompt=clarification_prompt,
            source="llm",
        )

    def apply_patch(
        self,
        existing_attributes: Optional[Dict[str, Any]],
        correction: Dict[str, Any],
    ) -> tuple:
        """Apply only validated fields and return both attributes and an audit record."""
        before = deepcopy(existing_attributes or {})
        after = deepcopy(before)

        if "swap_endpoints" in correction.get("operations", []):
            after["本端"], after["对端"] = after.get("对端", ""), after.get("本端", "")
            after["本端业务类型"], after["对端业务类型"] = (
                after.get("对端业务类型", ""),
                after.get("本端业务类型", ""),
            )
            if after.get("流向") == "流入":
                after["流向"] = "流出"
            elif after.get("流向") == "流出":
                after["流向"] = "流入"

        for field_name in correction.get("clears", []):
            if field_name in EDITABLE_FIELDS:
                after[field_name] = [] if field_name == "流量组合" else False if field_name in {
                    "路由端口查询", "模糊匹配"
                } else ""

        for field_name, value in correction.get("updates", {}).items():
            if field_name in EDITABLE_FIELDS:
                if field_name in {"返回字段", "补充信息"}:
                    mode = correction.get("merge_modes", {}).get(
                        field_name,
                        _infer_merge_mode(correction.get("original_input", ""), field_name),
                    )
                    if mode == "append":
                        existing_items = [
                            item.strip()
                            for item in re.split(r"[、,，;；]+", str(after.get(field_name) or ""))
                            if item.strip()
                        ]
                        new_items = [
                            item.strip()
                            for item in re.split(r"[、,，;；]+", str(value or ""))
                            if item.strip()
                        ]
                        merged_items = []
                        for item in existing_items + new_items:
                            if item not in merged_items:
                                merged_items.append(item)
                        after[field_name] = "、".join(merged_items)
                    else:
                        after[field_name] = str(value or "").strip()
                else:
                    after[field_name] = deepcopy(value)

        changes = {}
        for field_name in EDITABLE_FIELDS:
            if before.get(field_name) != after.get(field_name):
                changes[field_name] = {
                    "before": deepcopy(before.get(field_name)),
                    "after": deepcopy(after.get(field_name)),
                }

        audit = {
            "original_input": correction.get("original_input", ""),
            "updated_fields": changes,
            "source": correction.get("source", ""),
            "confidence": correction.get("confidence", 0.0),
            "reason": correction.get("reason", ""),
        }
        return after, audit
