"""V2 gateway corruption must keep modelStatus unknown (frozen V1 contract §状态字典)."""

from workflow_lab.chatbi_algorithm import algorithm
from workflow_lab.chatbi_orchestrator import orchestrator
from workflow_lab.chatbi_protocol import Binding, Data
from workflow_lab.chatbi_scenario import V2_ENDPOINTS, ScenarioEngine, StubDirectives

PAYLOAD = {
    "sessionId": "s-gateway-corrupt",
    "userInput": "昨天甲地到乙地的流出流量",
}


def test_v2_gateway_corruption_keeps_model_status_unknown() -> None:
    binding = Binding("tester", V2_ENDPOINTS, "synthetic")
    engine = ScenarioEngine(StubDirectives())
    algo = algorithm(binding, [binding], [engine.model], scenario=engine).test_client()

    def broken_send(body: Data, token: str) -> tuple[int, Data]:
        return 502, {"corrupt": True}

    v1 = (
        orchestrator(binding, broken_send)
        .test_client()
        .post("/task/process", json=PAYLOAD)
        .get_json()
    )
    v2 = (
        orchestrator(binding, broken_send, scenario=engine)
        .test_client()
        .post("/task/process", json=PAYLOAD)
        .get_json()
    )
    assert v1["statusCode"] == 500 and v1["modelStatus"] is None
    assert v2["statusCode"] == 500 and v2["error"]["code"] == "INTERNAL"
    for key in (
        "sessionId",
        "statusCode",
        "analysisResult",
        "primaryScene",
        "secondaryScene",
        "thirdScene",
        "thirdSceneConfidence",
        "isNewTask",
        "intermediateResult",
        "questions",
        "resultType",
        "modelStatus",
        "modelError",
        "degraded",
        "candidateOnly",
        "clarification",
        "results",
        "error",
    ):
        assert v2[key] == v1[key], key
