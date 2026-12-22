import json
from pathlib import Path

from workflow_lab import sample_question


def test_sample() -> None:
    assert sample_question() == "昨天从甲地到乙地的流量是多少？"


def test_independent_review() -> None:
    config = Path("loopx-workflow.config.json")
    assert json.loads(config.read_text())["authorization_mode"] == "independent"
