import json
from pathlib import Path

from workflow_lab import sample_question


def test_sample() -> None:
    assert sample_question() == "昨天从甲地到乙地的流量是多少？"


def test_single_owner_policy() -> None:
    config = Path("loopx-workflow.config.json")
    policy = json.loads(config.read_text())
    assert policy["authorization_mode"] == "single_owner"
    acceptance = policy["single_owner_risk_acceptance"]
    assert acceptance["accepted_by"] == "lhkkk"
    assert acceptance["accepted_at"]
    assert policy["authorization_mode_epoch"]
