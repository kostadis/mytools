# Dotfiles Cross-Harness Skill Leverage — Phase 2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Harden the Phase 1 leakage linter (closing Phase 1's two deferred minors + clean-allowlist staleness enforcement) and migrate all 9 high-similarity paired skills (`remove-recap`, `tailscale-publish`, `campaign-prep`, `dialogue-edit`, `speaker-attribution-text`, `enhance-summary`, `summary-native-npc-delta`, `batch-chapters`, and `vtt-spell-pass`) plus 3 legacy allowlisted references into canonical `dotfiles/shared/skills/`.

**Architecture:** Builds directly on Phase 1 (`be08bc1`): every migrated skill gets one harness-neutral `SKILL.md` (and any previously paired references) under `dotfiles/shared/skills/<name>/` using portable `name`/`description` frontmatter, `$SKILL_ROOT`/`SKILL_DIR`, capability verbs, and role-based model tiers backed by each harness's `## Harness Runtime Mapping`. Harnesses without overlay files symlink the whole skill directory (`../../shared/skills/<name>`); Codex skills with `agents/openai.yaml` keep a real directory with relative symlinks for all shared entries.

**Tech Stack:** Python 3 (`pytest`, stdlib), Bash (`check-skill-sync.sh`, `codex-links.sh`), Markdown + YAML frontmatter.

**Spec:** `docs/superpowers/specs/2026-12-08-dotfiles-skills-leverage-design.md` (Phase 2)

## Global Constraints

- **Worktree & Branch + PR workflow:** Work in `/home/kostadis/src/worktrees/mytools-skills-leverage` on branch `dotfiles/skills-leverage`. Leave all Phase 2 changes uncommitted in the working tree for user review; commit only after the user explicitly confirms the result.
- **Scope:** Claude (`dotfiles/claude/`), Codex (`dotfiles/codex/`), Antigravity (`dotfiles/antigravity/`), and shared (`dotfiles/shared/`). `dotfiles/hermes/` is strictly out of scope.
- **No silent loss of field lessons or safety gates:** Before replacing any paired `SKILL.md` (especially `vtt-spell-pass`, `dialogue-edit`, `enhance-summary`, `speaker-attribution-text`, `campaign-prep`, and `batch-chapters`), read the full Claude vs Codex diff so every unique guardrail, `.mneme/` corpus lookup, or safety rule from either side is preserved. If an irreconcilable behavioral conflict surfaces on any skill, stop and ask the GM rather than guessing.
- **Batch-review transport:** Existing `_shared/review-artifact` callers standardize on `--save local` + `serve_review.py` (retiring claude.ai `--save artifact` / `artifact-changed` instructions); do not rewrite Python helpers onto `review-pages`.
- **Portable frontmatter:** All canonical `dotfiles/shared/skills/*/SKILL.md` files must declare BOTH `name` and `description` and NO other top-level YAML keys.
- **Model-tier guardrails:** Reference the global `## Harness Runtime Mapping` tiers (`frontier writer`, `adjudication/consistency`, `standard/synthesis`, `fast/mechanical`) and preserve the hard summary-writer ban in `batch-chapters` without hardcoding vendor model flags (`--model opus`, `--model gpt-5.6-sol`, `--model gpt-6.2-astra`, `--model haiku`).

## Review Focus

1. **Broadened leakage linter catches Phase 2–4 patterns without false positives:** `check-skill-layout.py` must catch `--model gpt-6.2-astra`, `--model claude-sonnet-5-5`, `--model=haiku`, `--model flash_lite`, `--save=artifact`, `Claude Artifact`, `` `Artifact` tool ``, and `artifact-changed`, while still passing conditional `--codex-reasoning-effort`, `../_shared/review-artifact/...`, and `<authorized-model>` placeholders (pinned in Task 1).
2. **Allowlist & frontmatter hardening:** `lint_shared_markdown` must require both `name` and `description` in `shared/skills/*/SKILL.md`, reject empty-reason entries without suppressing their leakage errors, reject path-traversal allowlist entries (`../`), reject `CLEAN` allowlist entries whose files no longer contain any leaks, and lint nested `references/*.md` files without requiring frontmatter on them (pinned in Task 1).
3. **`batch-chapters` top-level promotion on Codex and `_shared/batch-chapters` symlink parity:** Removing `codex/skills/_shared/batch-chapters/SKILL.md` and promoting `batch-chapters` to top-level `codex/skills/batch-chapters -> ../../shared/skills/batch-chapters` must keep `codex-links.sh --apply` linking `batch-chapters` AND `_shared` cleanly, and `_shared/batch-chapters/tests/` passing (pinned in Task 5).
4. **Codex `agents/openai.yaml` overlays preserved on all 5 overlay skills in Phase 2:** `tailscale-publish`, `campaign-prep`, `dialogue-edit`, `speaker-attribution-text`, and `summary-native-npc-delta` must keep their `codex/skills/<name>/agents/openai.yaml` overlays intact and listed in `skill-layout.json` `codex_only`, while symlinking `SKILL.md` and all shared subdirs (`scripts`, `references`, `tests`) into `shared/skills/<name>/` (pinned across Tasks 2–4 and verified by `check-skill-sync.sh` + temp-home `codex-links.sh --apply` in Task 6).
5. **`vtt-spell-pass` (~1,515 lines) and bundled Python test suite intact after whole-dir symlink migration:** Moving `vtt-spell-pass/SKILL.md` to `shared/skills/vtt-spell-pass/SKILL.md`, cleaning `vtt-spell-pass/batch/AGENT_BRIEF.md`, and symlinking all 3 harnesses must pass `shared/skills/vtt-spell-pass/tests/`, pass the broadened leakage linter with zero errors, and leave only the 2 remaining planned allowlist entries (`CONTRACT.md` and Phase 3's `grounding-refresh/references/review-and-apply.md`) in `skill-layout.json` (pinned in Task 6).

---

## File Structure

| Path | Responsibility | Task |
|---|---|---|
| `dotfiles/check-skill-layout.py` | Broaden leakage regexes; harden frontmatter (`name` + `description` required), allowlist containment/empty-reason/clean-entry checks | Task 1 |
| `dotfiles/tests/test_leakage_lint.py` | Pin Review Focus #1 and #2 (broadened regexes, frontmatter required keys, nested `references/*.md`, clean-allowlist failure, path traversal) | Task 1 |
| `dotfiles/shared/skills/_shared/review-artifact/AUDIO.md` | Replace `KIT=~/.codex/skills/...` with `KIT="$SKILL_ROOT/..."` and remove from `leakage_allowlist` | Task 1 |
| `dotfiles/shared/skills/remove-recap/SKILL.md` | Canonical `remove-recap` (whole-dir symlink on all 3 harnesses) | Task 2 |
| `dotfiles/shared/skills/tailscale-publish/SKILL.md` | Canonical `tailscale-publish` (whole-dir on Claude/Agy; overlay dir on Codex) | Task 2 |
| `dotfiles/shared/skills/campaign-prep/SKILL.md` | Canonical `campaign-prep` (new `shared/skills/campaign-prep/`; whole-dir on Claude/Agy; overlay dir on Codex) | Task 2 |
| `dotfiles/shared/skills/dialogue-edit/SKILL.md` & `references/review-and-apply.md` | Canonical `dialogue-edit` workflow & `--save local` review reference (whole-dir on Claude/Agy; overlay dir on Codex) | Task 3 |
| `dotfiles/shared/skills/speaker-attribution-text/SKILL.md` | Canonical `speaker-attribution-text` (whole-dir on Claude/Agy; overlay dir on Codex) | Task 3 |
| `dotfiles/shared/skills/enhance-summary/SKILL.md` | Canonical `enhance-summary` (new `shared/skills/enhance-summary/`; whole-dir on all 3 harnesses) | Task 4 |
| `dotfiles/shared/skills/summary-native-npc-delta/SKILL.md` | Canonical `summary-native-npc-delta` (whole-dir on Claude/Agy; overlay dir on Codex) | Task 4 |
| `dotfiles/shared/skills/batch-chapters/SKILL.md` & `_shared/batch-chapters/BATCH.md` | Canonical top-level `batch-chapters` across all 3 harnesses + neutralized `BATCH.md`; collapse `{codex,antigravity}/skills/_shared/batch-chapters` to dir symlinks | Task 5 |
| `dotfiles/shared/skills/vtt-spell-pass/SKILL.md` & `batch/AGENT_BRIEF.md` | Canonical `vtt-spell-pass` (~1,515L deduplicated 3× → 1×) + neutralized `AGENT_BRIEF.md` (whole-dir on all 3 harnesses) | Task 6 |
| `dotfiles/skill-layout.json`, `dotfiles/skill-compatibility.json`, `dotfiles/CLAUDE.md` | Update `shared_skills`, `intentional_adapters`, `leakage_allowlist`, `status: "shared"`, and Phase 2 docs | Tasks 1–6 |

---

### Task 1: Harden `check-skill-layout.py` Leakage Linter and Clean `AUDIO.md`

**Files:**
- Modify: `dotfiles/tests/test_leakage_lint.py`
- Modify: `dotfiles/check-skill-layout.py:12-125`
- Modify: `dotfiles/shared/skills/_shared/review-artifact/AUDIO.md:38-45`
- Modify: `dotfiles/skill-layout.json` (remove `"_shared/review-artifact/AUDIO.md"` from `leakage_allowlist`)

**Interfaces:**
- Produces: Hardened `lint_shared_markdown(shared: Path, allowlist: object) -> list[str]` used by all subsequent Phase 2–4 tasks to guarantee zero harness leakage and zero stale allowlist entries.

- [ ] **Step 1: Add failing tests to `dotfiles/tests/test_leakage_lint.py` (Review Focus #1 & #2)**

Add tests asserting exit 1 for:
1. Broadened leakage patterns: `--model gpt-6.2-astra`, `--model claude-sonnet-5-5`, `--model=haiku`, `--model flash_lite`, `--save=artifact`, `Claude Artifact`, `` `Artifact` tool ``, `artifact-changed`.
2. Missing required frontmatter keys on `shared/skills/alpha/SKILL.md` (`---\nname: alpha\n---\n` missing `description`, and `---\n---\n` empty).
3. Nested `shared/skills/alpha/references/guide.md`: passes with no YAML frontmatter and neutral body; fails with `LEAKAGE` when it contains `~/.claude/skills/alpha` or `AskUserQuestion`.
4. Allowlist hardening:
   - Empty reason in `leakage_allowlist` fails with BOTH `INVALID leakage_allowlist` AND the underlying `LEAKAGE` diagnostic (not suppressed).
   - Path traversal entry (`"../outside.md"`) fails as outside `shared/skills`.
   - Clean allowlisted file (`alpha/SKILL.md` has zero leaks yet is listed in `leakage_allowlist`) fails with `CLEAN leakage_allowlist entry`.

- [ ] **Step 2: Run `pytest dotfiles/tests/test_leakage_lint.py -q` to verify RED**

Run: `cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && python3 -m pytest tests/test_leakage_lint.py -q`
Expected: FAIL on all new test cases.

- [ ] **Step 3: Implement linter hardening in `dotfiles/check-skill-layout.py` and neutralize `AUDIO.md`**

In `dotfiles/check-skill-layout.py`:
- Broaden `vendor_model_flag` to `re.compile(r"--model(?:\s+|=)(?:(?:claude-)?(?:haiku|sonnet|opus)[\w.-]*|gpt-[456][\w.-]*|flash(?:_lite)?)\b", re.I)`.
- Broaden `artifact_batch_review` to `re.compile(r"--save(?:\s+|=)artifact\b|claude(?:\.ai)?\s+Artifact\b|`Artifact`\s+tool|\bartifact-changed\b", re.I)`.
- Extract helper `lint_markdown_file(md: Path, shared: Path) -> list[str]` so `lint_shared_markdown` can check every file:
  - Require both `"name"` and `"description"` in top-level `shared/skills/<skill>/SKILL.md` frontmatter (and reject any key outside `ALLOWED_FRONTMATTER_KEYS`).
  - For each `allowlist` entry `(rel_str, reason)`:
    - Reject if `reason` is empty/whitespace (do NOT add to `valid_allowlist`).
    - Resolve `target = (shared / rel_str).resolve()` and reject if `not target.is_relative_to(shared.resolve())` or `not target.is_file()`.
    - If valid and `lint_markdown_file(target, shared)` returns zero findings, append `f"CLEAN leakage_allowlist entry (remove it — file has no leaks): {rel_str}"`.
    - Otherwise add `rel_str` to `valid_allowlist` so its known legacy leaks are suppressed.

In `dotfiles/shared/skills/_shared/review-artifact/AUDIO.md:40`:
- Replace `KIT=~/.codex/skills/_shared/review-artifact` with `KIT="$SKILL_ROOT/_shared/review-artifact"`.
- Remove `"_shared/review-artifact/AUDIO.md"` from `dotfiles/skill-layout.json` `leakage_allowlist`.

- [ ] **Step 4: Verify GREEN on full dotfiles test suite and `check-skill-sync.sh`**

Run:
```bash
cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && \
  ./check-skill-sync.sh && \
  python3 -m pytest tests/ -v
```
Expected: `skill layout valid` (0 errors) and all pytest cases PASS.

---

### Task 2: Migrate `remove-recap`, `tailscale-publish`, and `campaign-prep`

**Files:**
- Create: `dotfiles/shared/skills/remove-recap/SKILL.md`
- Create: `dotfiles/shared/skills/tailscale-publish/SKILL.md`
- Create: `dotfiles/shared/skills/campaign-prep/SKILL.md`
- Symlink:
  - `dotfiles/{claude,codex,antigravity}/skills/remove-recap` → `../../shared/skills/remove-recap`
  - `dotfiles/{claude,antigravity}/skills/tailscale-publish` → `../../shared/skills/tailscale-publish`; `codex/skills/tailscale-publish/{SKILL.md,scripts}` → `../../../shared/skills/tailscale-publish/...` (preserving `agents/openai.yaml`)
  - `dotfiles/{claude,antigravity}/skills/campaign-prep` → `../../shared/skills/campaign-prep`; `codex/skills/campaign-prep/SKILL.md` → `../../../shared/skills/campaign-prep/SKILL.md` (preserving `agents/openai.yaml`)
- Modify: `dotfiles/skill-layout.json` (add `"campaign-prep"` to `shared_skills`; remove the 3 `SKILL.md`s from `intentional_adapters.paired`)
- Modify: `dotfiles/skill-compatibility.json` (mark all 3 `"status": "shared"`)

**Interfaces:**
- Consumes: Task 1 hardened linter + `## Harness Runtime Mapping`.
- Produces: 3 canonical shared skills (1 whole-dir, 2 Codex-overlay).

- [ ] **Step 1: Diff and author canonical `remove-recap/SKILL.md`, `tailscale-publish/SKILL.md`, and `campaign-prep/SKILL.md`**

Inspect full Claude vs Codex vs Antigravity copies of each skill before writing:
- `remove-recap`: preserve `.mneme/` + `corpus_files.py`, re-narration confirmation gate, and Codex/Antigravity safety rules; neutralize paths to `$SKILL_DIR` / `$SKILL_ROOT`, remove `## Codex Compatibility` / `## Antigravity Compatibility`, use `<authorized-backend> <authorized-model>`.
- `tailscale-publish`: preserve exact dual/Tailscale serving contract, capability-file isolation, and `$SKILL_DIR/scripts/serve_page.py` invocation; neutralize browser/tool references.
- `campaign-prep`: reconcile Claude (87L) and Codex/Antigravity (45L) into one clear, complete harness-neutral grounding-doc loader preserving `.mneme/` discovery, canon-precedence notes, and zero vendor tool names.

- [ ] **Step 2: Wire symlinks and update `skill-layout.json` and `skill-compatibility.json`**

Apply the symlink shapes above, add `"campaign-prep"` to `shared_skills`, remove all 3 `SKILL.md` entries from `intentional_adapters.paired`, keep `tailscale-publish/agents/openai.yaml` and `campaign-prep/agents/openai.yaml` in `codex_only`, and set `"status": "shared"` for all 3 in `skill-compatibility.json`.

- [ ] **Step 3: Verify layout, leakage linter, and tests**

Run:
```bash
cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && \
  ./check-skill-sync.sh && \
  python3 -m pytest tests/ -q
```
Expected: `skill layout valid` (0 leakage errors) and all tests PASS.

---

### Task 3: Migrate `dialogue-edit` (`SKILL.md` + `references/review-and-apply.md`) and `speaker-attribution-text`

**Files:**
- Create: `dotfiles/shared/skills/dialogue-edit/SKILL.md`
- Create: `dotfiles/shared/skills/dialogue-edit/references/review-and-apply.md`
- Create: `dotfiles/shared/skills/speaker-attribution-text/SKILL.md`
- Symlink:
  - `dotfiles/{claude,antigravity}/skills/dialogue-edit` → `../../shared/skills/dialogue-edit`; `codex/skills/dialogue-edit/{SKILL.md,references,scripts,tests}` → `../../../shared/skills/dialogue-edit/...` (preserving `agents/openai.yaml`)
  - `dotfiles/{claude,antigravity}/skills/speaker-attribution-text` → `../../shared/skills/speaker-attribution-text`; `codex/skills/speaker-attribution-text/{SKILL.md,references,scripts}` → `../../../shared/skills/speaker-attribution-text/...` (preserving `agents/openai.yaml`)
- Modify: `dotfiles/skill-layout.json` (remove `dialogue-edit/SKILL.md`, `dialogue-edit/references/review-and-apply.md`, and `speaker-attribution-text/SKILL.md` from `intentional_adapters.paired`)
- Modify: `dotfiles/skill-compatibility.json` (mark both `"status": "shared"`)

**Interfaces:**
- Consumes: Task 1 hardened linter + Phase 1 deduplicated `dialogue-edit/tests/test_review_edits.py`.
- Produces: 2 canonical shared skills (both with Codex `agents/openai.yaml` overlays) with zero claude.ai Artifact instructions.

- [ ] **Step 1: Diff and author canonical `dialogue-edit/SKILL.md`, `dialogue-edit/references/review-and-apply.md`, and `speaker-attribution-text/SKILL.md`**

Read the full Claude and Codex files for both skills:
- `dialogue-edit`: preserve all editorial/voice-comparison rules, exact span freezing, separate-revision apply loop, and "retain any already-returned decisions"; standardize `references/review-and-apply.md` on `_shared/review-artifact/build_review.py --save local` + `serve_review.py` (retiring claude.ai `--save artifact` / `artifact-changed` per Spec §5.2).
- `speaker-attribution-text`: preserve provenance/inference rules, neighboring-session comparison, lossless new-file output, and batch-review routing (`--save local` + `serve_review.py` / `review-pages`).

- [ ] **Step 2: Wire symlinks and update `skill-layout.json` and `skill-compatibility.json`**

Apply the symlink shapes above, remove the 3 entries from `intentional_adapters.paired`, keep `agents/openai.yaml` overlays in `codex_only`, and set `"status": "shared"` for both skills.

- [ ] **Step 3: Verify layout, leakage linter, and `dialogue-edit` tests across all harnesses**

Run:
```bash
cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && \
  ./check-skill-sync.sh && \
  python3 -m pytest tests/ -q && \
  python3 -m pytest shared/skills/dialogue-edit/tests/ -q && \
  python3 -m pytest claude/skills/dialogue-edit/tests/ -q && \
  python3 -m pytest codex/skills/dialogue-edit/tests/ -q && \
  python3 -m pytest antigravity/skills/dialogue-edit/tests/ -q
```
Expected: `skill layout valid`, all dotfiles tests PASS, and `19 passed, 15 subtests passed` across all 4 `dialogue-edit` paths.

---

### Task 4: Migrate `enhance-summary` and `summary-native-npc-delta`

**Files:**
- Create: `dotfiles/shared/skills/enhance-summary/SKILL.md`
- Create: `dotfiles/shared/skills/summary-native-npc-delta/SKILL.md`
- Symlink:
  - `dotfiles/{claude,codex,antigravity}/skills/enhance-summary` → `../../shared/skills/enhance-summary`
  - `dotfiles/{claude,antigravity}/skills/summary-native-npc-delta` → `../../shared/skills/summary-native-npc-delta`; `codex/skills/summary-native-npc-delta/{SKILL.md,references}` → `../../../shared/skills/summary-native-npc-delta/...` (preserving `agents/openai.yaml`)
- Modify: `dotfiles/skill-layout.json` (add `"enhance-summary"` to `shared_skills`; remove both `SKILL.md`s from `intentional_adapters.paired`)
- Modify: `dotfiles/skill-compatibility.json` (mark both `"status": "shared"`)

**Interfaces:**
- Consumes: Task 1 hardened linter + `## Harness Runtime Mapping`.
- Produces: 2 canonical shared skills (1 whole-dir, 1 Codex-overlay).

- [ ] **Step 1: Diff and author canonical `enhance-summary/SKILL.md` and `summary-native-npc-delta/SKILL.md`**

Read the full Claude and Codex files for both skills:
- `enhance-summary`: preserve CLI-only generation (never hand-written), `sd_verify_quotes` check, overwrite guard on reviewed summaries, `.mneme/` campaign-root discovery, and explicit `<authorized-backend> <authorized-model>` selection (no hardcoded Claude/Codex defaults).
- `summary-native-npc-delta`: preserve byte-for-byte carry-forward, bounded chapter-delta evidence, `references/current-toolkit.md` relative link, native verification, GM review, and exact-draft signoff rules.

- [ ] **Step 2: Wire symlinks and update `skill-layout.json` and `skill-compatibility.json`**

Apply the symlink shapes above, update `shared_skills`, `intentional_adapters.paired`, and `skill-compatibility.json` (`"status": "shared"`).

- [ ] **Step 3: Verify layout and tests**

Run:
```bash
cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && \
  ./check-skill-sync.sh && \
  python3 -m pytest tests/ -q
```
Expected: `skill layout valid` and all tests PASS.

---

### Task 5: Migrate `batch-chapters` (Top-Level Parity) and Neutralize `_shared/batch-chapters/BATCH.md`

**Files:**
- Create: `dotfiles/shared/skills/batch-chapters/SKILL.md`
- Modify: `dotfiles/shared/skills/_shared/batch-chapters/BATCH.md:10-20` (neutralize `<skills>` and tool references)
- Symlink:
  - `dotfiles/{claude,codex,antigravity}/skills/batch-chapters` → `../../shared/skills/batch-chapters`
  - Collapse `dotfiles/{codex,antigravity}/skills/_shared/batch-chapters` → `../../../shared/skills/_shared/batch-chapters` (matching `claude/skills/_shared/batch-chapters`)
- Modify: `dotfiles/skill-layout.json` (add `"batch-chapters"` to `shared_skills`, remove `"_shared/batch-chapters/SKILL.md"` from `codex_only`, remove `"batch-chapters/SKILL.md"` from `claude_antigravity`, remove `"_shared/batch-chapters/BATCH.md"` from `leakage_allowlist`)
- Modify: `dotfiles/skill-compatibility.json` (change `batch-chapters` from `"claude-only"` to `"shared"`)

**Interfaces:**
- Consumes: Task 1 hardened linter + `## Harness Runtime Mapping` (concrete frontier writer tier & hard summary-writer ban).
- Produces: Top-level canonical `batch-chapters` skill across all 3 harnesses and clean `_shared/batch-chapters/BATCH.md` (Review Focus #3).

- [ ] **Step 1: Diff all 3 `batch-chapters/SKILL.md` copies and author canonical `shared/skills/batch-chapters/SKILL.md` + neutralize `BATCH.md`**

Read `claude/skills/batch-chapters/SKILL.md`, `codex/skills/_shared/batch-chapters/SKILL.md`, `antigravity/skills/batch-chapters/SKILL.md`, and `shared/skills/_shared/batch-chapters/BATCH.md`:
- Preserve every orchestration rule: Zoom-notes-and-GM-memory cohort routing, the **hard summary-writer guardrail** phrased via the Harness Runtime Mapping (*"Use the harness's **frontier writer** tier from the Harness Runtime Mapping or the user's explicitly selected frontier model; never use a fast/small/lite tier to draft, rewrite, expand, or delegate a session summary, including via CLI default, batch worker, or fallback"*), durable ledger/rulings outside Git worktrees, one isolated subagent per chapter (never `fork`), dual private delivery via `review-pages` when opted in, `--save local` + `serve_review.py` for `_shared/review-artifact` pages, `batch.py` plumbing via `$SKILL_ROOT/_shared/batch-chapters/batch.py`, and origin-files-only editing.
- In `shared/skills/_shared/batch-chapters/BATCH.md`: replace the `~/.claude/skills` / `~/.codex/skills` / `AskUserQuestion` paragraph with a neutral pointer to `$SKILL_ROOT` and the harness's global Harness Runtime Mapping. Check the rest of `BATCH.md` for any other leakage hits.

- [ ] **Step 2: Wire symlinks, collapse `_shared/batch-chapters`, and update manifests**

- Remove `dotfiles/{claude,antigravity}/skills/batch-chapters` and create `../../shared/skills/batch-chapters` symlinks in `claude/`, `codex/`, and `antigravity/`.
- Replace `dotfiles/{codex,antigravity}/skills/_shared/batch-chapters` directories with `../../../shared/skills/_shared/batch-chapters` symlinks.
- Update `skill-layout.json` and `skill-compatibility.json`.

- [ ] **Step 3: Verify layout, `batch-chapters` tests, and `codex-links.sh` discovery (Review Focus #3)**

Run:
```bash
cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && \
  ./check-skill-sync.sh && \
  python3 -m pytest tests/ -q && \
  python3 -m pytest shared/skills/_shared/batch-chapters/tests/ -q && \
  tmp=$(mktemp -d) && CODEX_HOME="$tmp" ./codex-links.sh --apply >/dev/null && \
  test -L "$tmp/skills/batch-chapters" && test -f "$tmp/skills/batch-chapters/SKILL.md" && \
  test -f "$tmp/skills/_shared/batch-chapters/BATCH.md" && test ! -e "$tmp/skills/_shared/batch-chapters/SKILL.md" && \
  rm -rf "$tmp" && echo "batch-chapters verified"
```
Expected: `check-skill-sync.sh` valid, all tests PASS, and `batch-chapters verified`.

---

### Task 6: Migrate `vtt-spell-pass`, Neutralize `AGENT_BRIEF.md`, Update Docs, and Run Full Phase 2 Verification

**Files:**
- Create: `dotfiles/shared/skills/vtt-spell-pass/SKILL.md`
- Modify: `dotfiles/shared/skills/vtt-spell-pass/batch/AGENT_BRIEF.md:45-60`
- Symlink: `dotfiles/{claude,codex,antigravity}/skills/vtt-spell-pass` → `../../shared/skills/vtt-spell-pass`
- Modify: `dotfiles/skill-layout.json` (remove `"vtt-spell-pass/SKILL.md"` from `intentional_adapters.paired` and `"vtt-spell-pass/batch/AGENT_BRIEF.md"` from `leakage_allowlist`)
- Modify: `dotfiles/skill-compatibility.json` (mark `vtt-spell-pass` `"status": "shared"`)
- Modify: `dotfiles/CLAUDE.md` (update overview note from 2-skill pilot to 11 canonical shared skills after Phase 2)

**Interfaces:**
- Consumes: Task 1 hardened linter + all prior Phase 2 tasks.
- Produces: Complete Phase 2 state — 11 canonical shared skills (`no-mech`, `review-pages`, plus all 9 Phase 2 skills), only 2 remaining `leakage_allowlist` entries (`CONTRACT.md` and Phase 3's `grounding-refresh/references/review-and-apply.md`), and full verification across every dotfiles/shared test suite (Review Focus #4 & #5).

- [ ] **Step 1: Diff `claude/skills/vtt-spell-pass/SKILL.md` vs `codex/skills/vtt-spell-pass/SKILL.md` and author canonical `shared/skills/vtt-spell-pass/SKILL.md` + neutralize `AGENT_BRIEF.md`**

Inspect the full Claude vs Codex diff of `vtt-spell-pass/SKILL.md` carefully before authoring:
- Preserve every phase, deterministic script invocation (`$SKILL_DIR/*.py`), glossary-linting rule, Phase 2.7 complete-utterance and merged-preview pass, audio-evidence layout reference (`../_shared/review-artifact/AUDIO.md`), and batch workflow (`$SKILL_DIR/batch/*.py`).
- Standardize review pages on `_shared/review-artifact/build_review.py --save local` + `serve_review.py` (retiring claude.ai `--save artifact` instructions).
- Remove `## Codex Compatibility` / `## Antigravity Compatibility` and port notices; neutralize tool names, paths (`$SKILL_DIR`, `$SKILL_ROOT`), and any hardcoded vendor model flags.
- Update `shared/skills/vtt-spell-pass/batch/AGENT_BRIEF.md:52` to reference `$SKILL_ROOT/vtt-spell-pass` (per global Harness Runtime Mapping) instead of `~/.claude/skills/vtt-spell-pass or ~/.codex/skills/vtt-spell-pass`.

- [ ] **Step 2: Wire symlinks and update `skill-layout.json`, `skill-compatibility.json`, and `dotfiles/CLAUDE.md`**

- Replace `dotfiles/{claude,codex,antigravity}/skills/vtt-spell-pass` with whole-dir symlinks `../../shared/skills/vtt-spell-pass`.
- Remove `"vtt-spell-pass/SKILL.md"` from `intentional_adapters.paired` and `"vtt-spell-pass/batch/AGENT_BRIEF.md"` from `leakage_allowlist`.
- Set `vtt-spell-pass` to `"status": "shared"` in `skill-compatibility.json`.
- Update `dotfiles/CLAUDE.md` top paragraph to reflect the 11 canonical shared skills now under `shared/skills/`.

- [ ] **Step 3: Run complete Phase 2 verification suite (Review Focus #4 & #5)**

Run:
```bash
cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && \
  ./check-skill-sync.sh && \
  python3 -m pytest tests/ -v && \
  bash tests/test-codex-links.sh && \
  bash tests/test-antigravity-links.sh && \
  python3 -m pytest shared/skills/dialogue-edit/tests/ -q && \
  python3 -m pytest shared/skills/review-pages/tests/ -q && \
  python3 -m pytest shared/skills/_shared/batch-chapters/tests/ -q && \
  python3 -m pytest shared/skills/_shared/corpus/tests/ -q && \
  python3 -m pytest shared/skills/vtt-spell-pass/tests/ -q && \
  tmp=$(mktemp -d) && CODEX_HOME="$tmp" ./codex-links.sh --apply >/dev/null && \
  for s in no-mech review-pages remove-recap tailscale-publish campaign-prep dialogue-edit speaker-attribution-text enhance-summary summary-native-npc-delta batch-chapters vtt-spell-pass; do \
    test -L "$tmp/skills/$s" && test -f "$tmp/skills/$s/SKILL.md"; \
  done && \
  for ov in review-pages tailscale-publish campaign-prep dialogue-edit speaker-attribution-text summary-native-npc-delta; do \
    test -f "$tmp/skills/$ov/agents/openai.yaml"; \
  done && \
  rm -rf "$tmp" && echo "ALL_PHASE2_CHECKS_PASSED"
```
Expected: `check-skill-sync.sh` valid (zero leakage errors, only 2 remaining allowlist entries), every pytest and shell test suite PASS, and `ALL_PHASE2_CHECKS_PASSED`.
