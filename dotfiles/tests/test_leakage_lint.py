"""Tests for canonical shared SKILL.md validation, 'shared' status, and harness-leakage linting."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

CHECK = Path(__file__).resolve().parent.parent / "check-skill-layout.py"

CLEAN_SKILL_MD = """---
name: alpha
description: Neutral test skill for alpha workflows.
---

# Alpha

Resolve `SKILL_DIR` from `$SKILL_ROOT/alpha`.
Ask the GM before applying edits.
Use the frontier writer tier from the Harness Runtime Mapping.
"""


def run_check(tmp: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CHECK), "--dotfiles", str(tmp)],
        capture_output=True,
        text=True,
    )


def make_repo(
    tmp: Path,
    *,
    skill_md: str = CLEAN_SKILL_MD,
    layout: dict | None = None,
    compat: list[dict] | None = None,
    link_mode: str = "whole_dir",
) -> None:
    (tmp / "shared/skills/alpha").mkdir(parents=True)
    (tmp / "shared/skills/alpha/SKILL.md").write_text(skill_md, encoding="utf-8")
    for side in ("claude", "codex", "antigravity"):
        (tmp / side / "skills").mkdir(parents=True)
        if link_mode == "whole_dir":
            (tmp / side / "skills/alpha").symlink_to("../../shared/skills/alpha")
        elif link_mode == "overlay_codex":
            if side == "codex":
                (tmp / "codex/skills/alpha/agents").mkdir(parents=True)
                (tmp / "codex/skills/alpha/SKILL.md").symlink_to(
                    "../../../shared/skills/alpha/SKILL.md"
                )
                (tmp / "codex/skills/alpha/agents/openai.yaml").write_text(
                    "interface:\n  display_name: Alpha\n", encoding="utf-8"
                )
            else:
                (tmp / side / "skills/alpha").symlink_to("../../shared/skills/alpha")

    default_layout = {
        "shared_skills": ["alpha"],
        "intentional_adapters": {
            "paired": [],
            "claude_only": [],
            "codex_only": ["alpha/agents/openai.yaml"] if link_mode == "overlay_codex" else [],
            "antigravity_only": [],
        },
        "leakage_allowlist": {},
    }
    if layout is not None:
        default_layout.update(layout)
    (tmp / "skill-layout.json").write_text(json.dumps(default_layout), encoding="utf-8")

    default_compat = [
        {
            "name": "alpha",
            "status": "shared",
            "reason": "Canonical harness-neutral skill in shared/skills/alpha.",
        }
    ]
    (tmp / "skill-compatibility.json").write_text(
        json.dumps({"skills": default_compat if compat is None else compat}),
        encoding="utf-8",
    )


def test_shared_skill_whole_dir_symlink_passes(tmp_path: Path) -> None:
    make_repo(tmp_path, link_mode="whole_dir")
    r = run_check(tmp_path)
    assert r.returncode == 0, r.stderr


def test_shared_skill_with_codex_overlay_passes(tmp_path: Path) -> None:
    make_repo(tmp_path, link_mode="overlay_codex")
    r = run_check(tmp_path)
    assert r.returncode == 0, r.stderr


def test_shared_status_rejects_copied_skill_md(tmp_path: Path) -> None:
    make_repo(tmp_path, link_mode="whole_dir")
    claude_alpha = tmp_path / "claude/skills/alpha"
    claude_alpha.unlink()
    claude_alpha.mkdir()
    (claude_alpha / "SKILL.md").write_text(CLEAN_SKILL_MD, encoding="utf-8")
    r = run_check(tmp_path)
    assert r.returncode == 1
    assert "CLAUDE copied, not linked: alpha/SKILL.md" in r.stderr


def test_shared_status_rejects_paired_adapter_entry(tmp_path: Path) -> None:
    make_repo(
        tmp_path,
        layout={
            "intentional_adapters": {
                "paired": ["alpha/SKILL.md"],
                "claude_only": [],
                "codex_only": [],
                "antigravity_only": [],
            }
        },
    )
    r = run_check(tmp_path)
    assert r.returncode == 1
    assert "shared" in r.stderr.lower() and "alpha/SKILL.md" in r.stderr


def test_shared_status_rejects_missing_canonical_skill_md(tmp_path: Path) -> None:
    make_repo(tmp_path, link_mode="whole_dir")
    (tmp_path / "shared/skills/alpha/SKILL.md").unlink()
    for side in ("claude", "codex", "antigravity"):
        p = tmp_path / side / "skills/alpha"
        p.unlink()
        p.mkdir()
        (p / "SKILL.md").write_text(CLEAN_SKILL_MD, encoding="utf-8")
    r = run_check(tmp_path)
    assert r.returncode == 1
    assert "alpha" in r.stderr


def test_ported_status_rejects_shared_skill_not_in_paired_adapters(tmp_path: Path) -> None:
    make_repo(
        tmp_path,
        link_mode="whole_dir",
        compat=[
            {
                "name": "alpha",
                "status": "ported",
                "reason": "Stale ported classification after migrating SKILL.md to shared/.",
            }
        ],
    )
    r = run_check(tmp_path)
    assert r.returncode == 1
    assert "PORTED" in r.stderr and "alpha" in r.stderr


@pytest.mark.parametrize(
    ("label", "content"),
    [
        ("claude_path", CLEAN_SKILL_MD + "\nRun `~/.claude/skills/alpha/run.py`.\n"),
        ("codex_path", CLEAN_SKILL_MD + "\nRun `~/.codex/skills/alpha/run.py`.\n"),
        ("agy_path", CLEAN_SKILL_MD + "\nRun `~/.gemini/config/skills/alpha/run.py`.\n"),
        (
            "codex_home_var_path",
            CLEAN_SKILL_MD + '\nREVIEW="${CODEX_HOME:-$HOME/.codex}/skills/_shared/review-artifact"\n',
        ),
        (
            "home_dot_claude_path",
            CLEAN_SKILL_MD + '\nRun "$HOME/.claude/skills/alpha/run.py".\n',
        ),
        (
            "dotfiles_harness_skills_path",
            CLEAN_SKILL_MD + "\nRun `python3 ~/src/mytools/dotfiles/claude/skills/alpha/run.py`.\n",
        ),
        ("kroussos_path", CLEAN_SKILL_MD + "\nSee `/home/kroussos/src/campaigns`.\n"),
        ("claude_tool", CLEAN_SKILL_MD + "\nAsk via `AskUserQuestion`.\n"),
        ("codex_tool", CLEAN_SKILL_MD + "\nEdit via `apply_patch`.\n"),
        ("agy_tool", CLEAN_SKILL_MD + "\nAsk via `ask_question` or `update_steps`.\n"),
        ("agy_subagent", CLEAN_SKILL_MD + "\nSpawn with `invoke_subagent`.\n"),
        ("task_create", CLEAN_SKILL_MD + "\nTrack with `TaskCreate`.\n"),
        ("tool_search", CLEAN_SKILL_MD + "\nLoad tools via `ToolSearch`.\n"),
        (
            "frontmatter_tools",
            "---\nname: alpha\ndescription: x\ntools: Read, Bash\n---\n\n# Alpha\n",
        ),
        (
            "frontmatter_metadata",
            "---\nname: alpha\ndescription: x\nmetadata:\n  short-description: y\n---\n\n# Alpha\n",
        ),
        (
            "frontmatter_arg_hint",
            "---\nname: alpha\ndescription: x\nargument-hint: foo\n---\n\n# Alpha\n",
        ),
        ("port_heading", CLEAN_SKILL_MD + "\n## Codex Compatibility\n\nUse chat.\n"),
        ("port_notice", CLEAN_SKILL_MD + "\nThis is the Antigravity port of alpha.\n"),
        ("model_haiku", CLEAN_SKILL_MD + "\nRun `cli --model haiku`.\n"),
        ("model_gpt5", CLEAN_SKILL_MD + "\nRun `cli --model gpt-5.6-sol`.\n"),
        ("model_opus", CLEAN_SKILL_MD + "\nRun `cli --model Opus`.\n"),
        ("model_gpt6", CLEAN_SKILL_MD + "\nRun `cli --model gpt-6.2-astra`.\n"),
        ("model_claude_sonnet", CLEAN_SKILL_MD + "\nRun `cli --model claude-sonnet-5-5`.\n"),
        ("model_eq_haiku", CLEAN_SKILL_MD + "\nRun `cli --model=haiku`.\n"),
        ("model_flash_lite", CLEAN_SKILL_MD + "\nRun `cli --model flash_lite`.\n"),
        ("model_claude_35", CLEAN_SKILL_MD + "\nRun `cli --model claude-3-5-sonnet`.\n"),
        ("model_gemini_flash", CLEAN_SKILL_MD + "\nRun `cli --model gemini-2.5-flash`.\n"),
        ("model_quoted_haiku", CLEAN_SKILL_MD + '\nRun `cli --model "haiku"`.\n'),
        ("save_artifact", CLEAN_SKILL_MD + "\nBuild with `--save artifact`.\n"),
        ("save_eq_artifact", CLEAN_SKILL_MD + "\nBuild with `--save=artifact`.\n"),
        ("claude_ai_artifact", CLEAN_SKILL_MD + "\nPublish a claude.ai Artifact.\n"),
        ("claude_artifact", CLEAN_SKILL_MD + "\nPublish a Claude Artifact.\n"),
        ("artifact_tool", CLEAN_SKILL_MD + "\nUse the `Artifact` tool to publish.\n"),
        ("artifact_changed", CLEAN_SKILL_MD + "\nWait for `artifact-changed`.\n"),
        ("missing_description", "---\nname: alpha\n---\n\n# Alpha\n"),
        ("empty_frontmatter", "---\n---\n\n# Alpha\n"),
    ],
)
def test_leakage_linter_catches_all_six_categories(
    tmp_path: Path, label: str, content: str
) -> None:
    make_repo(tmp_path, skill_md=content)
    r = run_check(tmp_path)
    assert r.returncode == 1, f"expected leakage failure for {label}, got ok"
    assert "LEAKAGE" in r.stderr


def test_leakage_linter_allows_valid_neutral_prose(tmp_path: Path) -> None:
    neutral = CLEAN_SKILL_MD + (
        "\nRead [CONTRACT.md](../_shared/review-artifact/CONTRACT.md).\n"
        "When using `codex-cli`, pass `--codex-reasoning-effort medium`.\n"
        "Pass `--backend <authorized-backend> --model <authorized-model>`.\n"
    )
    make_repo(tmp_path, skill_md=neutral)
    r = run_check(tmp_path)
    assert r.returncode == 0, r.stderr


def test_leakage_allowlist_honored_and_validates_entries(tmp_path: Path) -> None:
    leaking = CLEAN_SKILL_MD + "\nLegacy `~/.claude/skills/alpha/x.py`.\n"
    make_repo(
        tmp_path,
        skill_md=leaking,
        layout={"leakage_allowlist": {"alpha/SKILL.md": "Planned cleanup in Phase 2."}},
    )
    r = run_check(tmp_path)
    assert r.returncode == 0, r.stderr

    # Empty reason is rejected AND does not suppress leakage diagnostics.
    make_repo(
        tmp_path / "empty_reason",
        skill_md=leaking,
        layout={"leakage_allowlist": {"alpha/SKILL.md": "   "}},
    )
    r2 = run_check(tmp_path / "empty_reason")
    assert r2.returncode == 1
    assert "leakage_allowlist" in r2.stderr.lower()
    assert "LEAKAGE" in r2.stderr

    # Stale path pointing to nonexistent file is rejected.
    make_repo(
        tmp_path / "stale_path",
        skill_md=CLEAN_SKILL_MD,
        layout={"leakage_allowlist": {"alpha/missing.md": "No longer exists."}},
    )
    r3 = run_check(tmp_path / "stale_path")
    assert r3.returncode == 1
    assert "missing.md" in r3.stderr

    # Path traversal outside shared/skills is rejected.
    (tmp_path / "traversal").mkdir()
    (tmp_path / "traversal/outside.md").write_text("# Outside\n", encoding="utf-8")
    make_repo(
        tmp_path / "traversal/dot",
        skill_md=CLEAN_SKILL_MD,
        layout={"leakage_allowlist": {"../../../outside.md": "Escape attempt."}},
    )
    r4 = run_check(tmp_path / "traversal/dot")
    assert r4.returncode == 1
    assert "outside.md" in r4.stderr

    # Allowlisted file with zero remaining leaks fails as CLEAN so entries don't linger.
    make_repo(
        tmp_path / "clean_entry",
        skill_md=CLEAN_SKILL_MD,
        layout={"leakage_allowlist": {"alpha/SKILL.md": "Already cleaned up."}},
    )
    r5 = run_check(tmp_path / "clean_entry")
    assert r5.returncode == 1
    assert "CLEAN leakage_allowlist" in r5.stderr


def test_nested_reference_markdown_linted_without_frontmatter(tmp_path: Path) -> None:
    make_repo(tmp_path, link_mode="whole_dir")
    ref_dir = tmp_path / "shared/skills/alpha/references"
    ref_dir.mkdir()
    ref = ref_dir / "guide.md"
    ref.write_text("# Reference\n\nNo frontmatter needed here.\n", encoding="utf-8")
    r_ok = run_check(tmp_path)
    assert r_ok.returncode == 0, r_ok.stderr

    ref.write_text("# Reference\n\nAsk via `AskUserQuestion` or `~/.claude/skills/alpha`.\n", encoding="utf-8")
    r_bad = run_check(tmp_path)
    assert r_bad.returncode == 1
    assert "LEAKAGE [alpha/references/guide.md:" in r_bad.stderr
