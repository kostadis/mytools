# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

Personal dotfiles for Claude Code, Codex, and Antigravity. Canonical harness-neutral skills (including `SKILL.md` for all **45 portable skills** across Phases 1–4, with zero paired `SKILL.md` adapters and zero remaining `candidate` skills; only `codebase-memory`, `dossier-merge`, and `mempalace-campaign` remain `claude-only`) and shared implementation files live once under `shared/skills/` and are symlinked into `claude/skills/`, `codex/skills/`, and `antigravity/skills/`. Each harness's global rules (`claude/CLAUDE.md`, `codex/AGENTS.md`, `antigravity/AGENTS.md`) provide a `## Harness Runtime Mapping` translating `$SKILL_ROOT`, capability verbs, review transport, and model tiers once per harness. Run `./check-skill-sync.sh` after changing shared files or skills — it validates canonical links, skill classification, and the harness-leakage linter on `shared/skills/`. There is no build step; changes take effect the next time the relevant harness loads the config or skill.

**A fresh checkout does nothing on its own — the links are made per machine by `claude-links.sh`.** Run `./claude-links.sh` to check (read-only, exit 1 on drift) and `./claude-links.sh --apply` to create or repair the links; it never overwrites a real file or directory. Run it once on every machine, and again after any `git pull` that changes the link set below. A machine where `~/.claude/skills` is a real directory is silently running a different config from the one in git, and the failure is quiet: a skill that isn't linked is simply invisible.

The link set — this is what "symmetric across machines" means, and it is what `claude-links.sh` checks:

| Path under `~/.claude/` | Kind | Target |
|---|---|---|
| `CLAUDE.md` | symlink | `claude/CLAUDE.md` |
| `skills/` | symlink (whole dir) | `claude/skills/` |
| `agents/` | symlink (whole dir) | `claude/agents/` |
| `plugins/blocklist.json` | symlink | `claude/plugins/blocklist.json` |
| `settings.json` | **real file, per-machine on purpose** | — |
| `plugins/known_marketplaces.json` | **real file, per-machine on purpose** | — |
| `plugins/marketplaces/` | **real dir, not linked** | — |
| `hooks/` | **real dir, not linked** | — |
| `memory/`, `projects/*/memory/` | **real dirs, not linked** | owned by `~/src/claude-memory` |

Codex uses a different link shape. `~/.codex/skills/` stays a real directory so
Codex system skills and independently installed personal skills can coexist.
Every immediate directory (or directory symlink to `shared/skills/<name>`) under
`codex/skills/` is repository-owned and should be an individual symlink at
`~/.codex/skills/<name>`. `codex/AGENTS.md` is likewise linked to
`~/.codex/AGENTS.md`. Run `./codex-links.sh` to check that set and
`./codex-links.sh --apply` to create missing links or repair wrong symlinks. It
leaves extra live skills alone and refuses to overwrite a real file or directory.

Antigravity global customizations live under `~/.gemini/config/` (built-in
skills stay separate under `~/.gemini/antigravity-cli/builtin/`). Run
`./antigravity-links.sh` to check and `./antigravity-links.sh --apply` to link
`AGENTS.md`, `skills/` (whole dir, exposing `_shared/` and all 45 shared
skills), and `agents/` (whole dir) into `~/.gemini/config/`,
and to seed `~/.gemini/config/mcp_config.json` from the secret-free baseline
`antigravity/mcp_config.json` when missing or empty (`mcp_config.json` stays a
real per-machine file so local tokens/paths never enter this public repo).

`settings.json` is per-machine because it names machine-local tools (`rtk`, the MemPalace hook scripts, `~/.claude/hooks/cbm-*`) and Claude Code rewrites it. `plugins/known_marketplaces.json` is per-machine because it embeds per-user absolute paths (`/home/kostadis/…` vs `/home/kroussos/…`) and refreshed timestamps. The copies of both under `claude/` are reference baselines only and can drift from any live machine.

`skills/` and `agents/` are linked as whole directories, so a new skill written to `~/.claude/skills/<name>/` lands in this repo automatically. **Link `skills/` whole, never per skill**: per-skill links go stale on every pull that adds a skill, and miss `skills/_shared/`, which five skills read as `~/.claude/skills/_shared/…`. Claude Code also writes its own `skills/synced/` (claude.ai account skills) into the linked directory; `claude/.gitignore` hides it.

## The authored content

- `claude/CLAUDE.md` — the user's **global** Claude Code instructions, loaded into every session's context. This is distinct from the repo-root `CLAUDE.md` you are reading right now, which describes the dotfiles repo itself. Its last line is `@RTK.md`, an import of a file that **does not exist** in this repo or in `~/.claude/` — a dangling import inherited from an older machine. Either add `claude/RTK.md` or drop the line.
- `claude/settings.json` — a **reference baseline, not linked** (settings are per-machine on purpose; see the link set above) of the user-level settings: `model: sonnet`, `advisorModel: opus`, `effortLevel: xhigh`, `theme: dark`, `tui: fullscreen`, `permissions.defaultMode: auto`, the `frontend-design` plugin, and two independent hook families (below).
- `claude/skills/<name>/SKILL.md` — 48 user-invocable skills (45 symlinked from `shared/skills/`, 3 `claude-only`). See `skill-compatibility.json` and the catalogue below.
- `claude/agents/<name>.md` — custom subagent definitions (`kostadis-architect`, `ux-reviewer`).
- `claude/plugins/blocklist.json` — plugin blocklist, linked. `claude/plugins/known_marketplaces.json` is a reference copy only and is **not linked**: it embeds per-user absolute paths and Claude Code refreshes its timestamps, so linking it would flip `installLocation` between home directories and dirty the working tree on every refresh.

**Not authored, not touched:**
- `claude/plugins/marketplaces/claude-plugins-official/` is a **vendored mirror** of the upstream Anthropic plugin marketplace. Do not hand-edit. The live copy at `~/.claude/plugins/marketplaces/` is a separate real directory that Claude Code auto-updates — it is deliberately *not* symlinked to the repo, because auto-refresh churn would overwhelm git. The repo's snapshot will drift behind; refresh it as a separate chore if needed.
- Ephemeral runtime data (`backups/`, `cache/`, `history.jsonl`, `projects/`, `sessions/`, `plans/`, etc.) is listed in `claude/.gitignore` and stays in `~/.claude/` as real files, not symlinks.

### Hooks — a tracking gap

`settings.json` wires up two unrelated hook families:

- **`cbm-*`** (`PreToolUse` on `Grep|Glob`, `SessionStart`, `SubagentStart`) — the codebase-memory discovery gate and session reminders. The scripts live in `~/.claude/hooks/` and are **not tracked in this repo**. `settings.json` therefore references executables a fresh checkout will not have, and the hooks fail silently when they are missing. Track `claude/hooks/` if these matter.
- **`Stop` / `PreCompact`** — MemPalace diary checkpoints, at `$HOME/src/Mempalace/hooks/`. Note the capital `M`: an earlier version of this file pointed at `$HOME/src/mempalace/`, which does not exist on a case-sensitive filesystem, so both hooks silently no-op'd. Keep the capitalisation.

## Memory is NOT managed by this repo

Per-project auto-recall memory (`~/.claude/projects/<slug>/memory/`) and user-level memory (`~/.claude/memory/`) are owned by a **separate repo, `~/src/claude-memory`** ([github.com/kostadis/claude-memory](https://github.com/kostadis/claude-memory)), which syncs them across all machines via `~/.claude/bin/sync-memory.sh` on a 30-minute cron. Do not symlink memory into this repo — it would be tracked in two places at once.

How that repo works:

- Each machine owns exactly one namespace, `machines/$(hostname)/`, and writes only there — so no two machines can clobber each other.
- `bin/sync-memory.sh` pushes the local `~/.claude/memory/` and every `~/.claude/projects/*/memory/` into that namespace, then **union-merges** every *other* machine's namespace back into the live tree (`rsync --update`, never `--delete`; `MEMORY.md` is dedup-unioned line by line). `--pull-only` imports without touching origin.
- Deletion is a two-phase consensus protocol, not an rsync side effect: `--mark-delete <path>` records intent in `machines/<host>/deletions.wal` and removes the file locally; `bin/reap-deletions.sh` only truly removes it once **every** machine has marked it.
- `machines/<hostname>/slugmap` rewrites inbound project slugs. This matters here because the other machines (`MyDell2024`, `SiliconValley`) run as user `kroussos` while this one (`Linux-Alien`) runs as `kostadis`, and the campaign trees sit at different paths. Without the map, foreign memory lands under slugs this machine never opens. Unmapped slugs are dropped (`* skip`), so **adding a new project tree means adding a slugmap line** or its memory silently never loads.

`claude/memory/` used to be tracked here as well. That made mytools a second authority: the copies drifted, and the cron wrote foreign machines' files into this working tree through a symlink. Those files have been deleted and `memory/` is now listed in `claude/.gitignore` — **do not re-add it.** Memory belongs to `claude-memory`; this repo owns config, skills, and agents.

## Skills catalogue (`claude/skills/`)

48 skills, all named below (45 canonical under `shared/skills/`, 3 `claude-only`). Most support the D&D campaign pipeline in the user's `CampaignGenerator` and `campaigns` projects; a few are infrastructure. They are independent of each other except where noted (`batch-chapters` and `session-doc-run` orchestrate stage skills).

**Session pipeline, in rough order of use** (gm-assist → session summary → scene extractions → narration, with a human gate between stages):

- `campaign-prep` — loads the four grounding docs (campaign_state, world_state, planning, party) before session prep.
- `batch-chapters` — orchestrates one or more campaign chapters through a requested range of the post-recording pipeline with inventory, isolated per-chapter subagents, per-stage review pages, all-or-nothing apply, and a durable run ledger.
- `gmassist-precheck` — pre-extraction pass over gm-assist + VTT, before any per-scene extraction.
- `session-doc-run` — drives the whole `session_doc` pipeline (enhance_summary → scene_extract → sd_narrate → assemble) with a human gate between stages, and builds the two inputs nothing else produces: a display-name-labelled VTT, and a session-local `players.yaml` when one player covered an absent player's PC. The individual stages below can also be run alone.
- `remove-recap` — removes the previous-chapter recap that opens a recording, so it is not narrated twice. Scoped to the first scene, where the recap always lives; rescues GM asides and this chapter's bookkeeping before anything is cut. Cheapest before `scene-extract`.
- `scene-extract` — runs `scene_extract` over a session VTT when one person voices several PCs: builds the voicing map, picks an attribution strategy at a human checkpoint, then hands back a speaker-attribution review queue.
- `enhance-summary` — generates the Stage 1 enhanced `session-summary.md` through CampaignGenerator's installed `enhance_summary` CLI (never a hand-written substitute), then verifies its quoted dialogue against the generation VTT with `sd_verify_quotes`. Guards the destination against silently overwriting a reviewed summary. `session-doc-run` is the whole-pipeline version; this is the single stage.
- `chapter-summarise` — the no-recording branch: builds `session-summary.md` straight from chapter *prose* (one frontier-tier writer per chapter — never a small/fast/lite tier), then gates every output on a deterministic verifier the GM reviews — never the model's self-report.
- `chapter-enhance` — the other no-recording branch, and the mirror of `chapter-summarise`: *expands* a chapter into the full session-summary schema instead of compressing it, with every claim machine-traced to the source (quoted fragments must appear verbatim, proper nouns must exist in the chapter, later-session facts count as leaks). Source typos become a fix-at-source queue, never a silent correction.
- `consistency-check` — checks one session document against the campaign's context files.
- `staged-consistency` — runs the check at *every* pipeline boundary with a human-review gate between stages.
- `session-summary-consistency` — quote-level check on `scene_extractions_new/`; flags VTT transcription errors in verbatim quotes.
- `voice-smooth` — renders verbatim quotes into readable in-voice prose (`scene_extractions_smoothed/`), guard-railed by each character's voice file.
- `no-mech` — strips table mechanics (die rolls, DCs, VTT and quest-log operation, rules Q&A, scheduling) out of the *smoothed extractions*, then re-narrates the affected scenes. A GM checkpoint on every scene, because which quotes count as roleplay is a scope decision. Run before `sd_narrate`; the sibling `scrub` fixes residue that already reached the narration.
- `voice-critic` — flags generic prose and voice drift in generated narration.
- `scrub` — propose→review→apply removal of mechanical residue (DC/AC/HP, table-speak) from finished narration. Deliberately human-gated: it replaced an autonomous LLM pass after that pass stripped spell names (CampaignGenerator issue #151).
- `dialogue-edit` — reviews dialogue in *finished* narration against its reviewed extraction and declared voices, so players recognise their own speech. Every wording change needs a per-scene GM ruling; a deterministic helper freezes the exact spans and applies only what was approved, to a separate revision. Runs after `scrub`, before the final `voice-critic` gate. Contrast `voice-smooth`, which smooths the extraction *upstream* of narration.
- `campaign-chapter-review` — reviews a finished narrative chapter as canon-bearing fiction rather than generic prose, loading per-campaign canon, party state, planning pressure and voice files first. Edits to a new sibling file unless told otherwise.

**Narration inputs:**

- `voice-file` — per-character voice notes for `session_doc.py`.
- `voice-examples` — per-character style examples, so narrators sound distinct.
- `style-examples` — campaign-level style references.
- `fable-narration` — writes the whole POV-rotating `session-summary-fable-doc.md` in one pass from `scene_extractions_smoothed/`, with the recurring `voice-critic` findings baked in as up-front constraints instead of fixed afterwards.

**Entity and canon management:**

- `registry-cleanup` — audits and repairs a registry that has recorded transcription garblings as aliases. Enforces the rule that an alias is an approved canonical alternate name, never a misspelling; every removal, merge and rename is GM-confirmed.
- `entity-triage` — rules on the UNKNOWN-surface-form queue from `registry.py triage-candidates`; writes to `docs/entity_registry.yaml`.
- `ensemble-alias-review` — resolves undecided alias groups with campaign-lore context, one at a time.
- `ensemble-type-merge` — merges dossiers for one entity extracted under multiple `(type, subject)` keys.
- `dossier-merge` — retirement notice that points to the reviewed NPC lineage and publication workflows.
- `summary-native-npc-delta` — updates summary-native NPC dossiers from one newly reviewed chapter instead of rescanning the campaign: carries published history forward byte-for-byte, appends only material new facts, drafts dossiers for newly established NPCs, and publishes through native verification, a GM review and exact-draft signoffs.
- `grounding-refresh` — refreshes a campaign's `world_state`, `campaign_state`, `party`, and `planning` documents from structured session summaries (full rebuild or bounded incremental chapter delta) through GM review and publication gates.
- `corpus-gaps` — scans a mneme-declared campaign for readable files missing from `.mneme/corpus.yaml`, walks rulings (add, new kind, rule out, defer) with the GM, and refreshes/prunes the palace.
- `module-inventory` — extracts a proper-noun inventory from a module's source (prose bible or 5etools JSON).
- `mempalace-campaign` — points to `mneme mp bringup` for campaign search.
- `campaign-recall` — answers a question from the session summaries via zvec-grep, returning verbatim source with provenance instead of paraphrase. Supplies the two things vector search structurally cannot: chronological order (from the `NNN[a]-` filename prefix, which is not in the embeddings) and the ability to report that something is *not recorded* — the absence check is verified against a positive control, because a broken one fails toward a confident false negative.

**RPG book tooling:**

- `pdf-table-markdown` — converts an rpg-lib PDF to Markdown with indra-ocr, and for roll-table books merges in `pdftotext -layout` via `pdf-translators/converters/layout_table_merge.py` so die numbers stay on their entries. Checks the library for duplicate copies first; deterministic, gated on word-for-word checks; per-book patches live in `~/src/homebrew-private`.
- `table-book-cli` — turns a random-table book into a mytools CLI generator the way `dde-npc/` and `oracle/` were built: deterministic `extract.py` → `tables.json` in `~/src/homebrew-private` (never the public repo), structure from the book's own index, errata recorded not matched around, the book's worked example as the acceptance test.

**Transcripts:**

- `audio-to-vtt` — re-transcribes a session's Zoom `.m4a` into a more accurate VTT via faster-whisper on the DGX Spark, anchored on the campaign's proper-noun vocabulary.
- `vtt-spell-pass` — applies the known-misspellings glossary to Otter/Zoom VTTs and prompts on unrecognised proper nouns.
- `transcript-rebuild` — repairs the split-brain case: one file has correct timings, another has correct speakers, neither has both (`*.speakers.vtt` carrying fabricated timestamps; Zoom's live export flipping speaker mid-sentence and shredding one person across three labels). Decides which file is the timing authority and which the speaker authority, transfers labels onto real cue boundaries by token alignment, and strips Whisper's silence hallucinations before anything downstream sees them.
- `speaker-attribution` — puts trustworthy names on a recording, in two cases: transcripts with no usable attribution (the single-room case — one microphone, so Zoom labels every cue with the host and the editor emits anonymous clusters), and transcripts whose real names are a voice-profile *guess* known to be wrong, where the job is auditing an existing name→voice mapping. Verifies first that each transcript belongs to the recording beside it, because filenames lie.
- `speaker-attribution-text` — last-resort attribution when audio and the speaker-labelled export are both gone: infers labels by reading the conversation in context and comparing labelled transcripts of the same people from other sessions. Output is explicitly *inference*, carries per-cue confidence and provenance, and is written losslessly to a new file. Use `speaker-attribution` instead whenever audio or acoustic turns exist.

**Infrastructure:**

- `codebase-memory` — structural code queries against the codebase knowledge graph (`claude-only`).
- `review-pages` — builds paginated exact-text review pages with Clef score groups, inline decisions, explicit original/baseline choices, audio evidence, and saved progress.
- `tailscale-publish` — publishes an existing local HTML review page over a private Tailscale-only capability URL and keeps the server available for review.
- `spark-status` — loads current DGX Spark models, endpoints, ports, containers into context.
- `spark-status-conform` — reconciles live Spark state against `current-setup.md` and resolves the drift.
- `cognee-quickstart` — Cognee project setup and troubleshooting.
- `drive-consolidate` — interactive merge of near-duplicate drive-tagger categories.
- `drive-consolidate-links` — the same treatment for drifted file-to-file *link relations*, one relation family at a time. Never auto-merges directional antonyms.

A recurring design principle across these: **the LLM proposes, the human rules, a deterministic step applies.** `scrub`, `entity-triage`, `ensemble-type-merge`, and `module-inventory` all separate a regex/deterministic candidate pass from an LLM description pass from a human confirmation gate. Preserve that separation when editing them — collapsing it is what caused issue #151.

## Agents (`claude/agents/`)

- `kostadis-architect.md` — forensic architectural review using the Kostadis Doctrine (Split-Brain, Optimistic Lies, Fragmented State, Infrastructure Proxy anti-patterns). Invoked via the `Agent` tool with `subagent_type: "kostadis-architect"`.
- `ux-reviewer.md` — UX analysis agent for web frontends. Reads Vue/React/HTML source and produces a structured report with dimension scores and prioritised findings.

Agent files use Claude Code's subagent frontmatter format (name, description, tools, model). Edit in place; they are picked up on the next session.

## Working on skills

- **Canonical location:** Author portable skills once under `shared/skills/<skill-name>/SKILL.md` and symlink them into `claude/skills/`, `codex/skills/`, and `antigravity/skills/` (whole-directory symlink `../../shared/skills/<name>` by default; real directory with per-entry relative symlinks on Codex when carrying a `codex_only` overlay such as `agents/openai.yaml`). Register new skills in `skill-layout.json` and `skill-compatibility.json`.
- **Portable frontmatter & zero leakage:** Canonical shared `SKILL.md` files use only `name` and `description` in YAML frontmatter (keep `description` specific, trigger-word-rich, and free of `<`/`>` angle brackets for Codex validation). Use `$SKILL_ROOT`, capability verbs, role-based model tiers, and `--save local` + `serve_review.py` / `review-pages` per each harness's `## Harness Runtime Mapping` rather than hardcoding harness paths or vendor tool names.
- **Helper scripts:** Deterministic helpers live beside `SKILL.md` in `shared/skills/<name>/` (or under `shared/skills/_shared/`). Keep script CLI contracts and skill prose in sync when changing either.
- **Validation & tests:** After any skill or layout change, run `./check-skill-sync.sh` (validates canonical symlinks, `skill-compatibility.json`, and the harness-leakage linter), `python3 -m pytest tests/ -q`, `bash tests/test-codex-links.sh`, `bash tests/test-antigravity-links.sh`, and any affected skill pytest suites under `shared/skills/*/tests/` and `shared/skills/_shared/*/tests/`.
- **No build step:** Because harness skill directories symlink into this checkout, edits take effect the next time a harness loads the skill.
