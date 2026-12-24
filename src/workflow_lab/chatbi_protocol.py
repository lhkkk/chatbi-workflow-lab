"""Shared wire contract for the loopback-only synthetic lab."""

import logging
import os
import re
from dataclasses import dataclass
from time import monotonic
from typing import Any
from uuid import uuid4

from flask import Flask, Response, g, request
from werkzeug.exceptions import HTTPException

Data = dict[str, Any]
DEGRADED = "模型不可用，已降级（待确认候选）"
FAILURES = {
    "auth_failed": ("MODEL_AUTH_FAILED", "模型鉴权失败"),
    "timeout": ("MODEL_TIMEOUT", "模型请求超时"),
    "upstream_5xx": ("MODEL_UPSTREAM_5XX", "模型服务异常"),
    "unavailable": ("MODEL_UNAVAILABLE", "模型不可用"),
}
ERRORS = {
    400: ("INVALID_INPUT", "输入无效"),
    403: ("FORBIDDEN", "权限不足"),
    500: ("INTERNAL", "服务异常"),
}
PLACE = r"[一-龥]{1,8}地"
TIME = r"(今天|昨天|前天)"
DIRECT = re.compile(rf"{TIME}({PLACE})到({PLACE})的流出流量")
FLOW = re.compile(rf"{TIME}从({PLACE})流向({PLACE})的流量")
STANDARD = re.compile(rf"查询{TIME}从({PLACE})流向({PLACE})的(流出)?流量")


@dataclass(frozen=True)
class Binding:
    subject: str
    endpoints: tuple[str, ...]
    token: str

    def allows(self, text: str) -> bool:
        match = DIRECT.fullmatch(text) or FLOW.fullmatch(text)
        return bool(
            self.subject.strip()
            and self.token.strip()
            and match
            and match[2] != match[3]
            and {match[2], match[3]} <= set(self.endpoints)
        )

    def permits(self, result: Data) -> bool:
        flow, view, attrs = result["physicalFlow"], result["view"], result["attributes"]
        match = STANDARD.fullmatch(result["standardQuestion"])
        return bool(
            match
            and {
                match[2],
                match[3],
                flow["from"],
                flow["to"],
                view["local"],
                view["remote"],
                attrs["本端"],
                attrs["对端"],
            }
            <= set(self.endpoints)
        )


def local_binding() -> Binding:
    if os.getenv("CHATBI_ISOLATED") != "1":
        raise RuntimeError("请先确认本机单用户隔离")
    return Binding(
        os.getenv("CHATBI_SUBJECT", ""),
        tuple(os.getenv("CHATBI_ENDPOINTS", "").split(",")),
        os.getenv("CHATBI_TOKEN", ""),
    )


def normalize(value: Any) -> Any:
    if isinstance(value, list):
        return [normalize(item) for item in value]
    if not isinstance(value, dict):
        return value
    result: Data = {}
    for key, item in value.items():
        name = re.sub(r"_([a-z])", lambda m: m[1].upper(), key)
        if name == "historyChat":
            name = "historyInput"
        item = normalize(item)
        if name in result and (
            type(item) is not type(result[name]) or item != result[name]
        ):
            raise ValueError
        result[name] = item
    return result


def read_input(*, internal: bool) -> Data:
    raw = normalize(request.get_json())
    if not isinstance(raw, dict):
        raise TypeError
    session = raw.get("sessionId", uuid4().hex)
    if not isinstance(session, str) or not session.strip():
        raise ValueError
    g.session = session
    if internal and "requestId" in raw:
        rid = raw["requestId"]
        if not isinstance(rid, str) or not re.fullmatch("[a-zA-Z0-9-]{1,64}", rid):
            raise ValueError
        g.rid = rid
    status = raw.get("statusCode", 100)
    text = raw.get("userInput")
    if (
        type(status) is not int
        or status not in (100, 101)
        or not isinstance(text, str)
        or not text.strip()
    ):
        raise ValueError
    history, questions = raw.get("historyInput", []), raw.get("questions", [])
    if not isinstance(history, list) or not all(
        isinstance(row, dict)
        and all(isinstance(row.get(k), str) for k in ("role", "content"))
        for row in history
    ):
        raise ValueError
    if not isinstance(questions, list) or not all(
        isinstance(q, str) for q in questions
    ):
        raise ValueError
    for key in ("primaryScene", "secondaryScene", "thirdScene"):
        if raw.get(key) is not None and not isinstance(raw[key], str):
            raise ValueError
    meta, auth = raw.get("intermediateResult", {}), raw.get("auth", {})
    if (
        not isinstance(meta, dict)
        or not isinstance(meta.get("attributes", {}), dict)
        or not all(
            isinstance(meta.get(k, []), list) for k in ("missingAttributes", "keywords")
        )
    ):
        raise ValueError
    if not isinstance(auth, dict) or not all(
        isinstance(auth.get(k, ""), str) for k in ("province", "city")
    ):
        raise ValueError
    # V1 never forwards client-asserted identity or previous task state.
    return {
        "requestId": g.rid,
        "sessionId": session,
        "userInput": text.strip(),
        "statusCode": status,
        "historyInput": [],
        "questions": [],
        "primaryScene": "",
        "secondaryScene": "",
        "thirdScene": "",
        "intermediateResult": {
            "attributes": {},
            "missingAttributes": [],
            "keywords": [],
        },
    }


def envelope(
    code: int,
    status: str | None = "not_called",
    failure: str | None = None,
    result: Data | None = None,
    problem: tuple[str, str] | None = None,
    clarification: Data | None = None,
) -> Data:
    candidate = result is not None and status == "failed"
    error = None
    questions: list[str] = []
    if clarification is not None:
        kind = "clarification"
        message = clarification["question"]
        questions = []
    elif result is None:
        key, message = problem or (
            FAILURES[failure] if failure and code == 500 else ERRORS[code]
        )
        error = {"code": key, "message": message}
        kind = "rejected" if code == 403 else "error"
        questions = []
    else:
        question = result["standardQuestion"]
        kind = "degraded_candidate" if candidate else "normal"
        message = DEGRADED if candidate else question
        questions = [DEGRADED + "：" + question if candidate else question]
    new_task = (code == 203 and status in ("succeeded", "failed")) or (
        code == 500 and status == "failed"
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
        "isNewTask": new_task,
        "intermediateResult": {
            "attributes": result["attributes"] if result else {},
            "missingAttributes": [],
            "keywords": [],
        },
        "questions": questions,
        "resultType": kind,
        "modelStatus": status,
        "modelError": failure,
        "degraded": candidate,
        "candidateOnly": candidate,
        "clarification": clarification
        or {
            "needed": False,
            "question": None,
            "missingSlots": [],
            "preservedSlots": {},
        },
        "results": [result] if result else [],
        "error": error,
    }


def service(name: str) -> Flask:
    app = Flask(name, static_folder=None)

    @app.before_request
    def start() -> None:
        g.rid, g.session, g.start = uuid4().hex, "", monotonic()

    @app.errorhandler(HTTPException)
    def protocol(exc: HTTPException) -> tuple[Data, int]:
        return envelope(400), exc.code or 400

    @app.after_request
    def audit(reply: Response) -> Response:
        data = reply.get_json()
        if isinstance(data, dict) and "statusCode" in data:
            event = {
                k: data[k]
                for k in (
                    "requestId",
                    "statusCode",
                    "resultType",
                    "modelStatus",
                    "modelError",
                )
            }
            event.update(
                elapsedMs=int(1000 * (monotonic() - g.start)),
                errorCode=(data["error"] or {}).get("code"),
            )
            logging.getLogger("chatbi").info(event)
        return reply

    return app


def result_for(time: str, source: str, target: str) -> Data:
    return {
        "standardQuestion": f"查询{time}从{source}流向{target}的流出流量",
        "physicalFlow": {"from": source, "to": target},
        "view": {
            "local": source,
            "remote": target,
            "direction": "outflow",
            "localType": None,
            "remoteType": None,
        },
        "scenario": {"level1": None, "level2": None, "level3": None},
        "attributes": {
            "时间": time,
            "本端": source,
            "对端": target,
            "流向": "流出",
            "数据类型": "流量",
        },
    }


def valid_result(item: Data) -> bool:
    # Only known synthetic fields may cross the service boundary.
    try:
        match = STANDARD.fullmatch(item["standardQuestion"])
        if not match:
            return False
        expected = result_for(match[1], match[2], match[3])
        attrs = item["attributes"]
        if attrs["时间"] not in ("昨天", "今天", "前天"):
            return False
        expected["attributes"]["时间"] = attrs["时间"]
        return item == expected
    except (KeyError, TypeError):
        return False
