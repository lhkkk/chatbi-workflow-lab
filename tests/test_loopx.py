from pathlib import Path
from subprocess import run


def test_workflow_entrypoint(tmp_path: Path) -> None:
    entry = Path("bin/loopx-flow")
    assert entry.is_file()
    copy = tmp_path / entry
    copy.parent.mkdir()
    copy.write_bytes(entry.read_bytes())
    copy.chmod(0o755)
    result = run([copy, "doctor"], check=False, cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode != 0
    assert "bin/loopx-flow setup" in result.stderr
