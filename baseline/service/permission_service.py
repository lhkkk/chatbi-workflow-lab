# -*- coding: utf-8 -*-

import re
from copy import deepcopy
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple


PROVINCE_CODE_TO_NAME = {
    "BJ": "北京",
    "TJ": "天津",
    "HE": "河北",
    "SX": "山西",
    "NM": "内蒙古",
    "LN": "辽宁",
    "JL": "吉林",
    "HL": "黑龙江",
    "SH": "上海",
    "JS": "江苏",
    "ZJ": "浙江",
    "AH": "安徽",
    "FJ": "福建",
    "JX": "江西",
    "SD": "山东",
    "HA": "河南",
    "HB": "湖北",
    "HN": "湖南",
    "GD": "广东",
    "GX": "广西",
    "HI": "海南",
    "CQ": "重庆",
    "SC": "四川",
    "GZ": "贵州",
    "YN": "云南",
    "XZ": "西藏",
    "SN": "陕西",
    "GS": "甘肃",
    "QH": "青海",
    "NX": "宁夏",
    "XJ": "新疆",
    "HK": "香港",
    "MO": "澳门",
    "TW": "台湾",
}
PROVINCE_NAME_TO_CODE = {name: code for code, name in PROVINCE_CODE_TO_NAME.items()}

CITY_INFO = {
    "广州": ("GD", "GZ"),
    # 浙江
    "杭州": ("ZJ", "HZ"),
    "宁波": ("ZJ", "NB"),
    "温州": ("ZJ", "WZ"),
    "嘉兴": ("ZJ", "JX"),
    "湖州": ("ZJ", "HU"),
    "绍兴": ("ZJ", "SX"),
    "金华": ("ZJ", "JH"),
    "衢州": ("ZJ", "QZ"),
    "舟山": ("ZJ", "ZS"),
    "台州": ("ZJ", "TZ"),
    "丽水": ("ZJ", "LS"),
    # 江苏
    "南京": ("JS", "NJ"),
    "苏州": ("JS", "SZ"),
    "无锡": ("JS", "WX"),
    "常州": ("JS", "CZ"),
    "镇江": ("JS", "ZJ"),
    "南通": ("JS", "NT"),
    "扬州": ("JS", "YZ"),
    "盐城": ("JS", "YC"),
    "徐州": ("JS", "XZ"),
    "淮安": ("JS", "HA"),
    "连云港": ("JS", "LYG"),
    "泰州": ("JS", "TZ"),
    "宿迁": ("JS", "SQ"),
    # 安徽
    "合肥": ("AH", "HF"),
    "芜湖": ("AH", "WH"),
    "蚌埠": ("AH", "BB"),
    "淮南": ("AH", "HN"),
    "马鞍山": ("AH", "MAS"),
    "淮北": ("AH", "HB"),
    "铜陵": ("AH", "TL"),
    "安庆": ("AH", "AQ"),
    "黄山": ("AH", "HS"),
    "滁州": ("AH", "CZ"),
    "阜阳": ("AH", "FY"),
    "宿州": ("AH", "SZ"),
    "六安": ("AH", "LA"),
    "亳州": ("AH", "BZ"),
    "池州": ("AH", "CZ"),
    "宣城": ("AH", "XC"),
}

CITY_CODE_TO_NAMES = {}
for _city_name, (_province_code, _city_code) in CITY_INFO.items():
    CITY_CODE_TO_NAMES.setdefault((_province_code, _city_code), set()).add(_city_name)


def _stringify(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple, set)):
        return " ".join(_stringify(item) for item in value)
    if isinstance(value, dict):
        return " ".join(_stringify(item) for item in value.values())
    return str(value)


def _normalize_code(value) -> str:
    return str(value or "").strip().upper()


def _extract_region_scopes(text: str) -> List[Dict[str, Optional[str]]]:
    scopes = []
    if not text:
        return scopes

    for province_name, province_code in PROVINCE_NAME_TO_CODE.items():
        position = text.find(province_name)
        if position >= 0:
            scopes.append({"province": province_code, "city": None, "name": province_name, "position": position})

    for city_name, (province_code, city_code) in CITY_INFO.items():
        position = text.find(city_name)
        if position >= 0:
            scopes.append({"province": province_code, "city": city_code, "name": city_name, "position": position})

    return _dedupe_scopes(sorted(scopes, key=lambda item: item.get("position", 0)))


def _dedupe_scopes(scopes: Iterable[Dict[str, Optional[str]]]) -> List[Dict[str, Optional[str]]]:
    seen: Set[Tuple[Optional[str], Optional[str], str]] = set()
    deduped = []
    for scope in scopes:
        key = (scope.get("province"), scope.get("city"), scope.get("name") or "")
        if key in seen:
            continue
        seen.add(key)
        deduped.append(scope)
    return deduped


def _collect_requested_scopes(user_input: str, attributes: Optional[Dict] = None) -> List[Dict[str, Optional[str]]]:
    texts = [user_input or ""]
    if isinstance(attributes, dict):
        texts.extend([
            _stringify(attributes.get("本端")),
            _stringify(attributes.get("对端")),
        ])
    return _dedupe_scopes(scope for text in texts for scope in _extract_region_scopes(text))


def _requested_range_label(user_input: str, attributes: Optional[Dict], scopes: List[Dict[str, Optional[str]]]) -> str:
    if isinstance(attributes, dict):
        source = _stringify(attributes.get("本端")).strip()
        destination = _stringify(attributes.get("对端")).strip()
        if source and destination:
            return f"{source}到{destination}"
        if source or destination:
            return source or destination

    names = []
    for scope in scopes:
        name = scope.get("name")
        if name and name not in names:
            names.append(name)
    if len(names) >= 2:
        return "到".join(names[:2])
    if names:
        return names[0]

    compact = re.sub(r"\s+", "", user_input or "")
    return compact[:30] or "请求"


def _scope_matches_auth(scope: Dict[str, Optional[str]], auth_province: str, auth_city: str) -> bool:
    if auth_province == "ALL" and auth_city == "ALL":
        return True

    scope_province = scope.get("province")
    scope_city = scope.get("city")

    if auth_city != "ALL":
        if auth_province == "ALL":
            return scope_city == auth_city
        return scope_province == auth_province and scope_city == auth_city

    if auth_province != "ALL":
        return scope_province == auth_province

    return True


def check_permission(auth: Optional[Dict], user_input: str = "", attributes: Optional[Dict] = None) -> Dict:
    """
    返回权限判断结果。

    仅在本端、对端均完整时校验。具体省/市权限下，两端至少需要有一端属于权限范围；
    客户、账号、IP、网段等非地域对象默认视为权限内对象，具体归属由 SQL 侧筛选。
    """
    if not isinstance(auth, dict):
        return {"allowed": True}

    auth_province = _normalize_code(auth.get("province") or "ALL")
    auth_city = _normalize_code(auth.get("city") or "ALL")
    if auth_province == "ALL" and auth_city == "ALL":
        return {"allowed": True}

    if not isinstance(attributes, dict):
        return {"allowed": True}

    source = _stringify(attributes.get("本端")).strip()
    destination = _stringify(attributes.get("对端")).strip()
    if not source or not destination:
        return {"allowed": True}

    source_auth_state = _endpoint_auth_state_with_context(
        source,
        destination,
        auth_province,
        auth_city,
    )
    destination_auth_state = _endpoint_auth_state_with_context(
        destination,
        source,
        auth_province,
        auth_city,
    )
    if source_auth_state is None and _looks_like_external_scope(source):
        source_auth_state = False
    if destination_auth_state is None and _looks_like_external_scope(destination):
        destination_auth_state = False
    if source_auth_state is not False or destination_auth_state is not False:
        return {"allowed": True}

    requested_scopes = _collect_requested_scopes(user_input, attributes)
    label = _requested_range_label(user_input, attributes, requested_scopes)
    return {
        "allowed": False,
        "status_code": 403,
        "analysis_result": f"权限不足，当前账号无权限访问{label}范围的数据。",
        "requested_scopes": requested_scopes,
    }


def _looks_like_non_geo_endpoint(value: Any) -> bool:
    text = _stringify(value).strip()
    if not text:
        return False
    if re.search(r"\d{1,3}(?:\.\d{1,3}){1,3}", text):
        return True
    return any(keyword in text.lower() for keyword in ["ip", "客户", "账号", "用户", "家宽", "企宽", "宽带"])


def _looks_like_external_scope(value: Any) -> bool:
    """省外/省际是泛化外部范围，不能单独证明命中当前权限。"""
    text = _stringify(value).strip()
    return any(keyword in text for keyword in ["省外", "外省", "省际", "跨省"])


def _auth_is_narrow(auth_province: str, auth_city: str) -> bool:
    return not (auth_province == "ALL" and auth_city == "ALL")


def _text_matches_auth(text: Any, auth_province: str, auth_city: str) -> bool:
    return any(_scope_matches_auth(scope, auth_province, auth_city) for scope in _extract_region_scopes(_stringify(text)))


def _endpoint_auth_state(text: Any, auth_province: str, auth_city: str) -> Optional[bool]:
    endpoint = _stringify(text).strip()
    if not endpoint:
        return None

    if re.match(r"^(?:自定义)?客户(?!id|ID)\S+", endpoint):
        return True

    scopes = _extract_region_scopes(endpoint)
    if scopes:
        return any(_scope_matches_auth(scope, auth_province, auth_city) for scope in scopes)
    if _looks_like_non_geo_endpoint(endpoint):
        return True
    return None


def _endpoint_auth_state_with_context(
    endpoint: Any,
    counterpart: Any,
    auth_province: str,
    auth_city: str,
) -> Optional[bool]:
    """独立“省内各地市”相对权限省；裸“省内/本省”优先相对另一端。"""
    endpoint_text = _stringify(endpoint).strip()
    if any(keyword in endpoint_text for keyword in ["省内", "本省"]):
        if re.search(r"(?:省内|本省)\s*(?:各个?|全部)?地市", endpoint_text):
            return True
        counterpart_scopes = _extract_region_scopes(_stringify(counterpart))
        if counterpart_scopes:
            return any(
                _scope_matches_auth(scope, auth_province, auth_city)
                for scope in counterpart_scopes
            )
        return True
    return _endpoint_auth_state(endpoint_text, auth_province, auth_city)


def _has_explicit_endpoint_flow(user_input: str) -> bool:
    text = user_input or ""
    return any(
        marker in text
        for marker in ["流出到", "流入到", "流出至", "流入至", "流至", "流向", "到", "来自"]
    ) or bool(
        re.search(r".+从.+来(?:的)?(?:流量|流速|数据|统计|分析|$)", text)
    )


def _has_explicit_direction_declaration(user_input: str) -> bool:
    return bool(re.search(r"流向\s*(?:是|为|:|：|=)?\s*(流入|流出)", user_input or ""))


def _extract_explicit_perspective_types(user_input: str) -> Tuple[str, str]:
    text = user_input or ""
    type_pattern = r"(idc\+man|idc|man|城域网)"
    source_match = re.search(
        rf"本端(?:类型|业务类型)?\s*(?:是|为|:|：|=)?\s*{type_pattern}",
        text,
        flags=re.IGNORECASE,
    )
    destination_match = re.search(
        rf"对端(?:类型|业务类型)?\s*(?:是|为|:|：|=)?\s*{type_pattern}",
        text,
        flags=re.IGNORECASE,
    )

    def normalize(match) -> str:
        if not match:
            return ""
        value = match.group(1).upper()
        return "MAN" if value == "城域网" else value

    return normalize(source_match), normalize(destination_match)


def _apply_explicit_perspective_types(attributes: Dict, user_input: str) -> Dict:
    source_type, destination_type = _extract_explicit_perspective_types(user_input)
    if source_type:
        attributes["本端业务类型"] = source_type
    if destination_type:
        attributes["对端业务类型"] = destination_type
    return attributes


def _should_skip_endpoint_perspective(user_input: str, attributes: Dict) -> bool:
    text = user_input or ""
    direction = _stringify(attributes.get("流向"))
    if any(keyword in text.lower() for keyword in ["pcdn", "ip+username"]):
        return True
    if any(keyword in text for keyword in ["拉流", "被拉流", "对端限制", "分别"]):
        return True
    if any(keyword in text for keyword in ["端口详情", "路由器", "所属地市", "所属IDC客户", "所属客户"]):
        return True
    if direction in {"拉流", "被拉流"}:
        return True
    return False


def normalize_endpoint_perspective(attributes: Optional[Dict], user_input: str, auth: Optional[Dict]) -> Dict:
    """
    按用户权限将端点调整为本端/对端视角。
    """
    if not isinstance(attributes, dict):
        return attributes or {}
    if not isinstance(auth, dict):
        return attributes

    auth_province = _normalize_code(auth.get("province") or "ALL")
    auth_city = _normalize_code(auth.get("city") or "ALL")
    if not _auth_is_narrow(auth_province, auth_city):
        return attributes
    if _should_skip_endpoint_perspective(user_input, attributes):
        return attributes

    normalized = deepcopy(attributes)
    source = _stringify(normalized.get("本端")).strip()
    destination = _stringify(normalized.get("对端")).strip()
    if not source or not destination:
        return normalized

    source_matches_auth = _endpoint_auth_state_with_context(
        source,
        destination,
        auth_province,
        auth_city,
    ) is True
    destination_matches_auth = _endpoint_auth_state_with_context(
        destination,
        source,
        auth_province,
        auth_city,
    ) is True
    if source_matches_auth and destination_matches_auth:
        source_explicitly_matches_auth = _text_matches_auth(source, auth_province, auth_city)
        destination_explicitly_matches_auth = _text_matches_auth(destination, auth_province, auth_city)
        if source_explicitly_matches_auth != destination_explicitly_matches_auth:
            source_matches_auth = source_explicitly_matches_auth
            destination_matches_auth = destination_explicitly_matches_auth

    explicit_endpoint_flow = _has_explicit_endpoint_flow(user_input)
    explicit_direction = _has_explicit_direction_declaration(user_input)

    if source_matches_auth == destination_matches_auth:
        if (
            source_matches_auth
            and not explicit_direction
            and normalized.get("流向") in ("流入", "流出")
        ):
            normalized["流向"] = "流出"
        return _apply_explicit_perspective_types(normalized, user_input)

    if destination_matches_auth:
        normalized["本端"], normalized["对端"] = normalized.get("对端", ""), normalized.get("本端", "")
        normalized["本端业务类型"], normalized["对端业务类型"] = normalized.get("对端业务类型", ""), normalized.get("本端业务类型", "")
        if explicit_endpoint_flow and not explicit_direction and normalized.get("流向") in ("流入", "流出"):
            normalized["流向"] = "流入"
        return _apply_explicit_perspective_types(normalized, user_input)

    if source_matches_auth and explicit_endpoint_flow and not explicit_direction and normalized.get("流向") in ("流入", "流出"):
        normalized["流向"] = "流出"

    return _apply_explicit_perspective_types(normalized, user_input)


def build_permission_denied_response(session_id: str, analysis_result: str) -> Dict:
    return {
        "session_id": session_id,
        "status_code": 403,
        "analysis_result": analysis_result,
        "primary_scene": "",
        "secondary_scene": "",
        "third_scene": "",
        "intermediate_result": {},
        "is_new_task": False,
        "questions": [],
    }
