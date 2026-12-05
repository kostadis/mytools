#!/usr/bin/env python3
"""Validate canonical shared skills and intentional runtime adapters."""

from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path


def files_below(root: Path):
    for path in root.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts or ".pytest_cache" in path.parts:
            continue
        yield path


def link_level(path: Path, side_root: Path) -> bool:
    """True if `path` or any directory between it and `side_root` is a symlink."""
    node = path
    while node != side_root and side_root in node.parents:
        if node.is_symlink():
            return True
        node = node.parent
    return False


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dotfiles", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()

    root = args.dotfiles.resolve()
    manifest = json.loads((root / "skill-layout.json").read_text(encoding="utf-8"))
    claude = root / "claude" / "skills"
    codex = root / "codex" / "skills"
    antigravity = root / "antigravity" / "skills"
    shared = root / "shared" / "skills"
    errors: list[str] = []

    sides: list[tuple[str, Path]] = [("claude", claude), ("codex", codex)]
    has_antigravity = antigravity.is_dir()
    if has_antigravity:
        sides.append(("antigravity", antigravity))
    side_map = dict(sides)

    declared = set(manifest["shared_skills"])
    present = {path.name for path in shared.iterdir() if path.is_dir()}
    for name in sorted(declared - present):
        errors.append(f"MISSING shared skill directory: {name}")
    for name in sorted(present - declared):
        errors.append(f"UNDECLARED shared skill directory: {name}")

    shared_files = 0
    for skill in sorted(declared & present):
        for canonical in files_below(shared / skill):
            shared_files += 1
            rel = canonical.relative_to(shared)
            for side_name, side_root in sides:
                runtime = side_root / rel
                if not link_level(runtime, side_root):
                    state = "missing" if not runtime.exists() else "copied, not linked"
                    errors.append(f"{side_name.upper()} {state}: {rel}")
                    continue
                try:
                    target = runtime.resolve(strict=True)
                except FileNotFoundError:
                    errors.append(f"{side_name.upper()} broken link: {rel}")
                    continue
                if target != canonical.resolve():
                    errors.append(f"{side_name.upper()} wrong link: {rel} -> {target}")

    adapters = manifest["intentional_adapters"]
    paired = set(adapters["paired"])
    declared_adapters = set(paired)
    for rel_text in sorted(paired):
        rel = Path(rel_text)
        for side_name, side_root in sides:
            if not (side_root / rel).exists():
                errors.append(f"MISSING {side_name.capitalize()} adapter: {rel}")

    exclusive_keys = [
        ("claude_only", {"claude"}),
        ("codex_only", {"codex"}),
        ("antigravity_only", {"antigravity"}),
        ("claude_antigravity", {"claude", "antigravity"}),
        ("codex_antigravity", {"codex", "antigravity"}),
    ]
    for key, expected_sides in exclusive_keys:
        if not expected_sides.issubset(side_map):
            continue
        for rel_text in adapters.get(key, []):
            declared_adapters.add(rel_text)
            rel = Path(rel_text)
            for side_name, side_root in sides:
                exists = (side_root / rel).exists()
                if side_name in expected_sides and not exists:
                    errors.append(f"MISSING {key} adapter on {side_name}: {rel}")
                elif side_name not in expected_sides and exists:
                    errors.append(f"{key} adapter unexpectedly exists on {side_name}: {rel}")

    # A new byte-identical regular file in multiple runtime trees recreates
    # multiple authorities. Shared implementations must enter the canonical tree.
    for (left_name, left_root), (right_name, right_root) in itertools.combinations(sides, 2):
        for left in files_below(left_root):
            rel = left.relative_to(left_root)
            right = right_root / rel
            if (
                rel.as_posix() in declared_adapters
                or link_level(left, left_root)
                or link_level(right, right_root)
            ):
                continue
            if right.is_file() and left.read_bytes() == right.read_bytes():
                errors.append(
                    f"DUPLICATED neutral file outside shared tree ({left_name}/{right_name}): {rel}"
                )

    compatibility = json.loads(
        (root / "skill-compatibility.json").read_text(encoding="utf-8")
    )["skills"]
    names = [entry.get("name") for entry in compatibility]
    if len(names) != len(set(names)):
        errors.append("DUPLICATED skill name in skill-compatibility.json")
    authored = {
        path.name for path in claude.iterdir() if (path / "SKILL.md").is_file()
    }
    classified = set(names)
    for name in sorted(authored - classified):
        errors.append(f"UNCLASSIFIED authored Claude skill: {name}")
    for name in sorted(classified - authored):
        errors.append(f"STALE compatibility entry: {name}")
    valid_statuses = {"ported", "claude-only", "candidate"}
    for entry in compatibility:
        name = entry.get("name", "<missing>")
        status = entry.get("status")
        if status not in valid_statuses:
            errors.append(f"INVALID compatibility status for {name}: {status}")
        if not entry.get("reason"):
            errors.append(f"MISSING compatibility reason: {name}")
        if status == "candidate" and not entry.get("missing_codex_equivalent"):
            errors.append(f"MISSING Codex gap for candidate: {name}")
        has_codex_port = (codex / name / "SKILL.md").is_file()
        if status == "ported" and not has_codex_port:
            errors.append(f"PORTED skill has no Codex adapter: {name}")
        if status != "ported" and has_codex_port:
            errors.append(f"Codex adapter is not classified ported: {name}")
        if has_antigravity:
            has_agy_port = (antigravity / name / "SKILL.md").is_file()
            if status == "ported" and not has_agy_port:
                errors.append(f"PORTED skill has no Antigravity adapter: {name}")
            if (
                status != "ported"
                and has_agy_port
                and f"{name}/SKILL.md" not in declared_adapters
            ):
                errors.append(f"Antigravity adapter is not classified ported: {name}")

    if errors:
        print("skill layout is invalid:", file=sys.stderr)
        for error in errors:
            print(f"  {error}", file=sys.stderr)
        return 1

    runtime_names = "/".join(name for name, _ in sides)
    print(
        f"skill layout valid ({runtime_names}): {shared_files} canonical files across "
        f"{len(declared)} shared skills; {len(authored)} skills classified"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
