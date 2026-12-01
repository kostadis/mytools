#!/usr/bin/env python3
"""Resolve an original summary_native directory whose scan is bounded by mneme."""

import argparse
from pathlib import Path
import re
import subprocess
import sys

CORPUS_FILES = Path(__file__).resolve().parents[1] / "_shared/corpus/corpus_files.py"
CHAPTER_PREFIX = re.compile(r"^\d+[-_.]")


def toc_paths(campaign, kind):
    result = subprocess.run(
        [sys.executable, str(CORPUS_FILES), kind, "--campaign-dir", str(campaign)],
        capture_output=True, text=True, check=False,
    )
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"corpus helper could not resolve {kind}")
    paths = set()
    for line in result.stdout.splitlines():
        if line.startswith("#"):
            continue
        label, _, path = line.split("\t", 2)
        if label != kind or not Path(path).is_absolute():
            raise ValueError(f"invalid {kind} path row from corpus helper")
        paths.add(Path(path))
    return paths


def check_membership(directory, admitted, *, optional=False):
    """Mirror the CLI's regular lowercase Markdown file membership test."""
    observed = {path for path in directory.iterdir() if path.is_file() and path.suffix == ".md"} \
        if directory.is_dir() else set()
    if not observed and not optional:
        raise ValueError(f"{directory} has no readable Markdown inputs")
    undeclared, missing = sorted(observed - admitted), sorted(admitted - observed)
    if undeclared or missing:
        raise ValueError(
            f"{directory} does not match the declared inputs; "
            f"undeclared: {', '.join(path.name for path in undeclared) or '(none)'}; "
            f"missing: {', '.join(path.name for path in missing) or '(none)'}"
        )


def summary_directory(declared):
    candidates = {
        path for path in declared
        if path.suffix == ".md" and CHAPTER_PREFIX.match(path.name)
        and not any(parent.name == "summaries" for parent in path.parent.parents)
    }
    if not candidates:
        raise ValueError("the summaries TOC has no numbered Markdown chapter summaries")
    depth = min(len(path.parent.parts) for path in candidates)
    parents = {path.parent for path in candidates if len(path.parent.parts) == depth}
    if len(parents) != 1:
        raise ValueError("numbered TOC chapters do not share a single flat input directory")
    directory, = parents
    if any(not path.is_relative_to(directory) for path in candidates):
        raise ValueError("numbered TOC chapters are split across separate input directories")
    # Deeper workflow artifacts may also be declared in the same summaries
    # kind. The native CLI does not recurse, so they are not inputs here.
    admitted = {path for path in declared if path.parent == directory and path.suffix == ".md"}
    check_membership(directory, admitted)
    return directory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign-dir", type=Path, required=True)
    parser.add_argument("--npcs", action="store_true", help="Also verify the native NPC dossier scan")
    args = parser.parse_args()
    campaign = args.campaign_dir.resolve()
    try:
        directory = summary_directory(toc_paths(campaign, "summaries"))
        if args.npcs:
            npc_dir = campaign / "docs/npcs"
            declared = toc_paths(campaign, "npcs")
            check_membership(npc_dir, {p for p in declared if p.parent == npc_dir and p.suffix == ".md"}, optional=True)
    except (OSError, ValueError) as error:
        print(f"REFUSE: {error}", file=sys.stderr)
        return 2
    print(directory)
    return 0


if __name__ == "__main__":
    sys.exit(main())
