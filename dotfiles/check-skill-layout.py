#!/usr/bin/env python3
"""Validate canonical shared skills, intentional runtime adapters, and harness-leakage rules."""

from __future__ import annotations

import argparse
import itertools
import json
import re
import sys
from pathlib import Path

ALLOWED_FRONTMATTER_KEYS = {"name", "description"}

LEAKAGE_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "harness_path",
        re.compile(
            r"(?:~|\$HOME|\$\{HOME\})/\.(?:claude|codex|gemini/config)/skills|"
            r"\$\{?CODEX_HOME\b|dotfiles/(?:claude|codex|antigravity)/skills|/home/kroussos"
        ),
    ),
    (
        "vendor_tool",
        re.compile(
            r"\b(?:AskUserQuestion|TaskCreate|TaskUpdate|SubagentStop|EnterPlanMode|"
            r"ExitPlanMode|ToolSearch|apply_patch|request_user_input|update_plan|"
            r"ask_question|edit_file|write_file|read_file|run_command|"
            r"invoke_subagent|update_steps)\b"
        ),
    ),
    (
        "port_boilerplate",
        re.compile(
            r"^## (?:Codex|Antigravity|Claude Code) (?:Compatibility|specifics)\b|"
            r"This is the (?:Codex|Antigravity) port",
            re.M,
        ),
    ),
    (
        "vendor_model_flag",
        re.compile(
            r"--model(?:\s+|=)[\"']?(?:claude-[\w.-]+|gemini-[\w.-]+|"
            r"(?:haiku|sonnet|opus)[\w.-]*|gpt-[456][\w.-]*|flash(?:_lite)?)\b",
            re.I,
        ),
    ),
    (
        "artifact_batch_review",
        re.compile(
            r"--save(?:\s+|=)artifact\b|claude(?:\.ai)?\s+Artifact\b|"
            r"`Artifact`\s+tool|\bartifact-changed\b",
            re.I,
        ),
    ),
]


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


def parse_frontmatter_keys(text: str) -> list[str] | None:
    """Return top-level YAML frontmatter keys, or None if no frontmatter block exists."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    keys: list[str] = []
    for line in lines[1:]:
        if line.strip() == "---":
            return keys
        if not line or line[0].isspace() or line.startswith("#"):
            continue
        if ":" in line:
            keys.append(line.split(":", 1)[0].strip())
    return None


def lint_markdown_file(md: Path, shared: Path) -> list[str]:
    """Lint a single Markdown file under shared/skills/ for harness leakage."""
    errors: list[str] = []
    rel = md.relative_to(shared)
    rel_str = rel.as_posix()
    text = md.read_text(encoding="utf-8")

    if len(rel.parts) == 2 and md.name == "SKILL.md":
        keys = parse_frontmatter_keys(text)
        if keys is None:
            errors.append(f"LEAKAGE [{rel_str}] missing YAML frontmatter")
        else:
            key_set = set(keys)
            for req in sorted(ALLOWED_FRONTMATTER_KEYS - key_set):
                errors.append(
                    f"LEAKAGE [{rel_str}] missing required frontmatter key: {req}"
                )
            for key in keys:
                if key not in ALLOWED_FRONTMATTER_KEYS:
                    errors.append(
                        f"LEAKAGE [{rel_str}] disallowed frontmatter key: {key}"
                    )

    for rule_name, pattern in LEAKAGE_RULES:
        for match in pattern.finditer(text):
            line_no = text[: match.start()].count("\n") + 1
            errors.append(
                f"LEAKAGE [{rel_str}:{line_no}] {rule_name}: {match.group(0)!r}"
            )
    return errors


def lint_shared_markdown(shared: Path, allowlist: object) -> list[str]:
    """Check canonical Markdown files under shared/skills/ for harness leakage."""
    errors: list[str] = []
    if not isinstance(allowlist, dict):
        return ["INVALID leakage_allowlist in skill-layout.json: expected JSON object"]

    shared_resolved = shared.resolve()
    valid_allowlist: set[str] = set()
    for rel_str, reason in sorted(allowlist.items()):
        has_reason = isinstance(reason, str) and bool(reason.strip())
        if not has_reason:
            errors.append(
                f"INVALID leakage_allowlist entry (missing reason): {rel_str}"
            )
        target = (shared / rel_str).resolve()
        if not target.is_relative_to(shared_resolved) or not target.is_file():
            errors.append(
                f"STALE leakage_allowlist entry (file not found under shared/skills): {rel_str}"
            )
            continue
        if not has_reason:
            continue
        if not lint_markdown_file(target, shared_resolved):
            errors.append(
                f"CLEAN leakage_allowlist entry (remove it — file has no leaks): {rel_str}"
            )
            continue
        valid_allowlist.add(target.relative_to(shared_resolved).as_posix())

    for md in sorted(shared_resolved.rglob("*.md")):
        if "__pycache__" in md.parts or ".pytest_cache" in md.parts:
            continue
        rel_str = md.relative_to(shared_resolved).as_posix()
        if rel_str in valid_allowlist:
            continue
        errors.extend(lint_markdown_file(md, shared_resolved))

    return errors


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

    adapters = manifest["intentional_adapters"]
    paired = set(adapters["paired"])
    declared_adapters = set(paired)
    exclusive_keys = [
        ("claude_only", {"claude"}),
        ("codex_only", {"codex"}),
        ("antigravity_only", {"antigravity"}),
        ("claude_antigravity", {"claude", "antigravity"}),
        ("codex_antigravity", {"codex", "antigravity"}),
    ]
    adapter_sides: dict[str, set[str]] = {}
    for rel_text in paired:
        adapter_sides.setdefault(rel_text, set()).update(side_map)
    for key, expected_sides in exclusive_keys:
        if not expected_sides.issubset(side_map):
            continue
        for rel_text in adapters.get(key, []):
            declared_adapters.add(rel_text)
            adapter_sides.setdefault(rel_text, set()).update(expected_sides)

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
            rel_posix = rel.as_posix()
            for side_name, side_root in sides:
                if side_name in adapter_sides.get(rel_posix, set()):
                    continue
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

    for rel_text in sorted(paired):
        rel = Path(rel_text)
        for side_name, side_root in sides:
            if not (side_root / rel).exists():
                errors.append(f"MISSING {side_name.capitalize()} adapter: {rel}")

    for key, expected_sides in exclusive_keys:
        if not expected_sides.issubset(side_map):
            continue
        for rel_text in adapters.get(key, []):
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

    errors.extend(lint_shared_markdown(shared, manifest.get("leakage_allowlist", {})))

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
    valid_statuses = {"shared", "ported", "claude-only", "candidate"}
    for entry in compatibility:
        name = entry.get("name", "<missing>")
        status = entry.get("status")
        if status not in valid_statuses:
            errors.append(f"INVALID compatibility status for {name}: {status}")
        if not entry.get("reason"):
            errors.append(f"MISSING compatibility reason: {name}")
        if status == "candidate" and not entry.get("missing_codex_equivalent"):
            errors.append(f"MISSING Codex gap for candidate: {name}")

        if status == "shared":
            canonical_skill = shared / name / "SKILL.md"
            if name not in declared or not canonical_skill.is_file():
                errors.append(f"SHARED skill missing canonical SKILL.md: {name}")
            if f"{name}/SKILL.md" in paired:
                errors.append(
                    f"SHARED skill must not be listed in intentional_adapters.paired: {name}/SKILL.md"
                )
            elif canonical_skill.is_file():
                for side_name, side_root in sides:
                    runtime = side_root / name / "SKILL.md"
                    if not link_level(runtime, side_root):
                        errors.append(
                            f"SHARED skill {name}/SKILL.md is not linked on {side_name}"
                        )
                    else:
                        try:
                            resolved = runtime.resolve(strict=True)
                        except FileNotFoundError:
                            errors.append(
                                f"SHARED skill {name}/SKILL.md is broken on {side_name}"
                            )
                        else:
                            if resolved != canonical_skill.resolve():
                                errors.append(
                                    f"SHARED skill {name}/SKILL.md points to wrong target on {side_name}: {resolved}"
                                )

        has_codex_port = (codex / name / "SKILL.md").is_file()
        if status == "ported":
            if not has_codex_port:
                errors.append(f"PORTED skill has no Codex adapter: {name}")
            if f"{name}/SKILL.md" not in paired:
                errors.append(
                    f"PORTED skill must be declared in intentional_adapters.paired "
                    f"(or classified shared): {name}/SKILL.md"
                )
        if status not in {"ported", "shared"} and has_codex_port:
            errors.append(f"Codex adapter is not classified ported/shared: {name}")
        if has_antigravity:
            has_agy_port = (antigravity / name / "SKILL.md").is_file()
            if status == "ported" and not has_agy_port:
                errors.append(f"PORTED skill has no Antigravity adapter: {name}")
            if (
                status not in {"ported", "shared"}
                and has_agy_port
                and f"{name}/SKILL.md" not in declared_adapters
            ):
                errors.append(
                    f"Antigravity adapter is not classified ported/shared: {name}"
                )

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
