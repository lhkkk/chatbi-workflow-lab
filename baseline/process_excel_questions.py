#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""基于 Excel 新版 sheet 的 ChatBI 场景/属性评测脚本。"""

import argparse
import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

import pandas as pd
import requests

from utils.test_supplement import load_test_supplements
from utils.api_case_utils import convert_keys_to_snake_case


DEFAULT_INPUT_FILE = "questions.xlsx"
DEFAULT_OUTPUT_FILE = "chatbi_result_full.xlsx"
DEFAULT_SHEET_NAME = "新版"
DEFAULT_BASE_URL = "http://127.0.0.1:8001"
DEFAULT_MAX_RETRIES = 10

SCENE_COLUMN_MAPPING = [
    ("一级场景划分", "chatbi一级场景", "一级场景"),
    ("二级场景划分", "chatbi二级场景", "二级场景"),
    ("三级场景", "chatbi三级场景", "三级场景"),
]

ALL_ATTRIBUTE_COLUMNS = [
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
    "单端查询",
    "模糊匹配",
    "上行下行",
]

MATCH_ATTRIBUTE_COLUMNS = [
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
    "模糊匹配",
]

MANDATORY_FIELDS = {"本端", "对端", "时间"}

INPUT_COLUMN_ALIASES = {
    "源端": "本端",
    "源端类型": "本端业务类型",
    "对端类型": "对端业务类型",
}


@dataclass
class ProcessResult:
    """记录单条问题处理结果和自动补充情况。"""

    response: Optional[Dict[str, Any]]
    success: bool
    applied_supplements: Set[str] = field(default_factory=set)
    applied_supplement_values: Dict[str, str] = field(default_factory=dict)


class ChatBIClient:
    """模拟前端调用后端，驱动多轮补参直到结束。"""

    def __init__(self, base_url: str = DEFAULT_BASE_URL, auth: Optional[Dict[str, str]] = None):
        self.base_url = base_url.rstrip("/")
        self.auth = auth or {"province": "ALL", "city": "ALL"}
        self.session_id = ""
        self.history: List[Dict[str, Any]] = []

    def reset_conversation(self) -> None:
        """为每个问题创建独立会话，避免缓存串扰。"""
        self.session_id = f"excel_eval_{int(time.time())}_{uuid.uuid4().hex[:8]}"
        self.history = []

    def send_request(
        self,
        user_input: str,
        status_code: int = 100,
        primary_scene: str = "",
        secondary_scene: str = "",
        third_scene: str = "",
        intermediate_result: Optional[Dict[str, Any]] = None,
        questions: Optional[List[str]] = None,
    ) -> Optional[Dict[str, Any]]:
        """按前端方式向后端发送请求。"""
        payload = {
            "session_id": self.session_id,
            "status_code": status_code,
            "user_input": user_input,
            "history_input": self.history,
            "primary_scene": primary_scene,
            "secondary_scene": secondary_scene,
            "third_scene": third_scene,
            "intermediate_result": intermediate_result or {},
            "questions": questions or [],
            "auth": self.auth,
        }

        try:
            response = requests.post(
                f"{self.base_url}/task/process",
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=3000,
            )
        except requests.exceptions.RequestException as exc:
            print(f"请求异常: {exc}")
            return None

        if response.status_code != 200:
            print(f"请求失败，状态码: {response.status_code}")
            return None

        result = convert_keys_to_snake_case(response.json())
        self.history.append({"role": "user", "content": user_input})
        if result.get("analysis_result"):
            self.history.append({"role": "assistant", "content": result["analysis_result"]})
        return result

    def _build_followup_input(
        self,
        question: str,
        response: Dict[str, Any],
        supplements: Dict[str, str],
    ) -> Tuple[str, Optional[str]]:
        """根据追问内容挑选默认补充值。"""
        analysis_result = str(response.get("analysis_result", "") or "")
        status_code = int(response.get("status_code", 0) or 0)

        if "时间范围" in analysis_result or analysis_result.endswith("时间。") or "时间" in analysis_result:
            return supplements.get("时间", ""), "时间"
        if "对端信息" in analysis_result or "对端" in analysis_result:
            return supplements.get("对端", ""), "对端"
        if "本端信息" in analysis_result or "本端" in analysis_result:
            return supplements.get("本端", ""), "本端"

        if status_code == 202:
            return supplements.get("时间", ""), "时间"
        if status_code == 201:
            if supplements.get("对端"):
                return supplements.get("对端", ""), "对端"
            return supplements.get("本端", ""), "本端"

        return question, None

    def process_question(
        self,
        question: str,
        supplements: Dict[str, str],
        max_retries: int = DEFAULT_MAX_RETRIES,
    ) -> ProcessResult:
        """处理单个问题，必要时自动补充本端/对端/时间。"""
        self.reset_conversation()
        applied_supplements: Set[str] = set()
        applied_supplement_values: Dict[str, str] = {}
        response = self.send_request(question, status_code=100)
        if not response:
            return ProcessResult(
                response=None,
                success=False,
                applied_supplements=applied_supplements,
                applied_supplement_values=applied_supplement_values,
            )

        last_response = response
        retry_count = 0

        while retry_count < max_retries:
            status_code = int(last_response.get("status_code", 0) or 0)
            if status_code == 203:
                return ProcessResult(
                    response=last_response,
                    success=True,
                    applied_supplements=applied_supplements,
                    applied_supplement_values=applied_supplement_values,
                )
            if status_code == 400:
                return ProcessResult(
                    response=last_response,
                    success=False,
                    applied_supplements=applied_supplements,
                    applied_supplement_values=applied_supplement_values,
                )

            user_input, supplement_field = self._build_followup_input(question, last_response, supplements)
            if supplement_field:
                applied_supplements.add(supplement_field)
                applied_supplement_values[supplement_field] = user_input

            next_response = self.send_request(
                user_input=user_input,
                status_code=status_code,
                primary_scene=last_response.get("primary_scene", ""),
                secondary_scene=last_response.get("secondary_scene", ""),
                third_scene=last_response.get("third_scene", ""),
                intermediate_result=last_response.get("intermediate_result", {}) or {},
                questions=last_response.get("questions", []) or [],
            )
            if not next_response:
                break

            last_response = next_response
            retry_count += 1

        return ProcessResult(
            response=last_response,
            success=False,
            applied_supplements=applied_supplements,
            applied_supplement_values=applied_supplement_values,
        )


def extract_attributes(intermediate_result: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """从算法中间结果里提取统一属性结构。"""
    attributes = dict((intermediate_result or {}).get("attributes", {}) or {})
    return {field: attributes.get(field, "") for field in ALL_ATTRIBUTE_COLUMNS}


def _normalize_text(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        text = str(value)
    else:
        text = str(value).strip()
    if text.lower() == "nan":
        return ""
    return text.replace("外省", "省外")


def _safe_json_loads(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return json.loads(value)
    except Exception:
        return None


def _normalize_multi_value(field: str, value: Any) -> List[str]:
    text = _normalize_text(value)
    parsed = _safe_json_loads(value)
    items: List[str] = []

    if isinstance(parsed, list):
        items = [_normalize_text(item) for item in parsed]
    elif text:
        if field == "流向":
            if "双向" in text or "流入流出" in text:
                items = ["流入", "流出"]
            else:
                items = [direction for direction in ("流入", "流出") if direction in text] or [text]
        else:
            items = [text]

    deduplicated = []
    for item in items:
        if item and item not in deduplicated:
            deduplicated.append(item)
    return deduplicated


def _normalize_fuzzy_value(value: Any) -> str:
    text = _normalize_text(value)
    if text in {"是", "True", "true", "TRUE", "1"}:
        return "True"
    if text in {"否", "False", "false", "FALSE", "0"}:
        return "False"
    return text


def _normalize_actual_value(
    field: str,
    actual_raw: Any,
    applied_supplements: Set[str],
) -> Any:
    """把自动补充值视为评测空值。"""
    if field in MANDATORY_FIELDS and field in applied_supplements:
        return ""
    if field == "本端业务类型" and "本端" in applied_supplements:
        return ""
    if field == "对端业务类型" and "对端" in applied_supplements:
        return ""
    return actual_raw


def _resolve_type_actual_value(
    field: str,
    expected_raw: Any,
    actual_raw: Any,
    row: pd.Series,
    applied_supplements: Set[str],
) -> Any:
    """处理端类型字段在默认补参场景下的评测口径。"""
    endpoint_field = "本端" if field == "本端业务类型" else "对端"
    if endpoint_field not in applied_supplements:
        return actual_raw

    expected_endpoint = _normalize_text(row.get(endpoint_field, ""))
    expected_type = _normalize_text(expected_raw)

    # 默认补参代表标注端点为空；若标注类型也为空，则端类型一并按空处理。
    if expected_endpoint == "" and expected_type == "":
        return ""
    return actual_raw


def _values_match(
    field: str,
    expected_raw: Any,
    actual_raw: Any,
    row: pd.Series,
    applied_supplements: Set[str],
) -> bool:
    expected = _normalize_text(expected_raw)
    if field in {"本端业务类型", "对端业务类型"}:
        actual_raw = _resolve_type_actual_value(field, expected_raw, actual_raw, row, applied_supplements)
    else:
        actual_raw = _normalize_actual_value(field, actual_raw, applied_supplements)
    actual = _normalize_text(actual_raw)

    if field == "流向":
        return _normalize_multi_value(field, expected_raw) == _normalize_multi_value(field, actual_raw)

    if field == "模糊匹配":
        return _normalize_fuzzy_value(expected_raw) == _normalize_fuzzy_value(actual_raw)

    if expected == "" and actual == "":
        return True

    return expected == actual


def _build_match_columns() -> List[str]:
    scene_match_columns = [f"{label}匹配" for _, _, label in SCENE_COLUMN_MAPPING]
    attr_match_columns = [f"{field}匹配" for field in MATCH_ATTRIBUTE_COLUMNS]
    return [
        *scene_match_columns,
        *attr_match_columns,
        "场景全匹配",
        "属性全匹配",
        "整行全匹配",
    ]


def _build_required_columns(df: pd.DataFrame) -> List[str]:
    original_columns = [
        "客户问题",
        "查询系统",
        "查询维度",
        "一级场景划分",
        "二级场景划分",
        "三级场景",
        "业务需求描述",
        *ALL_ATTRIBUTE_COLUMNS,
        "关键词",
        "用户输入",
        "查询的SQL",
    ]
    for column in original_columns:
        if column not in df.columns:
            df[column] = ""

    chatbi_columns = [
        "chatbi状态码",
        "chatbi处理成功",
        "chatbi补充字段",
        "chatbi一级场景",
        "chatbi二级场景",
        "chatbi三级场景",
        "chatbi属性结果",
        "chatbi最终问题",
    ]
    for column in chatbi_columns + _build_match_columns():
        if column not in df.columns:
            df[column] = ""

    return original_columns + chatbi_columns + _build_match_columns()


def _apply_input_column_aliases(df: pd.DataFrame) -> pd.DataFrame:
    """兼容生产用例表中的源端/对端类型列名，保留已填写的新列值。"""
    for source, target in INPUT_COLUMN_ALIASES.items():
        if source not in df.columns:
            continue
        if target not in df.columns:
            df[target] = df[source]
            continue
        blank = df[target].isna() | df[target].astype(str).str.strip().eq("")
        df.loc[blank, target] = df.loc[blank, source]
    return df


def _calculate_row_matches(row: pd.Series, actual_attributes: Dict[str, Any], applied_supplements: Set[str]) -> Dict[str, Any]:
    """计算单条问题的场景/属性匹配情况。"""
    result: Dict[str, Any] = {}

    scene_flags = []
    for expected_col, actual_col, label in SCENE_COLUMN_MAPPING:
        matched = _normalize_text(row.get(expected_col, "")) == _normalize_text(row.get(actual_col, ""))
        result[f"{label}匹配"] = matched
        scene_flags.append(matched)

    attr_flags = []
    for field in MATCH_ATTRIBUTE_COLUMNS:
        matched = _values_match(field, row.get(field, ""), actual_attributes.get(field, ""), row, applied_supplements)
        result[f"{field}匹配"] = matched
        attr_flags.append(matched)

    result["场景全匹配"] = all(scene_flags)
    result["属性全匹配"] = all(attr_flags)
    result["整行全匹配"] = result["场景全匹配"] and result["属性全匹配"]
    return result


def build_stats_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """汇总各场景和属性字段的匹配率。"""
    total_rows = len(df)
    stats_rows: List[Dict[str, Any]] = [
        {
            "类别": "总体",
            "指标": "处理成功率",
            "匹配数": int(pd.to_numeric(df["chatbi处理成功"], errors="coerce").fillna(False).astype(bool).sum()),
            "总数": total_rows,
        },
        {
            "类别": "总体",
            "指标": "场景全匹配率",
            "匹配数": int(pd.to_numeric(df["场景全匹配"], errors="coerce").fillna(False).astype(bool).sum()),
            "总数": total_rows,
        },
        {
            "类别": "总体",
            "指标": "属性全匹配率",
            "匹配数": int(pd.to_numeric(df["属性全匹配"], errors="coerce").fillna(False).astype(bool).sum()),
            "总数": total_rows,
        },
        {
            "类别": "总体",
            "指标": "整行全匹配率",
            "匹配数": int(pd.to_numeric(df["整行全匹配"], errors="coerce").fillna(False).astype(bool).sum()),
            "总数": total_rows,
        },
    ]

    for _, _, label in SCENE_COLUMN_MAPPING:
        column = f"{label}匹配"
        matched = int(pd.to_numeric(df[column], errors="coerce").fillna(False).astype(bool).sum())
        stats_rows.append({"类别": "场景", "指标": label, "匹配数": matched, "总数": total_rows})

    for field in MATCH_ATTRIBUTE_COLUMNS:
        column = f"{field}匹配"
        matched = int(pd.to_numeric(df[column], errors="coerce").fillna(False).astype(bool).sum())
        stats_rows.append({"类别": "属性", "指标": field, "匹配数": matched, "总数": total_rows})

    stats_df = pd.DataFrame(stats_rows)
    stats_df["匹配率"] = stats_df.apply(
        lambda row: round((row["匹配数"] / row["总数"]) * 100, 2) if row["总数"] else 0.0,
        axis=1,
    )
    return stats_df


def evaluate_questions(
    input_file: str,
    output_file: str,
    sheet_name: str,
    base_url: str,
    process_count: Optional[int],
    max_retries: int,
) -> None:
    """执行 Excel 问题批量评测。"""
    input_path = Path(input_file)
    output_path = Path(output_file)
    if not input_path.exists():
        raise FileNotFoundError(f"未找到输入文件：{input_file}")

    df = _apply_input_column_aliases(pd.read_excel(input_path, sheet_name=sheet_name))
    if "客户问题" not in df.columns:
        raise ValueError(f"sheet {sheet_name} 中缺少“客户问题”列")

    required_columns = _build_required_columns(df)
    process_df = df if process_count is None else df.head(process_count).copy()
    supplements = load_test_supplements()
    client = ChatBIClient(base_url=base_url)

    print(f"成功读取 {sheet_name} sheet，共 {len(process_df)} 条待处理问题")
    print(f"默认补充值：{supplements}")

    for index, row in process_df.iterrows():
        question = row.get("客户问题", "")
        if pd.isna(question) or not str(question).strip():
            print(f"跳过空问题，行号: {index + 2}")
            continue

        print(f"\n处理第 {index + 1} 条问题: {question}")
        result = client.process_question(str(question), supplements=supplements, max_retries=max_retries)
        response = result.response or {}
        intermediate_result = response.get("intermediate_result", {}) or {}
        actual_attributes = extract_attributes(intermediate_result)

        df.at[index, "chatbi状态码"] = response.get("status_code", "")
        df.at[index, "chatbi处理成功"] = bool(result.success)
        df.at[index, "chatbi补充字段"] = "、".join(sorted(result.applied_supplements))
        df.at[index, "chatbi一级场景"] = response.get("primary_scene", "")
        df.at[index, "chatbi二级场景"] = response.get("secondary_scene", "")
        df.at[index, "chatbi三级场景"] = response.get("third_scene", "")
        df.at[index, "chatbi属性结果"] = json.dumps(actual_attributes, ensure_ascii=False)

        questions = response.get("questions", []) or []
        final_question = questions[0] if questions else response.get("analysis_result", "")
        df.at[index, "chatbi最终问题"] = final_question

        match_result = _calculate_row_matches(df.loc[index], actual_attributes, result.applied_supplements)
        for key, value in match_result.items():
            df.at[index, key] = value

        print(
            f"状态码={df.at[index, 'chatbi状态码']}, "
            f"场景全匹配={df.at[index, '场景全匹配']}, "
            f"属性全匹配={df.at[index, '属性全匹配']}"
        )
        time.sleep(1)

    result_df = df.loc[process_df.index, required_columns]
    stats_df = build_stats_dataframe(result_df)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        result_df.to_excel(writer, sheet_name="匹配结果", index=False)
        stats_df.to_excel(writer, sheet_name="匹配统计", index=False)

    print(f"\n评测完成，结果已写入：{output_file}")
    print(stats_df.to_string(index=False))


def check_server_status(base_url: str) -> bool:
    """检查后端服务是否可访问。"""
    try:
        response = requests.get(f"{base_url.rstrip('/')}/task/health", timeout=10)
        return response.status_code in {200, 405}
    except Exception:
        return False


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="基于新版 sheet 运行 ChatBI Excel 评测")
    parser.add_argument("--input-file", default=DEFAULT_INPUT_FILE, help="输入 Excel 文件")
    parser.add_argument("--output-file", default=DEFAULT_OUTPUT_FILE, help="输出 Excel 文件")
    parser.add_argument("--sheet-name", default=DEFAULT_SHEET_NAME, help="需要评测的 sheet 名称")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="后端服务地址")
    parser.add_argument("--process-count", type=int, default=None, help="仅处理前 N 条，默认处理全部")
    parser.add_argument("--max-retries", type=int, default=DEFAULT_MAX_RETRIES, help="单题最多补参轮数")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    print("ChatBI Excel 问题评测脚本")
    print("=" * 50)
    if not check_server_status(args.base_url):
        print("警告：后端服务可能未启动，请先确认 ./start.sh restart 已执行")

    evaluate_questions(
        input_file=args.input_file,
        output_file=args.output_file,
        sheet_name=args.sheet_name,
        base_url=args.base_url,
        process_count=args.process_count,
        max_retries=args.max_retries,
    )


if __name__ == "__main__":
    main()
