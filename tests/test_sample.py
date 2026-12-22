from pathlib import Path

import pytest

from workflow_lab import review_mode


def test_independent_review() -> None:
    assert review_mode(Path.cwd()) == "independent"


def test_missing_policy_does_not_default_to_self_approval(tmp_path: Path) -> None:
    with pytest.raises(KeyError):
        (tmp_path / "loopx-workflow.config.json").write_text("{}")
        review_mode(tmp_path)
