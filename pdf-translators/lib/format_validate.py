"""Validate a staged source-copy document and report actual renderer availability."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from check_5etools_load import find_fivetools, node_probe
from validate_adventure import validate


def main():
    data = json.load(sys.stdin)
    result = validate(data)
    if not result.ok:
        raise ValueError(str(result.errors))
    fork = find_fivetools(os.getenv("FIVETOOLS_DIR") or str(Path.home() / "src/5e-tools-kostadis"))
    if fork is None or not shutil.which("node"):
        print("renderer_not_run")
        return
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "candidate.json"
        path.write_text(json.dumps(data, ensure_ascii=False))
        problems = node_probe(fork, path)
    if problems != []:
        raise ValueError(f"renderer failed: {problems}")
    print("passed")


if __name__ == "__main__":
    main()
