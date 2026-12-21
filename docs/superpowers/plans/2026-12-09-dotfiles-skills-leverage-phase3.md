# Dotfiles Cross-Harness Skill Leverage — Phase 3 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Converge all 8 remaining diverged paired skills (`consistency-check`, `staged-consistency`, `scene-extract`, `session-summary-consistency`, `speaker-attribution`, `voice-smooth`, `voice-critic`, and `grounding-refresh`) into canonical `dotfiles/shared/skills/`, emptying `intentional_adapters.paired` and `codex_antigravity` so all 19 cross-harness skills (including every stage invoked by `batch-chapters`) live once across Claude, Codex, and Antigravity.

**Architecture:** Builds directly on Phase 1 (`be08bc1`) and Phase 2 (`6877367`). Each of the 8 skills gets one canonical harness-neutral `SKILL.md` (plus shared references/helpers such as `voice-critic/references/checks-and-report.md` and `grounding-refresh/summary_input_dir.py`) under `dotfiles/shared/skills/<name>/`, backed by the global `## Harness Runtime Mapping` and verified by `dotfiles/check-skill-layout.py`'s hardened leakage linter.

**Tech Stack:** Python 3 (`pytest`, stdlib), Bash (`check-skill-sync.sh`, `codex-links.sh`), Markdown + YAML frontmatter.

**Spec:** `docs/superpowers/specs/2026-12-08-dotfiles-skills-leverage-design.md` (Phase 3)

## Global Constraints & GM Phase 3 Rulings

- **Worktree & Branch + PR workflow:** Work in `/home/kostadis/src/worktrees/mytools-skills-leverage` on branch `dotfiles/skills-leverage`. Leave all Phase 3 changes uncommitted in the working tree for user review; commit only after the user explicitly confirms the result.
- **Scope:** Claude (`dotfiles/claude/`), Codex (`dotfiles/codex/`), Antigravity (`dotfiles/antigravity/`), and shared (`dotfiles/shared/`). `dotfiles/hermes/` is strictly out of scope.
- **GM Ruling #1 (`grounding-refresh` pending-draft errors):** Fix authored summaries (`summaries/`) and rebuild before promoting — never publish known-incorrect pending prose just to preserve manifest eligibility. Reserve live patches strictly for between-build corrections on already-published docs.
- **GM Ruling #2 (`voice-critic` italic `*…*` spans):** Keep italic inner thought in scope for voice/tense judgment (while still exempting `*(truncated)*` and sage marginal apparatus), and follow the checker's scope for counts.
- **GM Ruling #3 (`voice-critic` checker edits & Scan A2/C handling):** Keep Claude's inline rule — add missing patterns directly to `voice_lint` during critique (never paste regexes into `SKILL.md`), use `scene_extractions/` / `scene_extractions_smoothed/` paths in Scan A2/C, and treat a nonzero Scan A2 `—"` delta as a finding to adjudicate.
- **Batch-review transport & Card standard:** Standardize `_shared/review-artifact` callers (`voice-critic`, `voice-smooth`, `session-summary-consistency`, `speaker-attribution`, `grounding-refresh/references/review-and-apply.md`) on `--save local` + `serve_review.py` (or `serve_audio_review.py`) + `read_decisions.py --in ... --items ...`, per-round local HTML names (`review_<round>.html`), and Claude's Card standard (`edit` first in bold, `guess`/`guessWhy` on unsure cards).
- **Mneme corpus & review routing parity:** Preserve Claude's `46be432` Mneme corpus rules (`corpus_files.py`, `.mneme/` ancestor STOP, `grounding-refresh/summary_input_dir.py`) and `21bd49e` review-routing threshold (`<=3` chat / `>3` Tailscale review page, 100-item cap, `SERVING.md`, `AUDIO.md`).
- **Portable frontmatter & zero leakage:** Every canonical `shared/skills/*/SKILL.md` declares ONLY `name` and `description` and passes `check-skill-layout.py` with zero leakage errors.

## Review Focus

1. **`grounding-refresh/references/review-and-apply.md` + `test_review_fixes.py::DocTests` updated in lockstep:** Removing claude.ai `--html saved.html` and `~/.claude/skills` from `review-and-apply.md` must retire its `leakage_allowlist` entry (so `check-skill-sync.sh` enforces zero leaks without allowlisting it) AND keep `shared/skills/_shared/review-artifact/tests/test_review_fixes.py` passing (`25 passed`), pinned in Task 5.
2. **`grounding-refresh/summary_input_dir.py` + tests relocated to `shared/`:** Moving `summary_input_dir.py` and `tests/test_summary_input_dir.py` into `shared/skills/grounding-refresh/` must pass `pytest` from `shared/`, `claude/`, `codex/`, and `antigravity/`, while keeping Codex's `agents/openai.yaml` and `references/port-review.md` overlays intact, pinned in Task 5.
3. **GM Rulings #2 and #3 preserved verbatim in `voice-critic` (`SKILL.md` + `references/checks-and-report.md`):** Confirm `checks-and-report.md` does NOT contradict `SKILL.md` on Ruling #3 (editing `voice_lint`, Scan A2/C paths, and Scan A2 delta-as-finding) OR Ruling #2 (italic inner thought in scope for voice/tense while excluding `*(truncated)`/marginal apparatus), pinned in Task 4.
4. **`speaker-attribution/references/identity-review.md` synced with `SKILL.md`:** Updating `identity-review.md:267-272` to reflect mandatory `<=3` chat / `>3` Tailscale routing and the Card standard (`edit`, `guess`/`guessWhy`) must leave zero contradiction between `SKILL.md` and its shared reference, and keep all 6 Python helper scripts + `agents/openai.yaml` linked cleanly on Codex, pinned in Task 3.
5. **Zero remaining `intentional_adapters.paired` and `codex_antigravity` entries + full `/batch-chapters` pipeline chain verified:** After Task 6, `skill-layout.json` must have `"paired": []`, `"codex_antigravity": []`, and only `"_shared/review-artifact/CONTRACT.md"` in `leakage_allowlist`; every single stage skill invoked by `batch-chapters` (`speaker-attribution`, `vtt-spell-pass`, `consistency-check`, `staged-consistency`, `enhance-summary`, `remove-recap`, `scene-extract`, `session-summary-consistency`) must resolve cleanly across `claude/`, `codex/`, and `antigravity/` and pass isolated `codex-links.sh --apply`, pinned in Task 6.

---

## File Structure

| Path | Responsibility | Task |
|---|---|---|
| `dotfiles/shared/skills/consistency-check/SKILL.md` | Canonical `consistency-check` (new `shared/skills/consistency-check/`; whole-dir on all 3 harnesses) | Task 1 |
| `dotfiles/shared/skills/staged-consistency/SKILL.md` | Canonical `staged-consistency` (whole-dir on all 3 harnesses, alongside `verify_quotes.py`) | Task 1 |
| `dotfiles/shared/skills/scene-extract/SKILL.md` | Canonical `scene-extract` (new `shared/skills/scene-extract/`; whole-dir on all 3 harnesses) | Task 2 |
| `dotfiles/shared/skills/session-summary-consistency/SKILL.md` | Canonical `session-summary-consistency` (new `shared/skills/session-summary-consistency/`; whole-dir on all 3 harnesses) | Task 2 |
| `dotfiles/shared/skills/speaker-attribution/SKILL.md` & `references/identity-review.md` | Canonical `speaker-attribution` + aligned `identity-review.md` (whole-dir on Claude/Agy; overlay dir on Codex) | Task 3 |
| `dotfiles/shared/skills/voice-smooth/SKILL.md` | Canonical `voice-smooth` (new `shared/skills/voice-smooth/`; whole-dir on all 3 harnesses) | Task 4 |
| `dotfiles/shared/skills/voice-critic/SKILL.md` & `references/checks-and-report.md` | Canonical `voice-critic` honoring GM Rulings #2 & #3 (new `shared/skills/voice-critic/`; whole-dir on Claude/Agy; overlay dir on Codex) | Task 4 |
| `dotfiles/shared/skills/grounding-refresh/{SKILL.md,summary_input_dir.py,tests/,references/runbook.md,references/review-and-apply.md}` | Canonical `grounding-refresh` honoring GM Ruling #1 + shared Mneme helper/tests + `--save local` `review-and-apply.md` | Task 5 |
| `dotfiles/shared/skills/_shared/review-artifact/tests/test_review_fixes.py` | Update `DocTests` to match neutralized `--save local` `review-and-apply.md` | Task 5 |
| `dotfiles/skill-layout.json`, `dotfiles/skill-compatibility.json`, `dotfiles/CLAUDE.md` | Empty `paired` & `codex_antigravity`, retire `review-and-apply.md` allowlist, mark all 8 `"shared"`, update docs | Tasks 1–6 |

---

### Task 1: Migrate `consistency-check` and `staged-consistency`

**Files:**
- Create: `dotfiles/shared/skills/consistency-check/SKILL.md`
- Create: `dotfiles/shared/skills/staged-consistency/SKILL.md`
- Symlink:
  - `dotfiles/{claude,codex,antigravity}/skills/consistency-check` → `../../shared/skills/consistency-check`
  - `dotfiles/{claude,codex,antigravity}/skills/staged-consistency` → `../../shared/skills/staged-consistency`
- Modify: `dotfiles/skill-layout.json` (add `"consistency-check"` to `shared_skills`; remove `consistency-check/SKILL.md` and `staged-consistency/SKILL.md` from `intentional_adapters.paired`)
- Modify: `dotfiles/skill-compatibility.json` (mark both `"status": "shared"`)

**Interfaces:**
- Consumes: Phase 2 hardened leakage linter + `## Harness Runtime Mapping`.
- Produces: Canonical `consistency-check` and `staged-consistency` across all 3 harnesses.

- [ ] **Step 1: Author canonical `dotfiles/shared/skills/consistency-check/SKILL.md`**

Start from `claude/skills/consistency-check/SKILL.md` (preserving exact `N = 3 + len(--context)` early check in the first seconds of the run, explicit prep-tier answer gate + prep-less closing caveat, Zoom `.md` speaker-label grep, `md5sum`/`ls -t logs/`/backfill era grep, `*.sources.yaml` reversal tracking, `--context` `nargs="+"` warning, `<document-stem>.consistency_sources.yaml` fallback, `git diff` + `partially applied` + "Don't commit unless asked", and worked incident lessons) and merge in Codex's unique additions (campaign-root walk-up without requiring CWD == root, `gm-assist.md` / `narration/*.md` table rows, Step 5 4-pattern `grep -cE` finding counter, `docs/distill/planning_extractions/` and `docs/ensemble/` lookup). Neutralize all paths (`$SKILL_ROOT`), tool names, frontmatter (`name`/`description` only), and hardcoded backend/model flags.

- [ ] **Step 2: Author canonical `dotfiles/shared/skills/staged-consistency/SKILL.md`**

Unify `codex/skills/staged-consistency/SKILL.md` and `claude/skills/staged-consistency/SKILL.md` (zero behavioral conflicts): keep Codex's cleaner execution order for `sd_verify_quotes`, upward campaign-root walk, `session_summary.md` inventory glob, unrun-stage `OPEN` carry-forward rule (no fabricated manifest), `CampaignGenerator #414` `codex-cli` max-tokens caveat, and Stage 3 narrow direct-edit exception, alongside Claude's `CLAUDE_CODE_MAX_OUTPUT_TOKENS` note, grep-trap example, and "Don't commit unless asked". Neutralize paths (`$SKILL_DIR/verify_quotes.py`, `$SKILL_ROOT/_shared/...`), tool names, frontmatter, and backend/model flags.

- [ ] **Step 3: Wire symlinks, update manifests, and verify**

Replace `consistency-check` and `staged-consistency` across all 3 harnesses with whole-dir symlinks `../../shared/skills/<name>`, update `skill-layout.json` and `skill-compatibility.json`, and run:
```bash
cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && \
  ./check-skill-sync.sh && python3 -m pytest tests/ -q
```
Expected: `skill layout valid` (0 leakage errors) and `41 passed`.

---

### Task 2: Migrate `scene-extract` and `session-summary-consistency`

**Files:**
- Create: `dotfiles/shared/skills/scene-extract/SKILL.md`
- Create: `dotfiles/shared/skills/session-summary-consistency/SKILL.md`
- Symlink:
  - `dotfiles/{claude,codex,antigravity}/skills/scene-extract` → `../../shared/skills/scene-extract`
  - `dotfiles/{claude,codex,antigravity}/skills/session-summary-consistency` → `../../shared/skills/session-summary-consistency`
- Modify: `dotfiles/skill-layout.json` (add `"scene-extract"` and `"session-summary-consistency"` to `shared_skills`; remove both from `intentional_adapters.paired`)
- Modify: `dotfiles/skill-compatibility.json` (mark both `"status": "shared"`)

**Interfaces:**
- Consumes: Phase 2 hardened leakage linter + `## Harness Runtime Mapping`.
- Produces: Canonical `scene-extract` and `session-summary-consistency` across all 3 harnesses.

- [ ] **Step 1: Author canonical `dotfiles/shared/skills/scene-extract/SKILL.md`**

Start from `codex/skills/scene-extract/SKILL.md` (with Antigravity's neutral `<authorized-backend>` / `<authorized-model>` command shape, fixing Antigravity's accidental `--max-tokens 8192` so enforcing backends use `32000` and `codex-cli` uses its configured value), and merge in Claude's `21bd49e` `## Review routing` section (`<=3` chat / `>3` Tailscale `serve_review.py` page, 100-item cap, `SERVING.md`), Mneme `corpus_files.py party`, explicit absolute-path requirement, and `claude-code` subscription/`--batch` technical note. Neutralize all paths, tool names, and frontmatter.

- [ ] **Step 2: Author canonical `dotfiles/shared/skills/session-summary-consistency/SKILL.md`**

Combine Codex's `--save local` + `serve_review.py` + `read_decisions.py --in ... --items ...` + `review.html` primary-deliverable verification + chat-summary auto-apply counts + strict confidence boundary + `scene_extractions_new/` & `scene_extractions/` description with Claude's `46be432` `.mneme/` ancestor STOP, `c260860` Card standard (`edit` first in bold, `guess`/`guessWhy` on unsure cards), worked `t/y/n/ev` card example, run-specific `reviewId` format, and parallel-across-files / sequential-within-file edit note. Neutralize all paths, tool names, and frontmatter.

- [ ] **Step 3: Wire symlinks, update manifests, and verify**

Replace `scene-extract` and `session-summary-consistency` across all 3 harnesses with whole-dir symlinks `../../shared/skills/<name>`, update `skill-layout.json` and `skill-compatibility.json`, and run:
```bash
cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && \
  ./check-skill-sync.sh && python3 -m pytest tests/ -q
```
Expected: `skill layout valid` (0 leakage errors) and `41 passed`.

---

### Task 3: Migrate `speaker-attribution` and Sync `references/identity-review.md`

**Files:**
- Create: `dotfiles/shared/skills/speaker-attribution/SKILL.md`
- Modify: `dotfiles/shared/skills/speaker-attribution/references/identity-review.md:260-285`
- Symlink:
  - `dotfiles/{claude,antigravity}/skills/speaker-attribution` → `../../shared/skills/speaker-attribution`
  - `dotfiles/codex/skills/speaker-attribution/`: keep real dir (holds `agents/openai.yaml`), symlink `SKILL.md`, `references`, and the 6 `.py` files to `../../../shared/skills/speaker-attribution/...`
- Modify: `dotfiles/skill-layout.json` (remove `speaker-attribution/SKILL.md` from `intentional_adapters.paired`; keep `speaker-attribution/agents/openai.yaml` in `codex_only`)
- Modify: `dotfiles/skill-compatibility.json` (mark `speaker-attribution` `"status": "shared"`)

**Interfaces:**
- Consumes: Shared scripts & references in `dotfiles/shared/skills/speaker-attribution/`.
- Produces: Canonical `speaker-attribution` + aligned `identity-review.md` (Review Focus #4).

- [ ] **Step 1: Author canonical `dotfiles/shared/skills/speaker-attribution/SKILL.md` and align `references/identity-review.md`**

Combine Claude's `21bd49e`/`c260860` Checkpoint 3 routing (`<=3` chat / `>3` Tailscale `serve_review.py` or `serve_audio_review.py` + `AUDIO.md` + `SERVING.md` 100-item pagination + `read_decisions.py --items` + Card standard `edit`/`guess`/`guessWhy` + `$RUN/review_items.json` scratch path + 3 edited-timeline options in preference order + explicit unanswered-question re-ask + tree-accepting `transcript_provenance.py`) with Codex's generalized multi-cluster split rule ("GM or anyone"), `rg --files` scoping, `--md-label-coverage`/`--cue-labels` notes, and portable handoff phrasing.

In `dotfiles/shared/skills/speaker-attribution/references/identity-review.md:265-285`: update the batch-review wording so it matches `SKILL.md` (`<=3` chat / `>3` Tailscale review page via `serve_review.py` or `serve_audio_review.py`, 100-item cap per `SERVING.md`, Card standard `edit` + `guess`/`guessWhy` instead of *"when the GM chooses one"* / *"a recommendation goes in the card's text"*).

- [ ] **Step 2: Wire symlinks, update manifests, and verify (Review Focus #4)**

Replace `claude` and `antigravity` `speaker-attribution` with whole-dir symlinks `../../shared/skills/speaker-attribution`; on `codex/skills/speaker-attribution/`, symlink `SKILL.md` and `references` (verifying the 6 `.py` symlinks and `agents/openai.yaml` remain intact). Update `skill-layout.json` and `skill-compatibility.json`, and run:
```bash
cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && \
  ./check-skill-sync.sh && python3 -m pytest tests/ -q
```
Expected: `skill layout valid` (0 leakage errors) and `41 passed`.

---

### Task 4: Migrate `voice-smooth` and `voice-critic` (Honoring GM Rulings #2 and #3)

**Files:**
- Create: `dotfiles/shared/skills/voice-smooth/SKILL.md`
- Create: `dotfiles/shared/skills/voice-critic/SKILL.md`
- Create: `dotfiles/shared/skills/voice-critic/references/checks-and-report.md`
- Symlink:
  - `dotfiles/{claude,codex,antigravity}/skills/voice-smooth` → `../../shared/skills/voice-smooth`
  - `dotfiles/{claude,antigravity}/skills/voice-critic` → `../../shared/skills/voice-critic`
  - `dotfiles/codex/skills/voice-critic/`: keep real dir (holds `agents/openai.yaml`), symlink `SKILL.md` and `references` → `../../../shared/skills/voice-critic/...`
- Modify: `dotfiles/skill-layout.json` (add `"voice-critic"` and `"voice-smooth"` to `shared_skills`; remove both `SKILL.md`s from `intentional_adapters.paired` and remove `voice-critic/references/checks-and-report.md` from `codex_antigravity`; keep `voice-critic/agents/openai.yaml` in `codex_only`)
- Modify: `dotfiles/skill-compatibility.json` (mark both `"status": "shared"`)

**Interfaces:**
- Consumes: GM Rulings #2 and #3 + Phase 2 hardened leakage linter.
- Produces: Canonical `voice-smooth` and `voice-critic` (emptying `codex_antigravity`, Review Focus #3).

- [ ] **Step 1: Author canonical `dotfiles/shared/skills/voice-smooth/SKILL.md`**

Combine Claude's `46be432` Mneme `corpus_files.py npcs prep` (no fallback directory search), `c260860` Card standard (`edit` + `guess`/`guessWhy`), resolver/stage-direction/transcript/glossary/contract lessons, and Phandalin worked examples with Codex's `--save local` + `serve_review.py` + `read_decisions.py --in ... --items ...` + per-round `review_<round>.html` (removing Codex's contradictory `"not in the session directory"` sentence), explicit `"ready"` gate, `mktemp -d`, stricter manifest invariants, and `Compact Decision Rules`. Neutralize paths, tool names, and frontmatter.

- [ ] **Step 2: Author canonical `dotfiles/shared/skills/voice-critic/SKILL.md` and `references/checks-and-report.md` (Review Focus #3)**

Combine Claude's and Codex/Antigravity's `voice-critic` cleanly with **GM Rulings #2 and #3** enforced consistently in BOTH `SKILL.md` and `references/checks-and-report.md`:
- **Ruling #2 (italics):** Keep italic inner thought in scope for voice/tense judgment (still exempting `*(truncated)*` and sage marginal apparatus), and follow the checker's scope for counts.
- **Ruling #3 (inline `voice_lint` & Scan A2/C):** If a check needs a pattern `voice_lint` does not have, add it to `voice_lint` (do not paste regexes into `SKILL.md`); keep `scene_extractions/` vs `scene_extractions_smoothed/` in Scan A2 and `scene_extractions_smoothed/NN_*.md` in Scan C (while noting exact reviewed extraction when dialogue-edit or run records specify a separate revision); treat a nonzero Scan A2 `—"` delta as a finding and adjudicate the deltas.
- **Preserved from both sides:** `.knobs.json` `narration_sha256` freshness & `narration_genre_sha256` (`ec9ba4d`), Mneme `corpus_files.py party`, Card standard (`edit` + `guess`/`guessWhy`), `--save local` + `serve_review.py` + `read_decisions.py --in ... --items ...` + `review_<round>.html`, 3-state genre table, content-protection rule, 5-cause `voice_lint` `[skipped]` breakdown, Scan A2 stranded attribution check, Scan C `UNKNOWN`/`unconfirmed`, 8-category taxonomy + Fable's 4 failure modes, full report templates, temporary assembled analysis doc for `voice_lint`, hatch `"unavailable"` vs `"none"`, and non-certification disclaimer.
- Ensure zero contradiction between `SKILL.md` and `references/checks-and-report.md` (remove Codex's `"Do not edit the checker..."` and `"candidate, not proof"` lines in `checks-and-report.md` so both files agree on Ruling #3).

- [ ] **Step 3: Wire symlinks, update manifests, and verify (Review Focus #3)**

Apply symlink shapes above, update `skill-layout.json` and `skill-compatibility.json`, and run:
```bash
cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && \
  ./check-skill-sync.sh && python3 -m pytest tests/ -q
```
Expected: `skill layout valid` (0 leakage errors) and `41 passed`.

---

### Task 5: Migrate `grounding-refresh` (Honoring GM Ruling #1), Relocate `summary_input_dir.py` + Tests, and Clean `review-and-apply.md` + `DocTests`

**Files:**
- Create: `dotfiles/shared/skills/grounding-refresh/SKILL.md`
- Move: `dotfiles/claude/skills/grounding-refresh/summary_input_dir.py` → `dotfiles/shared/skills/grounding-refresh/summary_input_dir.py`
- Move: `dotfiles/claude/skills/grounding-refresh/tests/test_summary_input_dir.py` → `dotfiles/shared/skills/grounding-refresh/tests/test_summary_input_dir.py`
- Modify: `dotfiles/shared/skills/grounding-refresh/references/runbook.md` (fold in Claude's Mneme corpus inputs, `summary_input_dir.py`, `CG_BACKEND` `campaign_state` guard, parallel `party`/`planning` synth, thread-ratification Card standard, concrete OOTA lessons, and fix line 55 `$summary-native-npc-delta` → `` `summary-native-npc-delta` ``)
- Modify: `dotfiles/shared/skills/grounding-refresh/references/review-and-apply.md:35-55` (standardize on `--save local` + `serve_review.py` + `$SKILL_ROOT`, retiring claude.ai `--html saved.html`)
- Modify: `dotfiles/shared/skills/_shared/review-artifact/tests/test_review_fixes.py:426-436` (update `DocTests` to assert the neutralized `--save local` contract in `review-and-apply.md`)
- Symlink:
  - `dotfiles/{claude,antigravity}/skills/grounding-refresh` → `../../shared/skills/grounding-refresh`
  - `dotfiles/codex/skills/grounding-refresh/`: keep real dir (holds `agents/openai.yaml` and `references/port-review.md`), symlink `SKILL.md`, `summary_input_dir.py`, `tests`, and `references/{chapter-delta.md,review-and-apply.md,runbook.md}` → `../../../shared/skills/grounding-refresh/...`
- Modify: `dotfiles/skill-layout.json` (remove `grounding-refresh/SKILL.md` from `intentional_adapters.paired` — now `[]` — and remove `grounding-refresh/references/review-and-apply.md` from `leakage_allowlist`)
- Modify: `dotfiles/skill-compatibility.json` (mark `grounding-refresh` `"status": "shared"`)

**Interfaces:**
- Consumes: GM Ruling #1 + `shared/skills/_shared/corpus/corpus_files.py`.
- Produces: Canonical `grounding-refresh` with shared Mneme helper/tests, zero `paired` adapters, and retired `review-and-apply.md` allowlist entry (Review Focus #1 & #2).

- [ ] **Step 1: Relocate `summary_input_dir.py` + `tests/test_summary_input_dir.py` into `shared/skills/grounding-refresh/`**

Move both files into `dotfiles/shared/skills/grounding-refresh/` and verify `test_summary_input_dir.py` resolves `summary_input_dir.py` via its parent path cleanly.

- [ ] **Step 2: Author canonical `shared/skills/grounding-refresh/SKILL.md`, enrich `references/runbook.md`, and neutralize `references/review-and-apply.md` + `DocTests` (Review Focus #1)**

- `SKILL.md`: thin, harness-neutral ~55L entry point based on `codex/antigravity` `SKILL.md` (portable `name`/`description`, neutral skill references `grounding-refresh`, `summary-native-npc-delta`, `review-pages`, `tailscale-publish`, Harness Runtime Mapping model-tier wording, and **GM Ruling #1** explicitly preserved).
- `references/runbook.md`: preserve `runbook.md`'s newer CLI contract (`--since`/`--until`, exit 3/4 failure detection, dynamic v2 sign-off item IDs + `claims selection resolve-scope`, inspect-don't-auto-pull CampaignGenerator, no auto-commit unless requested, optional DGX + Harness Runtime Mapping tier roles, **GM Ruling #1**: fix authored summaries and rebuild before promoting; live patches strictly for between-build corrections on already-published docs) AND fold in Claude's Mneme corpus workflow (`summary_input_dir.py` + `corpus_files.py` for `summaries`, `grounding`, `party`, `prep`, `--npcs` guard), `CG_BACKEND` `campaign_state` guard, parallel `party`/`planning` synth, thread-ratification Card standard, and concrete OOTA lessons (`runs/*/record.json` staging vs ~40 MB prompt dumps, `--config config/config.yaml`, `## Tracked Items Status` vs `## Audit: Tracking Claims`, Sylvira knowledge-boundary example). Neutralize line 55 `$summary-native-npc-delta` → `` `summary-native-npc-delta` ``.
- `references/review-and-apply.md`: standardize lines 35–55 on `--save local` + `serve_review.py` + `read_decisions.py --npc --in decisions.json --items items.json` using `$SKILL_ROOT/_shared/review-artifact`, removing the Claude `Artifact` (`--html saved.html`) branch and `~/.claude/skills` / `${CODEX_HOME:-~/.codex}` paths.
- Update `shared/skills/_shared/review-artifact/tests/test_review_fixes.py::DocTests` (`:426-436`) to assert the single neutral `--save local` + `$SKILL_ROOT` + `--in decisions.json --items items.json` contract and absence of legacy `~/.claude`/`~/.codex`/`--html saved.html`.

- [ ] **Step 3: Wire symlinks, update manifests, and verify (Review Focus #1 & #2)**

Apply symlink shapes above, update `skill-layout.json` and `skill-compatibility.json`, and run:
```bash
cd /home/kostadis/src/worktrees/mytools-skills-leverage/dotfiles && \
  ./check-skill-sync.sh && \
  python3 -m pytest tests/ -q && \
  python3 -m pytest shared/skills/grounding-refresh/tests/ -q && \
  python3 -m pytest claude/skills/grounding-refresh/tests/ -q && \
  python3 -m pytest codex/skills/grounding-refresh/tests/ -q && \
  python3 -m pytest antigravity/skills/grounding-refresh/tests/ -q && \
  python3 -m pytest shared/skills/_shared/review-artifact/tests/test_review_fixes.py -q
```
Expected: `skill layout valid`, `41 passed`, `4 passed` across all 4 `grounding-refresh` paths, and `25 passed` on `test_review_fixes.py`.

---

### Task 6: Update `dotfiles/CLAUDE.md` and Run Complete Phase 3 Verification Suite

**Files:**
- Modify: `dotfiles/CLAUDE.md` (update overview to reflect all 19 canonical shared skills and zero paired `SKILL.md` adapters)

**Interfaces:**
- Consumes: All 19 shared skills across Phases 1–3.
- Produces: Complete, verified Phase 3 state ready for fresh `pro` code review and the user's live `/batch-chapters` run (Review Focus #5).

- [ ] **Step 1: Update `dotfiles/CLAUDE.md`**

Update the top overview paragraph of `dotfiles/CLAUDE.md` to reflect that all 19 cross-harness skills (Phases 1–3) now live canonically under `shared/skills/` with zero paired `SKILL.md` adapters.

- [ ] **Step 2: Run complete Phase 3 verification suite (Review Focus #5)**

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
  python3 -m pytest shared/skills/grounding-refresh/tests/ -q && \
  python3 -m pytest shared/skills/_shared/review-artifact/tests/test_review_fixes.py -q && \
  tmp=$(mktemp -d) && CODEX_HOME="$tmp" ./codex-links.sh --apply >/dev/null && \
  for s in batch-chapters campaign-prep consistency-check dialogue-edit enhance-summary grounding-refresh no-mech remove-recap review-pages scene-extract session-summary-consistency speaker-attribution speaker-attribution-text staged-consistency summary-native-npc-delta tailscale-publish voice-critic voice-smooth vtt-spell-pass; do \
    test -L "$tmp/skills/$s"; \
    test -f "$tmp/skills/$s/SKILL.md"; \
  done && \
  for ov in campaign-prep dialogue-edit grounding-refresh review-pages speaker-attribution speaker-attribution-text summary-native-npc-delta tailscale-publish voice-critic; do \
    test -f "$tmp/skills/$ov/agents/openai.yaml"; \
  done && \
  test -f "$tmp/skills/grounding-refresh/references/port-review.md" && \
  test -f "$tmp/skills/grounding-refresh/summary_input_dir.py" && \
  rm -rf "$tmp" && echo "ALL_PHASE3_CHECKS_PASSED"
```
Expected: `check-skill-sync.sh` valid (0 leakage errors, `paired: []`, `codex_antigravity: []`, only `CONTRACT.md` in `leakage_allowlist`), all pytest/shell suites PASS, and `ALL_PHASE3_CHECKS_PASSED`.
