"""Repository checks for the ChatBI reference service."""

import json
from pathlib import Path


def review_mode(root: Path) -> str:
    config = json.loads((root / "loopx-workflow.config.json").read_text())
    return str(config["authorization_mode"])
