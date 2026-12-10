# Dotfiles Cross-Harness Skill Leverage — Phase 4 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Promote all 26 remaining `candidate` skills from `dotfiles/claude/skills/` into canonical harness-neutral `dotfiles/shared/skills/` symlinked into Claude, Codex, and Antigravity, so 45 of 48 skills live once across all three harnesses (leaving only the 3 intentional `claude-only` skills: `codebase-memory`, `dossier-merge`, `mempalace-campaign`, and keeping `dotfiles/hermes/` untouched).

**Architecture:** Builds directly on Phase 1 (`be08bc1`), Phase 2 (`6877367`), and Phase 3 (`0b8b02e`). Each of the 26 candidate skills is moved into `dotfiles/shared/skills/<name>/`, neutralized against the global `## Harness Runtime Mapping` (portable `name`/`description` frontmatter, `$SKILL_ROOT` paths, capability verbs, role-based model tiers + hard summary-writer ban, `--save local` + `serve_review.py` + `read_decisions.py --in ... --items ...` for `_shared/review-artifact` callers, capability-based MCP wording with fail-loudly guidance), and symlinked across `claude/`, `codex/`, and `antigravity/` (with `campaign-chapter-review/agents/openai.yaml` moved to a `codex_only` overlay matching the other 9 Codex overlays).

**Tech Stack:** Python 3 (`pytest`, stdlib), Bash (`check-skill-sync.sh`, `codex-links.sh`), Markdown + YAML frontmatter.

**Spec:** `docs/superpowers/specs/2026-12-08-dotfiles-skills-leverage-design.md` (Phase 4)

## Review Focus

1. **Zero silent regressions across all 26 promoted skills:** Every domain rule, human checkpoint, Mneme corpus rule, CLI flag, output path convention (including on-disk directory names like `summaries/haiku/`), and safety invariant must survive neutralization verbatim.
2. **Hard summary-writer ban & review-artifact standardization in `chapter-enhance`, `chapter-summarise`, and `corpus-gaps`:** Must preserve the frontier-writer-only / no-small-tier-for-summaries ban via Harness Runtime Mapping and standardize `_shared/review-artifact` callers on `--save local` + `serve_review.py` + `read_decisions.py --in ... --items ...`.
3. **Bundled scripts and tests intact across all 4 trees:** All bundled Python scripts (`campaign-chapter-review`, `chapter-enhance`, `chapter-summarise`, `corpus-gaps`, `ensemble-type-merge`, `entity-triage`, `module-inventory`, `registry-cleanup`, `scrub`, `transcript-rebuild`) and all 3 candidate pytest suites (`chapter-enhance`, `chapter-summarise`, `entity-triage`) must pass from `shared/`, `claude/`, `codex/`, and `antigravity/`.
4. **Codex overlay consistency for `campaign-chapter-review`:** `agents/openai.yaml` moved to `codex/skills/campaign-chapter-review/agents/openai.yaml` (`codex_only` in `skill-layout.json`), with `codex/skills/campaign-chapter-review/` linking `SKILL.md`, `references`, and `scripts` cleanly and passing isolated `CODEX_HOME` `./codex-links.sh --apply`.
5. **Capability-based MCP wording & tightened leakage linter:** `ToolSearch` and broadened `vendor_model_flag` enforced via TDD in `check-skill-layout.py`; MCP-dependent skills (`campaign-recall`, `drive-consolidate`, `drive-consolidate-links`, `ensemble-alias-review`, `entity-triage`, `pdf-table-markdown`, `registry-cleanup`, `table-book-cli`) state capabilities generically and fail loudly when unavailable.

---

### Task 1: Linter Hardening (TDD) & Phase 2/3 Minor Cleanup
- Add TDD tests in `dotfiles/tests/test_leakage_lint.py` for `ToolSearch` and broadened `vendor_model_flag` (`--model claude-3-5-sonnet`, `--model gemini-2.5-flash`, `--model "haiku"`).
- Update `dotfiles/check-skill-layout.py` to pass all tests.
- Clean up duplicate comment line in `dotfiles/shared/skills/vtt-spell-pass/batch/AGENT_BRIEF.md:51-52`.

### Task 2: Phase 4a Batch 1 — Utility, Infra & Voice/Style Prose Skills (9 skills)
- Migrate `spark-status`, `spark-status-conform`, `cognee-quickstart`, `audio-to-vtt`, `fable-narration`, `gmassist-precheck`, `style-examples`, `voice-examples`, `voice-file`.
- Whole-dir symlinks across `claude/`, `codex/`, `antigravity/`.
- Update `skill-layout.json` and `skill-compatibility.json`; verify `./check-skill-sync.sh`.

### Task 3: Phase 4a Batch 2 — Campaign & Book-CLI Workflows (6 skills)
- Migrate `campaign-chapter-review` (Codex overlay for `agents/openai.yaml`), `campaign-recall`, `pdf-table-markdown`, `session-doc-run`, `table-book-cli`, `transcript-rebuild` (`diagnose_transcripts.py`, `strip_asr_hallucinations.py`).
- Update `skill-layout.json` and `skill-compatibility.json`; verify `./check-skill-sync.sh`.

### Task 4: Phase 4b Batch 1 — No-Recording Summary & Corpus Gap Skills (3 skills)
- Migrate `chapter-enhance` (`verify_enhanced.py`, `enhance_spec.md`, `tests/`), `chapter-summarise` (`verify_summaries.py`, `summary_spec.md`, `tests/`), `corpus-gaps` (`scan_gaps.py`).
- Update `skill-layout.json` and `skill-compatibility.json`; verify `./check-skill-sync.sh` and `pytest` across all 4 trees.

### Task 5: Phase 4b Batch 2 — Registry, Entity & Module Scripted Skills (5 skills)
- Migrate `ensemble-alias-review`, `ensemble-type-merge` (`apply_type_merge.py`, `find_type_duplicates.py`), `entity-triage` (`triage_queue.py`, `tests/`), `module-inventory` (`merge_candidates.py`, `raw_candidates.py`), `registry-cleanup` (`audit_aliases.py`, `strip_aliases.py`).
- Update `skill-layout.json` and `skill-compatibility.json`; verify `./check-skill-sync.sh` and `entity-triage/tests/` across all 4 trees.

### Task 6: Phase 4b Batch 3 — Drive & Scrub Workflows (3 skills)
- Migrate `drive-consolidate`, `drive-consolidate-links`, `scrub` (5 `.py` scripts).
- Update `skill-layout.json` and `skill-compatibility.json`; verify `./check-skill-sync.sh`.

### Task 7: Docs, Complete Phase 4 Verification Suite & Fresh `pro` Code Review
- Update `dotfiles/CLAUDE.md` and mark `dotfiles/CLAUDE_CODEX_CONVERGENCE.md` superseded.
- Run full verification suite (`check-skill-sync.sh`, `pytest dotfiles/tests/`, link tests, all 10 shared skill pytest suites, isolated `CODEX_HOME` `./codex-links.sh --apply` checking all 45 shared skills + 10 Codex `agents/openai.yaml` overlays + `port-review.md` + `summary_input_dir.py`).
- Run fresh `pro` code reviewer on the full Phase 4 diff + ONE TDD fix pass before presenting uncommitted working tree to user.
