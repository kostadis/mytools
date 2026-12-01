import json
from pathlib import Path
import subprocess
import sys

VERIFIER = Path(__file__).resolve().parents[1] / "verify_summaries.py"


def run(tmp_path, entries):
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps(entries))
    return subprocess.run(
        [sys.executable, str(VERIFIER), "--campaign-dir", str(tmp_path), "--plan", str(plan)],
        capture_output=True, text=True, check=False,
    )


def test_skips_unselected_sources_and_outputs(tmp_path):
    source = tmp_path / "named_chapter.md"
    source.write_text("A long chapter about the gate. " * 20)
    output = tmp_path / "named_summary.md"
    output.write_text("## Scenes\n\n### The gate\n\n- The gate.\n\n## NPCs\n\n(none)\n")
    decoy = tmp_path / "summaries/haiku/002-existing/session-summary.md"
    decoy.parent.mkdir(parents=True)
    decoy.write_text("An unrelated and invalid summary. " * 100)
    result = run(tmp_path, [{"ch": 2, "chapter": source.name, "out": output.name}])
    assert result.returncode == 0, result.stdout + result.stderr
    assert "summaries found      : 1" in result.stdout


def test_duplicate_chapter_index_refuses(tmp_path):
    source = tmp_path / "named_chapter.md"
    output = tmp_path / "named_summary.md"
    source.touch()
    output.touch()
    entry = {"ch": 2, "chapter": source.name, "out": output.name}
    result = run(tmp_path, [entry, entry])
    assert result.returncode == 2
    assert "duplicate chapter index" in result.stderr
