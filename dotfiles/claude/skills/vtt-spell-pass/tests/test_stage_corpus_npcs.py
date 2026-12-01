import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "stage_corpus_npcs.py"


@pytest.mark.parametrize("case", ["declared", "empty", "undeclared", "missing", "collision"])
def test_stage_only_files_returned_by_mneme(tmp_path, case):
    campaign = tmp_path / "campaign"
    (campaign / ".mneme").mkdir(parents=True)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    dossier = campaign / "published" / "bard.md"
    dossier.parent.mkdir()
    dossier.write_text("# Bard\n")
    (dossier.parent / "unlisted.md").write_text("# Unlisted\n")
    files = [{"path": "published/bard.md"}] if case != "empty" else []
    if case == "missing":
        files = [{"path": "published/missing.md"}]
    if case == "collision":
        files.append({"path": "other/bard.md"})
        (campaign / "other").mkdir()
        (campaign / "other" / "bard.md").write_text("# Other bard\n")
    toc = {"valid": True, "kinds": {"npcs": {"files": files}} if case != "undeclared" else {}}
    mneme = tmp_path / "mneme"
    mneme.write_text(
        f"#!{sys.executable}\n"
        "import sys\n"
        f"assert sys.argv[1:] == ['corpus', 'toc', 'campaign', '--dir', {str(campaign)!r}, '--kind', 'npcs', '--json']\n"
        f"print({json.dumps(toc)!r})\n"
    )
    mneme.chmod(0o755)

    result = subprocess.run([
        sys.executable, str(SCRIPT), "--campaign-dir", str(dossier.parent), "--scratch", str(scratch),
    ], env={**os.environ, "MNEME_BIN": str(mneme)}, text=True, capture_output=True)

    if case in {"undeclared", "missing", "collision"}:
        assert result.returncode == 2
        assert "REFUSE:" in result.stderr
        assert not list(scratch.iterdir())
        return
    assert result.returncode == 0, result.stderr
    staged = sorted(Path(result.stdout.strip()).iterdir())
    if case == "declared":
        assert [path.name for path in staged] == ["bard.md"]
        assert staged[0].resolve() == dossier
    else:
        assert staged == []
