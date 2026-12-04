#!/usr/bin/env python3
"""Stage the mneme-approved NPC files for the existing directory-based scanners."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile


CORPUS_FILES = Path(__file__).resolve().parents[1] / "_shared" / "corpus" / "corpus_files.py"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign-dir", required=True, type=Path)
    parser.add_argument("--scratch", required=True, type=Path)
    args = parser.parse_args()

    toc = subprocess.run(
        [sys.executable, str(CORPUS_FILES), "npcs", "--campaign-dir", str(args.campaign_dir)],
        text=True,
        stdout=subprocess.PIPE,
    )
    if toc.returncode:
        return toc.returncode

    files = {}
    for line in toc.stdout.splitlines():
        if line == "# npcs: declared, 0 files":
            continue
        fields = line.split("\t", 2)
        if len(fields) != 3 or fields[0] != "npcs":
            print("REFUSE: unexpected NPC listing from corpus_files.py", file=sys.stderr)
            return 2
        path = Path(fields[2])
        if not path.is_absolute() or not path.is_file():
            print(f"REFUSE: listed NPC file is absent: {path}", file=sys.stderr)
            return 2
        # The scanners recognize basenames (including filename-derived
        # aliases), so use the original names and refuse a collision.
        if path.name in files:
            print(f"REFUSE: listed NPC files have the same basename: {path.name}", file=sys.stderr)
            return 2
        files[path.name] = path

    # The caller owns the scratch directory and cleans it up after scanning.
    # Return the path only once the complete set of links is ready.
    try:
        target = Path(tempfile.mkdtemp(prefix="corpus-npcs-", dir=args.scratch))
        for name, source in files.items():
            (target / name).symlink_to(source)
    except OSError as exc:
        print(f"REFUSE: could not stage the declared NPC files: {exc}", file=sys.stderr)
        return 2
    print(target.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
