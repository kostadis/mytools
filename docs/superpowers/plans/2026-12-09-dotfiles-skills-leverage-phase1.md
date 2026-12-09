# Dotfiles Cross-Harness Skill Leverage — Phase 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the cross-harness shared-skill foundation (global Harness Runtime Mapping, updated `codex-links.sh`, `check-skill-layout.py` shared-`SKILL.md` + leakage linter, CI pytest gate, and `test_review_edits.py` deduplication) and prove both symlink shapes with two pilot skills (`no-mech` and `review-pages`).

**Architecture:** Canonical portable skills live once under `dotfiles/shared/skills/<name>/` (including `SKILL.md` with portable `name`/`description` frontmatter) and are symlinked into `dotfiles/{claude,codex,antigravity}/skills/`. Harness-specific tool names, skill-root paths, invocation prefixes, and model-tier policies live once per harness in a `## Harness Runtime Mapping` section inside `claude/CLAUDE.md`, `codex/AGENTS.md`, and `antigravity/AGENTS.md`, enforced by a deterministic leakage linter in `dotfiles/check-skill-layout.py`.

**Tech Stack:** Python 3 (stdlib + `pytest`), Bash (`codex-links.sh`, `check-skill-sync.sh`), GitHub Actions (`.github/workflows/skill-sync.yml`), Markdown + YAML frontmatter.

**Spec:** `docs/superpowers/specs/2026-12-08-dotfiles-skills-leverage-design.md`

> **Scope note:** This plan implements **Phase 1 (Foundation + 2-Skill Pilot)** of the spec as an independently mergeable milestone. Phases 2–4 (remaining 9 high-similarity skills, 8 diverged skills requiring GM conflict rulings, and 26 `candidate` skills) will get their own follow-up plans once Phase 1 lands and is verified.

## Global Constraints

- **Worktree & Branch + PR workflow:** Work in `/home/kostadis/src/worktrees/mytools-skills-leverage` on branch `dotfiles/skills-leverage`. Leave all changes uncommitted in the working tree for user review; commit only after the user explicitly confirms the result.
- **Scope:** Claude (`dotfiles/claude/`), Codex (`dotfiles/codex/`), Antigravity (`dotfiles/antigravity/`), and shared (`dotfiles/shared/`). `dotfiles/hermes/` is strictly out of scope — do not touch or validate it.
- **No build/templating step:** Live symlinks only; never generate `SKILL.md` files from templates.
- **Portable frontmatter on shared skills:** `dotfiles/shared/skills/*/SKILL.md` may contain ONLY `name` and `description` top-level YAML frontmatter keys.
- **Batch-review transport:** Existing `_shared/review-artifact` callers standardize on `--save local` + `serve_review.py` (never claude.ai `--save artifact` in skill prose); keep `--save artifact` working in `_shared/review-artifact/build_review.py` so existing unit tests stay green.
- **Model-tier guardrails:** Concrete per-harness model tiers and the hard "never small/lite tier for session summaries" ban live in each harness's `## Harness Runtime Mapping` (`claude/CLAUDE.md`, `codex/AGENTS.md`, `antigravity/AGENTS.md`), never hardcoded inside shared skill prose.
- **Do not overwrite real user files:** `codex-links.sh --apply` must refuse to overwrite any existing real file or directory (including `~/.codex/AGENTS.md`) and exit non-zero on refusal.

## Review Focus

1. **Whole-directory symlink skills and broken symlinks in `dotfiles/codex/skills/`:** `codex-links.sh` must link directory symlinks (like `codex/skills/no-mech -> ../../shared/skills/no-mech`) into `~/.codex/skills/<name>`, ignore broken symlinks or non-directory entries without crashing, and never overwrite a real directory in `~/.codex/skills/` (pinned in Task 2).
2. **Pre-existing real `~/.codex/AGENTS.md`:** `codex-links.sh --apply` must refuse to overwrite an existing real `~/.codex/AGENTS.md`, preserve its exact bytes, and exit 1 until the user merges/removes it; when missing or wrong symlink, `--apply` links it to `dotfiles/codex/AGENTS.md` (pinned in Task 2).
3. **Both shared-skill symlink shapes & manifest consistency:** `check-skill-layout.py` must accept whole-dir symlinks (`no-mech`) AND real directories containing per-entry symlinks plus `codex_only` overlays (`review-pages` with `agents/openai.yaml`), while rejecting copied `SKILL.md`, wrong targets, `shared`-classified skills missing `shared/skills/<name>/SKILL.md`, or `shared`-classified skills left in `intentional_adapters.paired` (pinned in Task 3).
4. **Leakage linter precision (catching leaks without false positives or stale allowlists):** `check-skill-layout.py` must flag hardcoded harness paths, vendor tool names, disallowed YAML frontmatter keys, port boilerplate, hardcoded `--model <vendor>`, and `--save artifact` / `claude.ai Artifact` in `shared/skills/**/*.md`, while honoring `leakage_allowlist` (requiring a non-empty `reason`, failing on stale paths) and NOT flagging conditional `--codex-reasoning-effort` guidance or `review-artifact` directory names (pinned in Task 3).
5. **Relocated `dialogue-edit/tests/test_review_edits.py` path resolution:** Running `pytest` on `test_review_edits.py` from `shared/skills/dialogue-edit/tests/` and through each harness symlink (`claude/`, `codex/`, `antigravity/`) must resolve both `scripts/review_edits.py` and `../_shared/review-artifact/build_review.py` and pass all 15 tests (pinned in Task 4).

---

## File Structure

| Path | Responsibility | Task |
|---|---|---|
| `dotfiles/claude/CLAUDE.md` | Add `## Harness Runtime Mapping` (Claude tools, `~/.claude/skills`, Opus/Sonnet/Haiku tiers + no-Haiku summary ban) | Task 1 |
| `dotfiles/antigravity/AGENTS.md` | Add `## Harness Runtime Mapping` (Antigravity tools, `~/.gemini/config/skills`, `pro`/`inherit`/`flash`/`flash_lite` tiers + summary ban) | Task 1 |
| `dotfiles/codex/AGENTS.md` | Create minimal safe core (existing Spark rule + `## Harness Runtime Mapping` with Astra/`gpt-6.2-astra` + `LLM Pipeline Design Rule` + `An Unanswered Question Is Not a Decision`) | Task 1 |
| `dotfiles/codex-links.sh` | Support directory-symlink skills (`-type d -o -type l` resolving to dirs) and safe `~/.codex/AGENTS.md` linking | Task 2 |
| `dotfiles/tests/test-codex-links.sh` | Test directory-symlink skills, broken-symlink resilience, and `AGENTS.md` missing/wrong/real handling | Task 2 |
| `dotfiles/check-skill-layout.py` | Support `shared` status, canonical `shared/skills/<name>/SKILL.md` linking, and harness-leakage linter + `leakage_allowlist` validation | Task 3 |
| `dotfiles/skill-layout.json` | Add explicit `leakage_allowlist` for the 5 pre-existing `shared/skills/` files; remove migrated items in Tasks 4–6 | Tasks 3–6 |
| `dotfiles/tests/test_leakage_lint.py` | Unit tests for shared `SKILL.md` layout validation, `shared` status, leakage rules, allowlist validation, and non-false-positives | Task 3 |
| `.github/workflows/skill-sync.yml` | Add `python3 -m pytest dotfiles/tests -q` step | Task 3 |
| `dotfiles/shared/skills/dialogue-edit/tests/test_review_edits.py` | Canonical test suite standardized on `--save local`; symlinked from all 3 harnesses | Task 4 |
| `dotfiles/shared/skills/no-mech/SKILL.md` | Pilot 1: canonical harness-neutral `no-mech` skill (whole-dir symlink across all 3 harnesses) | Task 5 |
| `dotfiles/shared/skills/review-pages/SKILL.md` | Pilot 2: canonical harness-neutral `review-pages` skill (whole-dir on Claude/Antigravity, real dir + per-entry symlinks + `agents/openai.yaml` on Codex) | Task 6 |
| `dotfiles/skill-compatibility.json` | Update `no-mech` and `review-pages` status to `"shared"` | Tasks 5–6 |
| `dotfiles/CLAUDE.md` | Document `codex/AGENTS.md`, `Harness Runtime Mapping`, and canonical shared `SKILL.md` layout | Task 6 |

---

### Task 1: Add Global `## Harness Runtime Mapping` and Create `dotfiles/codex/AGENTS.md`

**Files:**
- Modify: `dotfiles/claude/CLAUDE.md`
- Modify: `dotfiles/antigravity/AGENTS.md`
- Create: `dotfiles/codex/AGENTS.md`

**Interfaces:**
- Produces: Stable section heading `## Harness Runtime Mapping` in all three harness global files defining `SKILL_ROOT`, user-question routing, batch-review transport, file edits, progress tracking, subagents, skill invocation prefix, model-tier table (`frontier / writer / adjudication`, `standard / synthesis`, `fast / mechanical`), hard summary-writer ban, and backend/model discipline (exact mapping values from Spec §5.1).

- [ ] **Step 1: Add `## Harness Runtime Mapping` to `dotfiles/claude/CLAUDE.md`**

Append a concise `## Harness Runtime Mapping` section before `@RTK.md` (keeping existing sections untouched) containing the exact Claude column from Spec §5.1:
- `SKILL_ROOT`: `~/.claude/skills`
- Ask the GM (≤3 items): `AskUserQuestion` (or chat for free-form)
- Batch review (>3 items): `_shared/review-artifact` callers use `build_review.py --save local` + `serve_review.py` (never claude.ai `--save artifact` for batch review); paginated/scored callers use `review-pages` (dual Tailscale + LAN)
- File edits: `Edit` / `Write`
- Progress tracking: `TaskCreate` / `TaskUpdate`
- Subagents: `Agent` (`subagent_type`, explicit `model`; never `fork` for isolated chapter runs)
- Skill invocation: `/<skill-name>`
- Model tiers: **frontier / writer / adjudication** = `opus` (`claude-code`); **standard / synthesis** = `sonnet`; **fast / mechanical** = `haiku`
- **Hard summary-writer ban:** Never use `haiku` (or any small/lite tier) to draft, rewrite, expand, or delegate a session summary, including via CLI default, batch worker, or fallback.
- Model/backend discipline: Never silently fall back or inherit another harness's default; honor the user's explicit backend, model, and reasoning effort.

- [ ] **Step 2: Add `## Harness Runtime Mapping` to `dotfiles/antigravity/AGENTS.md`**

Add the parallel `## Harness Runtime Mapping` section (e.g., right after `## An Unanswered Question Is Not a Decision`) containing the exact Antigravity column from Spec §5.1:
- `SKILL_ROOT`: `~/.gemini/config/skills`
- Ask the GM (≤3 items): `ask_question` (or chat for free-form / yes-no)
- Batch review (>3 items): same dual-transport rule (`--save local` + `serve_review.py` for `_shared/review-artifact` callers; `review-pages` for paginated/scored callers)
- File edits: `edit_file` / `write_file`
- Progress tracking: `update_steps`
- Subagents: `invoke_subagent` with explicit role/model
- Skill invocation: `/<skill-name>`
- Model tiers: **frontier / writer / adjudication** = `pro` / active frontier session model (or user's explicit `--backend`/`--model` for CampaignGenerator CLIs); **standard / synthesis** = `inherit` / `pro`; **fast / mechanical** = `flash` / `flash_lite`
- **Hard summary-writer ban:** Never use `flash_lite`, `flash`, or any small/lite tier to draft, rewrite, expand, or delegate a session summary, including via CLI default, batch worker, or fallback.
- Model/backend discipline: same.

- [ ] **Step 3: Create `dotfiles/codex/AGENTS.md` (minimal safe core)**

Create `dotfiles/codex/AGENTS.md` containing ONLY the 4 approved sections from Spec §5.1:
1. `# Global Rules for Codex Sessions` + `## User Private AI Infrastructure` (preserving the exact Spark 1 / Spark 2 authorization text from `~/.codex/AGENTS.md`)
2. `## LLM Pipeline Design Rule` (same text as `antigravity/AGENTS.md`)
3. `## An Unanswered Question Is Not a Decision` (same text as `antigravity/AGENTS.md`)
4. `## Harness Runtime Mapping` with the exact Codex column from Spec §5.1 (`SKILL_ROOT` = `~/.codex/skills`, direct chat / `request_user_input`, same batch-review rule, `apply_patch`, `update_plan`, Codex subagent delegation with explicit model, `$<skill-name>`, **frontier / writer / adjudication** = Astra / `gpt-6.2-astra` on `codex-cli`, **standard / synthesis** = user's selected standard Codex model, **fast / mechanical** = small/fast tier, hard summary-writer ban requiring Astra / selected frontier writer, and model/backend discipline).

Do NOT include `Always Use Branch + PR Workflow`, `Shared Project Memories`, or MCP routing rules in `dotfiles/codex/AGENTS.md`.

- [ ] **Step 4: Verify all three global files and existing checks**

Run:
```bash
cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && \
  grep -n "^## Harness Runtime Mapping" claude/CLAUDE.md codex/AGENTS.md antigravity/AGENTS.md && \
  ./check-skill-sync.sh
```
Expected: All 3 files match `## Harness Runtime Mapping` and `check-skill-sync.sh` exits 0.

---

### Task 2: Update `codex-links.sh` for Directory-Symlink Skills and `AGENTS.md`

**Files:**
- Modify: `dotfiles/codex-links.sh:1-59`
- Modify: `dotfiles/tests/test-codex-links.sh:1-37`

**Interfaces:**
- Consumes: `dotfiles/codex/AGENTS.md` (Task 1), environment overrides `REPO_CODEX`, `CODEX_HOME`, `CODEX_SKILLS_HOME`.
- Produces: `dotfiles/codex-links.sh` linking both directory-based and directory-symlink skills under `$REPO/skills/*` into `$CODEX_SKILLS_HOME/<name>`, plus linking `$CODEX_HOME/AGENTS.md -> $REPO/AGENTS.md` when `$REPO/AGENTS.md` exists (while keeping `CODEX_SKILLS_HOME`-only overrides working cleanly).

- [ ] **Step 1: Add failing tests to `dotfiles/tests/test-codex-links.sh` (Review Focus #1 & #2)**

Extend `dotfiles/tests/test-codex-links.sh` so `run()` passes `CODEX_HOME=$root/codex_home` (with `live=$root/codex_home/skills`) and add assertions covering:
1. **Whole-directory symlink skill (`gamma`):** Create `$root/shared/gamma` and symlink `$repo/skills/gamma -> ../../shared/gamma`. Verify `run` reports `missing  gamma`, `run --apply` creates `$live/gamma` pointing to `$repo/skills/gamma` (verified via `readlink -f` matching `$root/shared/gamma`), and subsequent `run` exits 0.
2. **Broken symlink ignored/rejected safely (`broken`):** Create a dangling symlink `$repo/skills/dangling -> /nonexistent/target`. Verify `codex-links.sh` skips non-directory symlinks (does not create a broken link at `$live/dangling`).
3. **`AGENTS.md` missing, wrong, and real-file protection:** Create `$repo/AGENTS.md` with `"repo rules\n"`.
   - When `$root/codex_home/AGENTS.md` is missing: `run` exits 1 and outputs `missing  AGENTS.md`; `run --apply` links it and `run` exits 0.
   - When `$root/codex_home/AGENTS.md` is a wrong symlink: `run` reports `wrong    AGENTS.md`; `run --apply` repairs it.
   - When `$root/codex_home/AGENTS.md` is a real file with `"keep-live-spark\n"`: `run --apply` exits 1, prints `refusing: .*AGENTS.md is a real file or directory`, and leaves `"keep-live-spark\n"` untouched.

- [ ] **Step 2: Run `test-codex-links.sh` to confirm new tests fail**

Run: `bash /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles/tests/test-codex-links.sh`
Expected: FAIL (`missing  gamma` or `missing  AGENTS.md` not reported by current script).

- [ ] **Step 3: Update `dotfiles/codex-links.sh`**

Implement in `dotfiles/codex-links.sh`:
- Compute `CODEX_ROOT=${CODEX_HOME:-$HOME/.codex}` and `LIVE=${CODEX_SKILLS_HOME:-$CODEX_ROOT/skills}`.
- Discover skills by iterating immediate children of `$REPO/skills` matching `-type d -o -type l` and keeping only entries where `[ -d "$entry" ]` (resolving symlinks to directories while skipping broken symlinks and regular files).
- When `[ -f "$REPO/AGENTS.md" ]` (and `CODEX_SKILLS_HOME` was not set independently of `CODEX_HOME`, OR always link `$CODEX_ROOT/AGENTS.md` whenever `$REPO/AGENTS.md` exists — use `CODEX_ROOT` cleanly so both live runs and `CODEX_HOME`-overridden tests manage `AGENTS.md`): check/apply `$CODEX_ROOT/AGENTS.md -> $REPO/AGENTS.md` with the exact same `missing` / `wrong*` / `real` (refuse, never overwrite, `drift=1`) logic.

- [ ] **Step 4: Run `test-codex-links.sh` and dry-run against real repo into temp home**

Run:
```bash
bash /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles/tests/test-codex-links.sh
```
Expected: `codex-links tests passed` (exit 0).

---

### Task 3: Extend `check-skill-layout.py` for Shared `SKILL.md`, `shared` Status, Leakage Linter, and CI Pytest

**Files:**
- Modify: `dotfiles/check-skill-layout.py:1-176`
- Modify: `dotfiles/skill-layout.json:1-61`
- Create: `dotfiles/tests/test_leakage_lint.py`
- Modify: `.github/workflows/skill-sync.yml:1-25`

**Interfaces:**
- Consumes: `dotfiles/skill-layout.json` (adding optional `"leakage_allowlist": { "<rel-path>": "<reason>" }` object), `dotfiles/skill-compatibility.json` (adding valid status `"shared"`).
- Produces:
  - `check-skill-layout.py` helper functions testable via import or CLI (`--dotfiles <path>`):
    - `check_shared_links(...)`: validates every file under `shared/skills/<skill>` (including `SKILL.md` unless `<skill>/SKILL.md` is declared in `intentional_adapters`) is symlinked on `claude`, `codex`, `antigravity`.
    - `lint_shared_markdown(shared: Path, allowlist: dict[str, str]) -> list[str]`: checks all `*.md` under `shared/skills/` against the 6 leakage rules from Spec §5.4 and validates `leakage_allowlist` entries (non-empty reason string, target file exists under `shared/skills/`).
    - `skill-compatibility.json` `"shared"` status validation: requires `(shared / name / "SKILL.md").is_file()`, requires all 3 harnesses' `SKILL.md` to resolve to it via `link_level()`, and forbids `<name>/SKILL.md` from appearing in `intentional_adapters["paired"]`.

- [ ] **Step 1: Write failing tests in `dotfiles/tests/test_leakage_lint.py` (Review Focus #3 & #4)**

Create `dotfiles/tests/test_leakage_lint.py` using `tmp_path` fixtures invoking `check-skill-layout.py --dotfiles <tmp>` via `subprocess.run`, pinning:
1. `test_shared_skill_whole_dir_symlink_passes`: `shared/skills/alpha/SKILL.md` with portable `name`/`description` frontmatter, whole-dir symlinks `../../shared/skills/alpha` on all 3 sides, `skill-compatibility.json` status `"shared"` → exit 0.
2. `test_shared_skill_with_codex_overlay_passes`: `shared/skills/beta/SKILL.md` + `scripts/run.py`, whole-dir symlink on Claude/Antigravity, real dir + per-entry symlinks + `agents/openai.yaml` (`codex_only`) on Codex, status `"shared"` → exit 0.
3. `test_shared_status_rejects_copied_skill_md_and_paired_adapter`: status `"shared"` when Claude has a regular copied `SKILL.md`, or when `alpha/SKILL.md` is still listed in `intentional_adapters.paired` → exit 1 with clear error.
4. `test_leakage_linter_catches_all_six_categories`: parametrized test verifying exit 1 for each leak inside `shared/skills/alpha/SKILL.md`:
   - hardcoded harness path (`~/.claude/skills/foo`, `~/.codex/skills/foo`, `~/.gemini/config/skills/foo`, `/home/kroussos/x`)
   - vendor tool name (`AskUserQuestion`, `apply_patch`, `ask_question`, `TaskCreate`, `update_steps`, `invoke_subagent`)
   - disallowed frontmatter key (`tools: Read, Bash` or `metadata:\n  short-description: x` or `argument-hint: foo`)
   - port boilerplate (`## Codex Compatibility`, `This is the Antigravity port`)
   - hardcoded vendor model flag (`--model haiku`, `--model gpt-5.6-sol`, `--model Opus`)
   - raw Artifact batch-review instruction (`--save artifact`, `claude.ai Artifact`)
5. `test_leakage_linter_allows_valid_neutral_prose`: verifies exit 0 when `shared/skills/alpha/SKILL.md` mentions conditional `--codex-reasoning-effort`, relative `../_shared/review-artifact/CONTRACT.md`, `$SKILL_ROOT`, `SKILL_DIR`, and `frontier writer` tier wording.
6. `test_leakage_allowlist_honored_and_validates_entries`: verifies a leaking file listed in `leakage_allowlist` with a non-empty reason passes, while an empty reason OR a stale path to a nonexistent file fails with exit 1.

- [ ] **Step 2: Run `pytest dotfiles/tests/test_leakage_lint.py` to verify tests fail**

Run: `cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && python3 -m pytest tests/test_leakage_lint.py -v`
Expected: FAIL (status `"shared"` rejected as invalid and leakage linter not yet implemented).

- [ ] **Step 3: Implement shared `SKILL.md`, `shared` status, and leakage linter in `dotfiles/check-skill-layout.py`**

Update `dotfiles/check-skill-layout.py`:
- Accept `"shared"` in `valid_statuses = {"shared", "ported", "claude-only", "candidate"}`.
- When validating `shared_skills` files: skip `rel` on a side ONLY if `rel.as_posix()` is declared as an adapter for that side (so transitional skills can still keep an intentional adapter if needed, while canonical `shared/skills/<name>/SKILL.md` is enforced linked on all 3 sides once removed from `intentional_adapters`).
- For `status == "shared"` in `skill-compatibility.json`:
  - Assert `name` is in `declared` (`shared_skills`) and `(shared / name / "SKILL.md").is_file()`.
  - Assert `f"{name}/SKILL.md"` is NOT in `paired`.
  - Assert all 3 harnesses' `SKILL.md` exist and resolve via `link_level()` to `(shared / name / "SKILL.md").resolve()`.
- Also treat `status == "shared"` as valid for Codex/Antigravity having `<name>/SKILL.md` (fixing lines 148–159 which previously assumed only `status == "ported"` has Codex/Antigravity `SKILL.md`!).
- Implement `lint_shared_markdown(shared: Path, allowlist: dict[str, str]) -> list[str]` checking:
  - Every `allowlist` key resolves to an existing file under `shared` and has a non-empty string reason.
  - Every non-allowlisted `*.md` under `shared` against the 5 body regexes (harness path, vendor tool name, port boilerplate, `--model <vendor>`, `--save artifact` / `claude.ai Artifact`) AND for top-level `<skill>/SKILL.md` parses YAML frontmatter top-level keys and rejects any key outside `{"name", "description"}`.

- [ ] **Step 4: Add initial `leakage_allowlist` to `dotfiles/skill-layout.json` and update `.github/workflows/skill-sync.yml`**

Add `"leakage_allowlist"` to `dotfiles/skill-layout.json` with the exact 5 pre-existing files discovered by repo audit, each with its concrete reason:
- `"_shared/batch-chapters/BATCH.md"`: `"Legacy harness path and AskUserQuestion references; cleaned up in Phase 2 (batch-chapters)."`
- `"_shared/review-artifact/AUDIO.md"`: `"Legacy ~/.codex/skills path example; cleaned up in Phase 2."`
- `"_shared/review-artifact/CONTRACT.md"`: `"Documents legacy --save artifact CLI flag and harness transport history."`
- `"grounding-refresh/references/review-and-apply.md"`: `"Legacy ~/.claude/skills path and --html saved.html asserted by test_review_fixes.py::DocTests; updated together in Phase 3 (grounding-refresh)."`
- `"vtt-spell-pass/batch/AGENT_BRIEF.md"`: `"Legacy ~/.claude/skills and ~/.codex/skills paths; cleaned up in Phase 2 (vtt-spell-pass)."`

Update `.github/workflows/skill-sync.yml` to add a step:
```yaml
      - name: Run dotfiles unit tests
        run: python3 -m pytest dotfiles/tests -q
```

- [ ] **Step 5: Run full validator and test suite**

Run:
```bash
cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && \
  ./check-skill-sync.sh && \
  python3 -m pytest tests/ -v
```
Expected: `skill layout valid (...)` and all tests in `tests/test_layout_dir_links.py` and `tests/test_leakage_lint.py` PASS.

---

### Task 4: Deduplicate `dialogue-edit/tests/test_review_edits.py` into `shared/skills/`

**Files:**
- Create: `dotfiles/shared/skills/dialogue-edit/tests/test_review_edits.py` (copied from `codex/skills/dialogue-edit/tests/test_review_edits.py`, which uses `--save local`)
- Replace with symlinks: `dotfiles/{claude,codex,antigravity}/skills/dialogue-edit/tests` → `../../../shared/skills/dialogue-edit/tests`
- Modify: `dotfiles/skill-layout.json` (remove `"dialogue-edit/tests/test_review_edits.py"` from `intentional_adapters.paired`)

**Interfaces:**
- Consumes: `check-skill-layout.py` directory-link validation.
- Produces: Single canonical `dialogue-edit/tests/test_review_edits.py` standardized on `--save local`, symlinked across all 3 harnesses.

- [ ] **Step 1: Move `test_review_edits.py` to `dotfiles/shared/skills/dialogue-edit/tests/` and replace the 3 copies with relative symlinks**

Copy `dotfiles/codex/skills/dialogue-edit/tests/test_review_edits.py` (which uses `--save local` on line 208) to `dotfiles/shared/skills/dialogue-edit/tests/test_review_edits.py`. Remove `dotfiles/{claude,codex,antigravity}/skills/dialogue-edit/tests` directories (including any `__pycache__`) and create relative symlinks `../../../shared/skills/dialogue-edit/tests` at each of those three paths.

- [ ] **Step 2: Remove `"dialogue-edit/tests/test_review_edits.py"` from `dotfiles/skill-layout.json`**

Remove `"dialogue-edit/tests/test_review_edits.py"` from `intentional_adapters.paired` in `dotfiles/skill-layout.json`.

- [ ] **Step 3: Run `test_review_edits.py` via `shared/` and all 3 harness paths plus `check-skill-sync.sh` (Review Focus #5)**

Run:
```bash
cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && \
  python3 -m pytest shared/skills/dialogue-edit/tests/test_review_edits.py -q && \
  python3 -m pytest claude/skills/dialogue-edit/tests/test_review_edits.py -q && \
  python3 -m pytest codex/skills/dialogue-edit/tests/test_review_edits.py -q && \
  python3 -m pytest antigravity/skills/dialogue-edit/tests/test_review_edits.py -q && \
  ./check-skill-sync.sh
```
Expected: 15 passed on all 4 invocations and `check-skill-sync.sh` exits 0.

---

### Task 5: Pilot 1 — Migrate `no-mech` to Canonical `shared/skills/no-mech/` (Whole-Dir Symlink)

**Files:**
- Create: `dotfiles/shared/skills/no-mech/SKILL.md`
- Replace directories with symlinks: `dotfiles/{claude,codex,antigravity}/skills/no-mech` → `../../shared/skills/no-mech`
- Modify: `dotfiles/skill-layout.json` (remove `"no-mech/SKILL.md"` from `intentional_adapters.paired`)
- Modify: `dotfiles/skill-compatibility.json` (update `no-mech` status to `"shared"`)

**Interfaces:**
- Consumes: `## Harness Runtime Mapping` (Task 1), `codex-links.sh` directory-symlink support (Task 2), `check-skill-layout.py` `"shared"` status + leakage linter (Task 3).
- Produces: First end-to-end whole-dir symlinked canonical skill across Claude, Codex, and Antigravity.

- [ ] **Step 1: Author canonical `dotfiles/shared/skills/no-mech/SKILL.md`**

Start from `dotfiles/claude/skills/no-mech/SKILL.md` (which has the newer `.mneme/` campaign-root discovery, `corpus_files.py party` resolution, explicit re-narration confirmation gate, and non-hardcoded backend flags) and merge in the universal invariants from `codex/skills/no-mech/SKILL.md` ("present one scene at a time and wait for the GM's ruling before applying", "prefer the bundled deterministic applier", "an approved cut authorizes only the stated derived-layer edit"). Neutralize all harness couplings:
- Frontmatter: ONLY `name: no-mech` and `description:` (no `tools:`, no `metadata:`).
- Remove `## Codex Compatibility` / `## Antigravity Compatibility` and port notices.
- Replace `~/.claude/skills/no-mech/` and `~/.claude/skills/_shared/...` with `SKILL_DIR` (`$SKILL_ROOT/no-mech`) and `$SKILL_ROOT/_shared/corpus/corpus_files.py` (noting `SKILL_ROOT` comes from the harness's global Harness Runtime Mapping).
- Replace `/voice-smooth` and `/scrub` with neutral `` `voice-smooth` `` and `` `scrub` `` references (or note skill names without hardcoding a single sigil).
- Replace `AskUserQuestion` with neutral capability phrasing ("ask the GM, one scene at a time") and replace the hardcoded `--backend codex-cli --model gpt-5.6-sol` example with `<authorized-backend>` / `<authorized-model>` (keeping the conditional `--codex-reasoning-effort` note and `MAX_THINKING_TOKENS=0` note for `claude-code` as backend-conditional technical guidance, not a hardcoded model flag).

- [ ] **Step 2: Replace `no-mech` in all 3 harnesses with whole-directory symlinks and update manifests**

Remove `dotfiles/{claude,codex,antigravity}/skills/no-mech` directories (their `apply_cut.py` and `scan_quotes.py` are already symlinks into `shared/skills/no-mech/`) and create:
```bash
ln -s ../../shared/skills/no-mech dotfiles/claude/skills/no-mech
ln -s ../../shared/skills/no-mech dotfiles/codex/skills/no-mech
ln -s ../../shared/skills/no-mech dotfiles/antigravity/skills/no-mech
```
Update `dotfiles/skill-layout.json` (remove `"no-mech/SKILL.md"` from `intentional_adapters.paired`) and `dotfiles/skill-compatibility.json` (`"no-mech"` → `"status": "shared"`, updated `"reason"`).

- [ ] **Step 3: Verify layout, leakage linter, and `codex-links.sh` discovery on the real tree**

Run:
```bash
cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && \
  ./check-skill-sync.sh && \
  python3 -m pytest tests/ -q && \
  tmp=$(mktemp -d) && CODEX_HOME="$tmp" ./codex-links.sh --apply && test -L "$tmp/skills/no-mech" && test -f "$tmp/skills/no-mech/SKILL.md" && rm -rf "$tmp"
```
Expected: `check-skill-sync.sh` valid with zero leakage errors, pytest passes, and `codex-links.sh --apply` links `no-mech` cleanly into `$tmp/skills/no-mech`.

---

### Task 6: Pilot 2 — Migrate `review-pages` to Canonical `shared/skills/review-pages/` (Overlay Shape) and Update Docs

**Files:**
- Create: `dotfiles/shared/skills/review-pages/SKILL.md`
- Replace directories with symlinks: `dotfiles/{claude,antigravity}/skills/review-pages` → `../../shared/skills/review-pages`
- Modify: `dotfiles/codex/skills/review-pages/SKILL.md` (replace regular file with symlink `../../../shared/skills/review-pages/SKILL.md`, preserving `agents/openai.yaml` and existing symlinks)
- Modify: `dotfiles/skill-layout.json` (remove `"review-pages/SKILL.md"` from `intentional_adapters.paired`; keep `"review-pages/agents/openai.yaml"` in `codex_only`)
- Modify: `dotfiles/skill-compatibility.json` (update `review-pages` status to `"shared"`)
- Modify: `dotfiles/CLAUDE.md` (document `codex/AGENTS.md`, `Harness Runtime Mapping`, and canonical `shared/skills/<name>/SKILL.md` layout)

**Interfaces:**
- Consumes: `check-skill-layout.py` overlay support (Task 3).
- Produces: Proven second symlink shape (whole-dir on Claude/Antigravity, real dir + per-entry symlinks + `agents/openai.yaml` on Codex) and updated repo documentation.

- [ ] **Step 1: Author canonical `dotfiles/shared/skills/review-pages/SKILL.md`**

Start from `dotfiles/claude/skills/review-pages/SKILL.md` and neutralize the 3 harness-specific lines (diffs across Claude/Codex/Antigravity are only `/tailscale-publish` vs `$tailscale-publish`, `/review-pages` vs `$review-pages`, and Antigravity's `(normally ~/.gemini/config/skills/review-pages)` parenthetical):
- Frontmatter: ONLY `name: review-pages` and neutral `description:` (no sigil).
- Line 25: `Resolve SKILL_DIR to this skill's installed directory ($SKILL_ROOT/review-pages).`
- Line 43: `Otherwise follow the tailscale-publish skill and [the durable serving guidance](../_shared/review-artifact/SERVING.md)...`
- Line 91: `Other skills can delegate with: "Use the review-pages skill for this review's presentation, hosting, and read-back; retain this skill's findings, scope, and apply procedure."`

- [ ] **Step 2: Wire symlinks across all 3 harnesses and update manifests**

- Replace `dotfiles/claude/skills/review-pages` and `dotfiles/antigravity/skills/review-pages` with whole-dir symlinks `../../shared/skills/review-pages`.
- In `dotfiles/codex/skills/review-pages/`, keep the real directory (it holds `agents/openai.yaml`), replace `SKILL.md` with symlink `../../../shared/skills/review-pages/SKILL.md`, and replace the `assets`, `references`, `scripts`, and `tests` subdirs with directory symlinks `../../../shared/skills/review-pages/<subdir>` so future shared additions flow through automatically.
- Update `dotfiles/skill-layout.json` (remove `"review-pages/SKILL.md"` from `intentional_adapters.paired`) and `dotfiles/skill-compatibility.json` (`"review-pages"` → `"status": "shared"`, updated `"reason"`).

- [ ] **Step 3: Update `dotfiles/CLAUDE.md` for the Phase 1 foundation**

Update the overview and Codex link sections in `dotfiles/CLAUDE.md` to document:
- Canonical harness-neutral `SKILL.md` files under `shared/skills/<name>/` (piloted by `no-mech` and `review-pages`), paired with `## Harness Runtime Mapping` in `claude/CLAUDE.md`, `codex/AGENTS.md`, and `antigravity/AGENTS.md`.
- `codex-links.sh` now managing both per-skill links (including directory-symlink skills) and `~/.codex/AGENTS.md`.
- `check-skill-sync.sh` now enforcing the harness-leakage linter on `shared/skills/`.

- [ ] **Step 4: Run complete Phase 1 verification suite**

Run:
```bash
cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && \
  ./check-skill-sync.sh && \
  python3 -m pytest tests/ -v && \
  bash tests/test-codex-links.sh && \
  bash tests/test-antigravity-links.sh && \
  python3 -m pytest shared/skills/dialogue-edit/tests/ -q && \
  python3 -m pytest shared/skills/review-pages/tests/ -q && \
  python3 -m pytest shared/skills/_shared/review-artifact/tests/ -q && \
  git status -sb
```
Expected: Every test suite and link check exits 0; `git status -sb` shows clean, expected Phase 1 working-tree changes ready for user review before committing.
