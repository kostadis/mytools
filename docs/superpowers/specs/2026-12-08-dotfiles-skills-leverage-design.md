# Dotfiles Cross-Harness Skill Leverage — Design Specification

Date: 2026-12-08  
Repository: `~/src/mytools` (`dotfiles/`)  
Scope: Claude Code (`dotfiles/claude/`), Codex (`dotfiles/codex/`), Antigravity (`dotfiles/antigravity/`), and canonical shared assets (`dotfiles/shared/`). `dotfiles/hermes/` is explicitly **out of scope**.

---

## 1. Intent and Why

Today, `dotfiles/shared/skills/` eliminates duplication for 75 executable helper scripts, tests, and reference files across Claude, Codex, and Antigravity, enforced by `dotfiles/check-skill-layout.py`. However, **every `SKILL.md` remains duplicated per harness**:

- 20 paired adapter files total **20,878 lines** (`claude/` 7,015L, `codex/` 6,946L, `antigravity/` 6,917L).
- Across Codex and Antigravity, paired `SKILL.md` files are **90–99.4% identical** (`vtt-spell-pass` is ~1,515 lines duplicated at 98.8%; `voice-critic` 99.2%; `no-mech`, `remove-recap`, `speaker-attribution`, and `staged-consistency` 97.1%).
- Almost every intentional harness difference falls into four mechanical couplings:
  1. Hardcoded skill-root paths (`~/.claude/skills/`, `~/.codex/skills/`, `~/.gemini/config/skills/` — 160 occurrences).
  2. Vendor tool names and invocation prefixes (`AskUserQuestion` vs `ask_question` vs chat; `Edit` vs `apply_patch` vs `edit_file`; `TaskCreate` vs `update_plan` vs `update_steps`; `/skill` vs `$skill`).
  3. Frontmatter dialects (`tools:` / `argument-hint:` on Claude, `metadata:` on Codex, bare `name` / `description` on Antigravity).
  4. Hardcoded model IDs (`Haiku`, `Opus`, `gpt-5.6-sol`) and port boilerplate (`## Codex Compatibility`, `"This is the Antigravity port..."`).
- Keeping separate `SKILL.md` copies has already caused major substantive drift between Claude and Codex/Antigravity on 8 skills (`voice-critic`, `voice-smooth`, `staged-consistency`, `grounding-refresh`, `speaker-attribution`, `session-summary-consistency`, `consistency-check`, `scene-extract`), forcing every workflow fix or field lesson to be ported 3 times.
- Another 26 `candidate` skills in `dotfiles/skill-compatibility.json` are unavailable to Codex and Antigravity almost entirely because their prose names Claude tools, Claude skill paths, or Claude model names — not because their domain logic is Claude-only.

**Goal:** Shift the default from *per-harness `SKILL.md` adapters* to **one canonical, harness-neutral `SKILL.md` per skill in `dotfiles/shared/skills/`**, backed by a **single ~20-line Harness Runtime Mapping in each harness's global rules** (`CLAUDE.md` / `AGENTS.md`). Adding or improving a skill once then immediately applies across Claude, Codex, and Antigravity — and makes future harnesses cheap to onboard.

---

## 2. Goals, Non-Goals, and Anti-Goals

### Goals
1. **Single source of truth for portable skills:** Every portable skill's `SKILL.md`, helper scripts, references, and tests live once under `dotfiles/shared/skills/<name>/` and are symlinked into `claude/skills/`, `codex/skills/`, and `antigravity/skills/`.
2. **Global Harness Runtime Mapping (stated once per harness):** Move tool-name, skill-root path, review-delivery, progress-tracking, invocation-prefix, and subagent mappings out of individual skills and into one compact section in `claude/CLAUDE.md`, `codex/AGENTS.md`, and `antigravity/AGENTS.md`.
3. **Portable frontmatter:** Canonical shared `SKILL.md` files use only `name` and `description` in YAML frontmatter (confirmed by user: Claude `tools:` frontmatter is dropped on shared skills because every current Claude skill with `tools:` already grants `Bash`, and 10 newer skills already omit `tools:`).
4. **Deterministic drift & leakage enforcement:** `check-skill-layout.py` validates canonical shared `SKILL.md` symlinks and runs a harness-leakage linter rejecting hardcoded harness paths, vendor tool names, port boilerplate, disallowed frontmatter keys, and hardcoded vendor model IDs inside `shared/skills/`.
5. **Unlock the 26 candidate skills:** Neutralize and move portable `candidate` skills into `shared/skills/` so all three harnesses gain them with one migration instead of 2× porting.
6. **Incremental, CI-green rollout:** Ship in four phases where every phase keeps `check-skill-sync.sh`, link tests, and `pytest dotfiles/tests/` passing.

### Non-Goals
- `dotfiles/hermes/` is **out of scope** (untouched by layout checks, link scripts, and migration).
- **No build/templating step:** Do not introduce `.tmpl` compilation or generated `SKILL.md` outputs. Live symlinks must continue taking effect immediately without a build step.
- **No changes to per-machine / external state:** `~/src/claude-memory`, `settings.json`, hooks, `mcp_config.json`, and vendored `claude/plugins/marketplaces/` stay untouched.
- **No removal of Codex `agents/openai.yaml` overlays:** Existing Codex UI metadata files remain supported as `codex_only` overlays alongside symlinks.
- **No forced migration of genuinely Claude-only skills:** `codebase-memory` (Claude MCP/hook integration) and retirement notices (`dossier-merge`, `mempalace-campaign`) stay `claude-only`.

### Anti-Goals (Failure Modes to Prevent)
- **Silent loss of field lessons or safety gates:** When converging the 8 diverged skills in Phase 3, never silently drop a guardrail, edge-case fix, or GM-approved ruling from either side (the failure mode audited in `dotfiles/convergence/merge-audit-d81cc3f.md`). Any substantive behavioral conflict between Claude and Codex/Antigravity must be surfaced to the GM for a ruling before unifying.
- **Softening human checkpoints:** Replacing `AskUserQuestion` with harness-neutral wording ("ask the GM") must preserve strict human-checkpoint semantics (no inferred approval, no unanswered-question defaults, exact-scope apply gates).
- **Breaking live harness skill discovery:** All three link scripts (`claude-links.sh`, `codex-links.sh`, `antigravity-links.sh`) and real-machine discovery must continue working cleanly, including Codex's per-skill symlink tree and `agents/openai.yaml` overlays.

---

## 3. Constraints

1. **Per-harness link shapes:**
   - **Claude (`claude-links.sh`):** `~/.claude/skills` is a whole-directory symlink to `dotfiles/claude/skills/`.
   - **Antigravity (`antigravity-links.sh`):** `~/.gemini/config/skills` is a whole-directory symlink to `dotfiles/antigravity/skills/`.
   - **Codex (`codex-links.sh`):** `~/.codex/skills/` is a real directory containing one symlink per repo-owned skill (`~/.codex/skills/<name> -> dotfiles/codex/skills/<name>`) so system and independently installed Codex skills coexist.
   - **Critical `codex-links.sh` constraint:** Today `codex-links.sh` discovers skills via `find "$REPO/skills" -mindepth 1 -maxdepth 1 -type d`. A directory symlink (`codex/skills/<name> -> ../../shared/skills/<name>`) is `-type l`, NOT `-type d`, and would silently vanish from Codex unless `codex-links.sh` is updated to match both directories and symlinks-to-directories.
2. **Codex global `AGENTS.md`:** On this machine `~/.codex/AGENTS.md` currently exists as a real 3-line file (private Spark infrastructure note) and is not yet tracked in `dotfiles/codex/`. Adding `dotfiles/codex/AGENTS.md` must follow the repo's safety contract: `codex-links.sh --apply` must **refuse to overwrite an existing real file** and report it clearly so the user merges/replaces `~/.codex/AGENTS.md` intentionally.
3. **CI coverage:** `.github/workflows/skill-sync.yml` currently runs `check-skill-sync.sh`, `test-codex-links.sh`, and `test-antigravity-links.sh`, but does not run `pytest dotfiles/tests/`. Phase 1 adds `pytest dotfiles/tests/` to CI.
4. **Cross-harness working-tree safety:** Never modify `~/src/mytools` directly on `main`; all implementation happens on feature branches/worktrees following the branch + PR workflow.

---

## 4. Approaches Considered

| Approach | Summary | Tradeoffs | Decision |
|---|---|---|---|
| **Option A (Selected)** | **Canonical harness-neutral `SKILL.md` in `shared/skills/` + ~20-line Global Harness Runtime Mapping per harness.** Symlink shared skills into `claude/`, `codex/`, `antigravity/`. Keep per-harness adapters only as rare explicit exceptions. | Eliminates ~14,000+ duplicated lines; zero build step; zero extra runtime read hop; neutralizing a candidate skill immediately enables all 3 harnesses. Requires reconciling 8 diverged skills in Phase 3 and drops Claude `tools:` frontmatter on shared skills. | **Selected by user** |
| **Option B** | **Thin per-harness `SKILL.md` shells (≤30 lines) pointing to shared `references/workflow.md`.** | Preserves per-harness frontmatter (`tools:`, `metadata:`) while sharing ~85–90% of prose. Still requires maintaining 3 `SKILL.md` shells per skill and adds an extra file-read hop on every invocation. | Rejected |
| **Option C** | **Single-source `SKILL.md.tmpl` templates rendered by a deterministic generator into each harness tree.** | Exact native tool names and frontmatter per harness. Introduces a build step, noisy generated diffs, and harder-to-read templates (previously rejected in `CLAUDE_CODEX_CONVERGENCE.md`). | Rejected |

---

## 5. Architecture & Component Design

### 5.1 Global Harness Runtime Mapping (Once per Harness)

Add a concise, parallel **`## Harness Runtime Mapping`** section (~25 lines) to each harness's global rules file:
- `dotfiles/claude/CLAUDE.md`
- `dotfiles/codex/AGENTS.md` (new tracked file, **minimal safe core**: existing 3-line Spark infrastructure rule + `## Harness Runtime Mapping` + universal safety rules `LLM Pipeline Design Rule` and `An Unanswered Question Is Not a Decision`; does **not** add Antigravity-only rules like Branch+PR, `~/.claude/memory/`, or unconfigured MCP routing; linked via `codex-links.sh`)
- `dotfiles/antigravity/AGENTS.md`

Every canonical skill writes against the abstract column; each harness's global file supplies its concrete mapping once:

| Abstract concept in shared skills | Claude (`claude/CLAUDE.md`) | Codex (`codex/AGENTS.md`) | Antigravity (`antigravity/AGENTS.md`) |
|---|---|---|---|
| `SKILL_ROOT` (installed skills dir) | `~/.claude/skills` | `~/.codex/skills` | `~/.gemini/config/skills` |
| Ask the user / GM (≤3 items) | `AskUserQuestion` (or chat for free-form) | Direct chat question (or `request_user_input` when available) | `ask_question` (or chat for free-form / yes-no) |
| Batch review (>3 items) | Existing `_shared/review-artifact` callers: `build_review.py --save local` + `serve_review.py` (never claude.ai `--save artifact` for batch review). Paginated/scored callers: `review-pages` (`build_pages.py` + `serve_bundle.py` + `read_results.py`, dual Tailscale + LAN) | Same (`--save local` + `serve_review.py` for `_shared/review-artifact` callers; `review-pages` for paginated/scored callers) | Same (`--save local` + `serve_review.py` for `_shared/review-artifact` callers; `review-pages` for paginated/scored callers) |
| File edits | `Edit` / `Write` | `apply_patch` | `edit_file` / `write_file` |
| Progress tracking | `TaskCreate` / `TaskUpdate` | `update_plan` | `update_steps` |
| Subagents | `Agent` (`subagent_type`, explicit `model`; never `fork` for isolated chapter runs) | Codex subagent delegation with explicit model | `invoke_subagent` with explicit role/model |
| Invoking another skill | `/<skill-name>` | `$<skill-name>` | `/<skill-name>` |
| Model tiers: **frontier / writer / adjudication** | `opus` (`claude-code`) | Astra (`gpt-6.2-astra` on `codex-cli`) | `pro` / active frontier session model (or user's explicit `--backend`/`--model` for CampaignGenerator CLIs) |
| Model tiers: **standard / synthesis** | `sonnet` | User's selected standard Codex model | `inherit` / `pro` (or user's explicit CLI model) |
| Model tiers: **fast / mechanical / cheap** | `haiku` (never for session summaries) | Small/fast tier (never for session summaries) | `flash` / `flash_lite` (never for session summaries) |
| **Hard summary-writer ban** | Never use `haiku` (or any small/lite tier) to draft, rewrite, expand, or delegate a session summary — including via CLI default, batch worker, or fallback | Never use a small/lite tier to draft, rewrite, expand, or delegate a session summary — require Astra / user's selected frontier writer | Never use `flash_lite` or `flash` (or any small/lite tier) to draft, rewrite, expand, or delegate a session summary — require `pro` / active frontier writer |
| Model & backend discipline | Never silently fall back or inherit another harness's default; honor the user's explicit backend, model, and reasoning effort | Same | Same |

> **Builder note on Antigravity model tiers:** The Antigravity row uses Antigravity's native subagent model tiers (`pro`, `flash`, `flash_lite`, `inherit`) and defers external CampaignGenerator CLI calls to the user's explicit `--backend`/`--model`. Adjust if the user specifies different Antigravity model identifiers.

### 5.2 Canonical Shared Skill Contract (`dotfiles/shared/skills/<name>/`)

A skill classified as `shared` lives canonically at `dotfiles/shared/skills/<name>/` and follows five strict rules:

1. **Portable YAML frontmatter:** Only `name` and `description` keys. Description stays specific and trigger-rich, referencing the bare skill name (e.g., `Use for no-mech [session-dir] or...` rather than hardcoding `$no-mech` or `/no-mech`, or mentioning the command name without assuming a single sigil).
2. **Self-relative & `SKILL_ROOT`-relative paths:**
   - Markdown links to references and sibling shared docs use **relative links**: `[references/runbook.md](references/runbook.md)`, `[CONTRACT.md](../_shared/review-artifact/CONTRACT.md)`.
   - Shell commands resolve bundled scripts via `SKILL_DIR` (the directory containing the active `SKILL.md`, i.e., `$SKILL_ROOT/<name>`) and shared utilities via `$SKILL_ROOT/_shared/...`, with `SKILL_ROOT` supplied by the harness's global Runtime Mapping. Never hardcode `~/.claude/skills`, `~/.codex/skills`, or `~/.gemini/config/skills`.
3. **Capability verbs, not vendor tool names:** Write "ask the GM", "edit the file", "track progress", "spawn a subagent", "invoke `review-pages`". Never name `AskUserQuestion`, `apply_patch`, `ask_question`, `TaskCreate`, `update_plan`, `update_steps`, `edit_file`, `invoke_subagent`, etc., in shared prose.
4. **Role-based model slots backed by the global tier table:** Express model requirements by role tier (`frontier writer`, `adjudication/consistency`, `standard/synthesis`, `fast/mechanical`, plus explicit `<authorized-backend>`/`<authorized-model>` for CLI calls), never `Haiku`, `Opus`, `gpt-5.6-sol`, or `--backend codex-cli` as a silent default. Skills that enforce the standing summary-writer guardrail (`batch-chapters`, `chapter-summarise`, `chapter-enhance`) state the harness-neutral policy (*"Use the harness's **frontier writer** tier from the Harness Runtime Mapping or the user's explicit frontier model; never use a fast/small/lite tier to draft, rewrite, expand, or delegate a session summary, including via CLI default, batch worker, or fallback"*) so the concrete per-harness ban (`haiku` on Claude, small/lite on Codex, `flash`/`flash_lite` on Antigravity) stays enforced via §5.1 without naming vendor models inside shared skills. (Explicit technical notes about a specific backend CLI flag like `--codex-reasoning-effort` remain allowed when phrased conditionally: *"when using `codex-cli`, pass `--codex-reasoning-effort`"*.)
5. **Batch-review transport preservation (no helper rewrites in this project):** Existing skills that call `_shared/review-artifact/build_review.py` + `serve_review.py` (`dialogue-edit`, `vtt-spell-pass`, `staged-consistency`, `voice-critic`, `voice-smooth`, `session-summary-consistency`, `batch-chapters`, `chapter-enhance`, `corpus-gaps`, `grounding-refresh`) standardize on `--save local` + `serve_review.py` and drop claude.ai `--save artifact` instructions. Do **not** rewrite their Python helpers or schemas (`review_items.json`/`decisions.json`) onto `review-pages` (`review_map.json`/`review-results.json`) as part of this project; migrating additional callers onto `review-pages` is a separate follow-up. `_shared/review-artifact/build_review.py` keeps its existing CLI flags (`--save artifact` remains supported for backward compatibility with existing `_shared/review-artifact/tests/`).
6. **No port boilerplate:** Remove `"This is the Codex/Antigravity port..."` notices and `## Codex Compatibility` / `## Antigravity Compatibility` sections. Any invariant previously buried inside a Compatibility block that is actually universal (e.g., *"confirm before paid/remote re-narration"*, *"never edit verbatim `scene_extractions/`"*) is promoted into the canonical workflow itself.

### 5.3 Symlink Layout Across the Three Harnesses

Two symlink shapes are valid in `<harness>/skills/<name>` (both already supported by `link_level()` in `check-skill-layout.py`):

- **Whole-directory symlink (default when a harness has no side-only overlay files):**
  ```text
  dotfiles/claude/skills/no-mech      -> ../../shared/skills/no-mech
  dotfiles/antigravity/skills/no-mech -> ../../shared/skills/no-mech
  dotfiles/codex/skills/no-mech       -> ../../shared/skills/no-mech
  ```
- **Real directory with per-entry relative symlinks (when a harness carries a side-only overlay such as Codex's `agents/openai.yaml`):**
  ```text
  dotfiles/codex/skills/review-pages/
    SKILL.md   -> ../../../shared/skills/review-pages/SKILL.md
    assets     -> ../../../shared/skills/review-pages/assets
    references -> ../../../shared/skills/review-pages/references
    scripts    -> ../../../shared/skills/review-pages/scripts
    tests      -> ../../../shared/skills/review-pages/tests
    agents/openai.yaml   (codex_only overlay)
  ```

**Link script updates (`codex-links.sh`):**
- Discover repo-owned skills via `find "$REPO/skills" -mindepth 1 -maxdepth 1 \( -type d -o -type l \)` (filtering to entries whose resolved target is a directory) so whole-directory symlinks inside `dotfiles/codex/skills/` are linked into `~/.codex/skills/<name>` cleanly.
- Add `~/.codex/AGENTS.md -> dotfiles/codex/AGENTS.md` management (overridable via `CODEX_HOME`, never overwriting a real file, with isolated test coverage in `dotfiles/tests/test-codex-links.sh`).

**Escape hatch for genuine adapters:** If a skill truly requires harness-specific instructions (e.g., a skill whose Claude and Codex mechanics fundamentally cannot be expressed via the global shim), its `SKILL.md` remains listed in `skill-layout.json` under `intentional_adapters` (and classified `ported` rather than `shared` in `skill-compatibility.json`). Adapters become the rare exception, not the default.

### 5.4 Validator, Leakage Linter, and Manifest Schema

Extend `dotfiles/check-skill-layout.py` (invoked by `dotfiles/check-skill-sync.sh` and CI) with three additions:

1. **Shared `SKILL.md` support:** When `shared/skills/<name>/SKILL.md` exists, `check-skill-layout.py` automatically enforces that Claude, Codex, and Antigravity all link to it (via whole-dir symlink or file symlink), unless `<name>/SKILL.md` is explicitly exempted in `intentional_adapters`.
2. **Harness-leakage linter on `shared/skills/`:** Scan every Markdown file under `dotfiles/shared/skills/` (excluding any explicitly allowlisted files/lines declared in `skill-layout.json` under `"leakage_allowlist"`, which starts empty or minimal and requires a written reason per entry) and fail CI on:
   - **Hardcoded harness paths:** `~/\.claude/skills`, `~/\.codex/skills`, `~/\.gemini/config/skills`, `/home/kroussos`
   - **Vendor tool names:** `\b(AskUserQuestion|TaskCreate|TaskUpdate|SubagentStop|EnterPlanMode|ExitPlanMode|apply_patch|request_user_input|update_plan|ask_question|edit_file|write_file|read_file|run_command|invoke_subagent|update_steps)\b`
   - **Disallowed frontmatter keys** in `shared/skills/*/SKILL.md`: any top-level YAML key outside `{name, description}`
   - **Port boilerplate:** `^## (Codex|Antigravity|Claude Code) (Compatibility|specifics)\b`, `This is the (Codex|Antigravity) port`
   - **Hardcoded vendor model flags in runnable commands:** `--model\s+(haiku|sonnet|opus|gpt-5[\w.-]*)` (case-insensitive)
   - **Raw Claude Artifact batch-review instructions** in `shared/skills/*/SKILL.md` (allowing `review-artifact` directory/path references and historical notes in `_shared/review-artifact/CONTRACT.md` where needed).
3. **`skill-compatibility.json` status vocabulary:**
   - `shared`: Canonical `shared/skills/<name>/SKILL.md` linked into Claude, Codex, and Antigravity (validated: `shared/skills/<name>/SKILL.md` exists and all three harnesses resolve to it).
   - `ported`: Separate intentional `SKILL.md` adapters exist on all three harnesses (validated: present on all three harnesses and declared in `skill-layout.json`).
   - `claude-only`: Intentionally restricted to Claude (e.g., `codebase-memory`, retirement notices `dossier-merge` and `mempalace-campaign`).
   - `candidate`: Currently Claude-only, queued for neutralization into `shared/skills/` (requires `migration_notes` or existing `missing_codex_equivalent`).
   - **Consistency fix for `batch-chapters`:** Move Codex's nested `codex/skills/_shared/batch-chapters/SKILL.md` to top-level `codex/skills/batch-chapters/` so `batch-chapters` is consistently top-level across all three harnesses and classified `shared`.

---

## 6. Phased Rollout Plan

Each phase is independently testable, leaves CI green, and can be reviewed/merged on its own PR boundary.

### Phase 1 — Foundation + 2-Skill Pilot
1. Add `## Harness Runtime Mapping` (including the concrete per-harness model-tier table and hard summary-writer ban) to `dotfiles/claude/CLAUDE.md`, `dotfiles/antigravity/AGENTS.md`, and new `dotfiles/codex/AGENTS.md` (minimal safe core: existing Spark rule + Harness Runtime Mapping + `LLM Pipeline Design Rule` + `An Unanswered Question Is Not a Decision`).
2. Update `dotfiles/codex-links.sh` and `dotfiles/tests/test-codex-links.sh` to support directory-symlink skills and `AGENTS.md` linking.
3. Update `dotfiles/check-skill-layout.py` for:
   - `shared` status in `skill-compatibility.json`
   - `SKILL.md` linking under `shared/skills/`
   - Harness-leakage linter with unit tests in `dotfiles/tests/test_layout_dir_links.py` (or a new `dotfiles/tests/test_leakage_lint.py`).
   - Temporary explicit `leakage_allowlist` entry (with Phase 3 removal note) for any pre-existing `shared/skills/` reference that currently carries legacy harness strings asserted by existing tests (specifically `shared/skills/grounding-refresh/references/review-and-apply.md`, which `shared/skills/_shared/review-artifact/tests/test_review_fixes.py::DocTests` asserts against until Phase 3 updates both together, and historical notes in `_shared/review-artifact/CONTRACT.md` if applicable).
4. Add `python3 -m pytest dotfiles/tests -q` to `.github/workflows/skill-sync.yml`.
5. Deduplicate `dialogue-edit/tests/test_review_edits.py` into `dotfiles/shared/skills/dialogue-edit/tests/` standardized on `--save local` (removing it from `intentional_adapters`).
6. **Pilot two skills end-to-end:**
   - `no-mech` (whole-dir symlink across all 3 harnesses — no `agents/openai.yaml`)
   - `review-pages` (whole-dir symlink on Claude/Antigravity, real dir + per-entry symlinks + `agents/openai.yaml` overlay on Codex).

### Phase 2 — High-Similarity Paired Skills (9 skills)
Migrate the remaining paired skills whose Claude, Codex, and Antigravity copies already agree in structure and method:
- `vtt-spell-pass` (~1,515L × 3 → 1 canonical `SKILL.md`)
- `remove-recap`
- `tailscale-publish`
- `dialogue-edit` (both `SKILL.md` and `references/review-and-apply.md`)
- `speaker-attribution-text`
- `summary-native-npc-delta`
- `enhance-summary`
- `campaign-prep`
- `batch-chapters` (also promoting Codex's nested `_shared/batch-chapters/SKILL.md` to top-level `codex/skills/batch-chapters/`)

### Phase 3 — Converge the 8 Diverged Paired Skills
Audit and unify the 8 skills where Claude and Codex/Antigravity diverged structurally (`Cla/Cdx` line similarity < 25%):
- `grounding-refresh` (Codex/Antigravity are already ~50L delegating to shared `references/`; verify whether Claude's 318L copy has any unique lessons not yet in `shared/skills/grounding-refresh/references/` before unifying on the thin canonical `SKILL.md` + shared references; update `shared/skills/grounding-refresh/references/review-and-apply.md` and `shared/skills/_shared/review-artifact/tests/test_review_fixes.py::DocTests` together to standardize on `--save local` and remove the Phase 1 allowlist entry)
- `voice-critic` (unify Claude's 466L `SKILL.md` with Codex/Antigravity's 238L `SKILL.md` + `references/checks-and-report.md`, moving `checks-and-report.md` into `shared/skills/voice-critic/references/`)
- `consistency-check`
- `scene-extract`
- `session-summary-consistency`
- `speaker-attribution`
- `staged-consistency`
- `voice-smooth`

**Mandatory Phase 3 gate:** For each skill, produce a concise diff summary of any behavioral conflict or unique rule present on only one side. Mechanical wording differences are unified directly; any genuine behavioral conflict (e.g., auto-apply vs ask-every-time, token limits, output paths) is presented to the GM for a ruling before overwriting either side.

### Phase 4 — Promote the 26 `candidate` Skills into `shared/skills/`
Neutralize Claude-specific tool names, paths, and model names so all three harnesses gain them automatically:
- **4a — Prose/CLI workflows (15 skills):** `audio-to-vtt`, `campaign-chapter-review`, `campaign-recall`, `cognee-quickstart`, `fable-narration`, `gmassist-precheck`, `pdf-table-markdown`, `session-doc-run`, `spark-status`, `spark-status-conform`, `style-examples`, `table-book-cli`, `transcript-rebuild`, `voice-examples`, `voice-file`.
- **4b — Scripted / review-page workflows (11 skills, moving their bundled Python scripts into `shared/skills/<name>/`):** `chapter-enhance`, `chapter-summarise`, `corpus-gaps`, `drive-consolidate`, `drive-consolidate-links`, `ensemble-alias-review`, `ensemble-type-merge`, `entity-triage`, `module-inventory`, `registry-cleanup`, `scrub`.
- **Retained as `claude-only` (3 skills):** `codebase-memory`, `dossier-merge`, `mempalace-campaign`.

(Note on `drive-consolidate`, `drive-consolidate-links`, `ensemble-alias-review`, `entity-triage`, `campaign-recall`: if any of these depend on an MCP server or local CLI that is optional on a given harness, the canonical `SKILL.md` states the required capability/CLI/MCP tool generically and fails loudly with setup guidance when absent, rather than hardcoding Claude-only tool syntax.)

---

## 7. Decisions Already Made vs. Left to the Builder

### Decided by the User
- **Architecture:** Option A (canonical harness-neutral `SKILL.md` in `shared/skills/` + global Harness Runtime Mapping per harness).
- **Frontmatter:** Portable `name` + `description` only on shared skills (drop Claude `tools:` allowlists except where an explicit adapter is justified).
- **Scope:** Claude, Codex, and Antigravity only; `dotfiles/hermes/` is out of scope.
- **Batch-review transport:** Standardize existing `_shared/review-artifact` callers on `--save local` + `serve_review.py` (retiring claude.ai `--save artifact` instructions); keep migrating additional callers onto `review-pages` as a separate follow-up.
- **Model-tier guardrails:** Keep concrete per-harness model-tier assignments and the hard summary-writer ban in each harness's `## Harness Runtime Mapping` (§5.1) so shared skills reference tiers without losing the Opus/Astra/no-small-tier gate.
- **`dotfiles/codex/AGENTS.md` contents:** Minimal safe core (existing Spark rule + `## Harness Runtime Mapping` + `LLM Pipeline Design Rule` + `An Unanswered Question Is Not a Decision`).

### Calls Made by the Spec Author (for User Verification)
- **Antigravity model-tier rows (§5.1):** Mapped to Antigravity's native subagent tiers (`pro`/active frontier for frontier/adjudication, `inherit`/`pro` for standard, `flash`/`flash_lite` for fast and banned for session summaries) while deferring external CampaignGenerator CLI calls to the user's explicit `--backend`/`--model`.
- **`_shared/review-artifact/build_review.py` backward compatibility (§5.2):** Retires claude.ai `--save artifact` from skill prose while keeping the `--save artifact` flag intact in `build_review.py` and `_shared/review-artifact/tests/` so existing unit tests stay intact.
- **Temporary allowlist for `review-and-apply.md` in Phase 1 (§6):** Allowlists `shared/skills/grounding-refresh/references/review-and-apply.md` in `check-skill-layout.py` until Phase 3 updates both that doc and `test_review_fixes.py::DocTests` together.
- **CI test expansion (§3, §6):** Adds `python3 -m pytest dotfiles/tests -q` to `.github/workflows/skill-sync.yml` alongside the existing shell checks.

### Left to the Builder
- Exact phrasing of the ~20-line `## Harness Runtime Mapping` block in `claude/CLAUDE.md`, `codex/AGENTS.md`, and `antigravity/AGENTS.md` (must cover every row in §5.1).
- Exact implementation details of the leakage linter rules, error formatting, and test cases in `dotfiles/check-skill-layout.py` and `dotfiles/tests/`.
- PR/commit grouping within Phases 2 and 4 (keep Phase 1 standalone; keep Phase 3 skills grouped cleanly or one-per-PR so GM conflict review is easy).
- Updating `dotfiles/CLAUDE.md` and `dotfiles/CLAUDE_CODEX_CONVERGENCE.md` (or marking convergence superseded) to document the new canonical layout as phases complete.
