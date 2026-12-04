---
name: staged-consistency
description: Run consistency checks at every LLM-pipeline boundary (gm-assist → session-summary → scene extractions → narration) with a human-review gate between stages. Use when the user invokes /staged-consistency [session-dir] and wants the multi-stage check rather than a one-shot. Prevents fix-propagation drift where stale per-scene quotes silently re-inject errors into the next narration run.
tools: Bash, Read, Write, Edit, Glob, AskUserQuestion, Agent, Skill
---

# Staged Consistency

Run the multi-stage consistency check pattern documented in `$CAMPAIGNS_ROOT/STAGED_CONSISTENCY_HOWTO.md` (`$CAMPAIGNS_ROOT` defaults to `~/src/campaigns`). The pattern: a `check_consistency.py` run gated by a human-review/fix cycle at each LLM extraction boundary in the session-doc pipeline — gm-assist, session-summary, scene extractions, and (optionally) the final narration.

The point of this skill is to **catch verbatim transcription errors before they reach the narrator**. A single late-stage check misses the per-scene-quote layer, which is the layer that silently re-injects errors into every subsequent narration run. See `STAGED_CONSISTENCY_HOWTO.md` for the rationale.

**Keep each ruling's target layer explicit.** A native human speaker label does not settle which PC voiced a line; a summary-only naming choice does not amend the tape or the registry. State persistent facts as current-session or previous-session facts, and distinguish plans from completed actions and impressions/claims from established outcomes. Carry an unresolved source discrepancy as a note, with the exact evidence and scope, rather than silently rewriting an earlier layer. Batch application and resume rules are in `~/.claude/skills/_shared/batch-chapters/BATCH.md`.

**Where this sits:** phase 0 runs after `/vtt-spell-pass` and **before** `enhance_summary` (it checks the spec the enhancement renders from); phase 1 runs on its output, before `/remove-recap` and `/scene-extract` (together they supersede `/gmassist-precheck`); phase 2 after `/session-summary-consistency`; phase 3 on the final selected narration. Full order: `~/src/CampaignGenerator/docs/design/SkillPipelineOrder.md`.

## This skill is an orchestrator, not a second implementation

Every stage below runs the **full `/consistency-check` workflow**. That skill owns the method — context selection, the script's failure modes, VTT adjudication, the triage rules, the manifest. This skill owns only the *staging*: which artifact, in what order, with a human gate between each.

**Do not shortcut the delegated workflow.** In particular these `/consistency-check` steps are REQUIRED and apply at every stage:

| Step | What it is | Why staging makes it more important, not less |
|---|---|---|
| 0 | Campaign corpus | Resolve session summaries, grounding, party and prep through Mneme before reading campaign context. |
| 2 | Config resolution | The only valid config is `<campaign>/config/config.yaml`, always passed with `--config`; anything else is a STOP. Get it wrong once and every stage fails, or checks the wrong campaign. |
| 2.5 | Prep discovery + tiered choice | Prep is what catches transcription errors — the entire reason this skill exists. |
| 3 | Campaign-standard context set | See below. Staged runs it N+3 times; a dropped source is dropped N+3 times. |
| 4.7 | VTT adjudication | Stage 2 is *made of* verbatim quotes. The grounding docs are structurally blind to them; only the tape settles a quote. |
| 4.5 + 6 | YAML manifest (sources + rulings) | With many stages, the manifest is the only record of what was ruled where. |

Read `/consistency-check`'s SKILL.md before the first stage and keep its guidance in play throughout. When it and this file disagree on *method*, `/consistency-check` wins; this file only overrides on *sequencing*.

## When to use this skill vs. the others

- `/consistency-check <file>` — one-shot check on a single file. Use when you already know which document needs checking.
- `/gmassist-precheck [session-dir]` — covers stage 0 → stage 1 only (gm-assist enrichment + check). Use when you only want the cheap pre-extraction pass.
- `/staged-consistency [session-dir]` — **this skill**. The full pipeline with checks at every boundary. Use when you're preparing a session-doc you'll share with players, or when a prior narration run produced output that doesn't match prep.
- `/session-doc-run [session-dir]` — the *runner*, not a checker. Use it when the inventory in step 0 finds the artifacts don't exist yet; it produces them stage by stage, then hand back here.

## Workflow

### 0. Locate the session and inventory the run

If the user passed a path argument, use it. Otherwise:
- Run `pwd` to confirm CWD is a campaign workspace (contains `docs/`, `summaries/`, `config/config.yaml`).
- List recent session directories: `ls -t summaries/ | head -10`
- Ask: "Which session — pass the path under `summaries/` (e.g. `summaries/20260512`)?"

**Do this inventory FIRST — before the review-mode question, before config, before prep discovery — and tell the user the shape of the run before spending anything on it.** A session that has only `gm-assist.md` — no `session-summary.md`, no scene extractions, no narration — is not a staged run at all; it is one `/consistency-check` with extra ceremony, and the user should get to decide whether that is what they want. Phandalin ch08 (2026-09-03) was exactly this: the pipeline had never been run, so Stage 2 — the load-bearing stage, the entire reason to prefer this skill over a one-shot — had nothing to check.

Determine which stages exist:

```bash
SESSION=<session-dir>
ls "$SESSION"/gm-assist-update.md "$SESSION"/gm-assist.md 2>/dev/null
ls "$SESSION"/session-summary.md 2>/dev/null
ls "$SESSION"/scene_extractions{,_new}/0*.md 2>/dev/null | grep -v ".prev\|.reviewed\|.scaffold"
ls "$SESSION"/narration/enhanced_sections.md 2>/dev/null
ls "$SESSION"/narration/*.md 2>/dev/null   # final narration if generated

# and the three things that tell you what already ran, and from what:
cat  "$SESSION"/.cg/activity.jsonl 2>/dev/null      # stage, rc, and the OUTPUT paths
ls   "$SESSION"/consistency_report_stage*.md 2>/dev/null
cat  "$SESSION"/consistency_*stage*.sources.yaml 2>/dev/null        # <- the RULINGS live here (step-8 and report-stem names)
ls   "$SESSION"/logs/*_enhance_summary.md 2>/dev/null
```

⭐ **Filenames vary.** The stage-0 artifact is often not called `gm-assist.md` — a
GMAssistant export lands as `session_<date>_session_<date>.md`, and the enhance
output as `session_summary.md` rather than `session-summary.md`. The scene
extractions land in `scene_extractions/` or `scene_extractions_new/`. Do not
conclude a stage is missing from a failed `ls` — check the directory listing
itself.

⭐ **Check the input mtimes before checking anything else.** `ls -t` on the stage
files tells you whether stage N was generated from *corrected* stage N-1 input or
from the pre-review version. If the extract ran before the stage-1 fixes landed,
every ruling you already applied is absent downstream and the run is a re-do, not
a new stage. Say which it is in the opening message. **`.cg/activity.jsonl` names
the real paths** and is the fastest way to learn which file feeds which; confirm
the mapping with the user before checking anything.

**Resolve campaign context before checking the roster or selecting evidence.** Set `CAMP` to the absolute campaign workspace Mneme owns. The directory inventory above selects this run's inputs and derived artifacts.

```bash
CORPUS=$(python3 ~/.claude/skills/_shared/corpus/corpus_files.py --campaign-dir "$CAMP" \
  grounding party prep summaries) || exit 2
printf '%s\n' "$CORPUS"
```

Use the returned kind, trust and absolute path rows for campaign context. If Mneme refuses, surface its diagnostic and stop before running a check. Report missing corpus entries through `/corpus-gaps`. The selected session's pipeline artifacts, transcripts, manifests, activity log and immediate upstream inputs remain scoped to that session. When a stage artifact is also a declared summary, use its declared path for historical corroboration.

Keep the TOC for the config check and the approved context list. If the delegated check refreshes its TOC at a later stage and an approved path is absent, stop and resolve that discrepancy before continuing.

**Also inventory the transcripts, and check which carry speaker labels** — `/consistency-check` step 4.7 needs one at every stage, and Stage 2 cannot be done properly without one:

```bash
ls -la "$SESSION"/*.vtt "$SESSION"/*.md
grep -oE '^\*\*[a-zA-Z][a-zA-Z ._-]{1,30}:\*\*' <candidate>.md | sort | uniq -c | sort -rn
```

Prefer `*.retranscribed.cleaned.vtt` for wording questions and a speaker-labelled source — a Zoom `.md`, or the raw `*.transcript.vtt` real-name labels — for attribution questions; `/consistency-check` step 4.7 has the rule that attribution is never settled from a summary. Load `zoom-summary.md` too if the session has one, and use it the way step 4.7 says: a dropped-beat cross-check, zero evidence on "who". Count distinct speakers against the party: **a missing player means someone else ran their PC all session**, which is the usual root cause of attribution collapse — see `/consistency-check` step 4.7.

**Check for prior `*.sources.yaml` manifests in the session dir and read them.** They record what was already fixed, what the GM ruled, and what is still `OPEN` in `carry_forward`. Treat their claims as hypotheses, not settled facts — re-verify any your findings touch.

**If a `consistency_report_stage*.md` already exists**, a prior run checked that
stage. Read it, then ask the user whether to re-check it or take it as settled. If
settled, its findings become the **propagation checklist** for step 7 — verify each
prior ruling actually landed rather than re-deriving it.

⛔ **Read the `.sources.yaml` companion BEFORE you build a single card or table
row.** The `.md` holds the *findings*; the stage's `.sources.yaml` (named `consistency_stage<N>_*` per step 8, or `consistency_report_stage<N>_*` by older runs) holds
`resolution.gm_rulings_this_run`, `resolution.applied` and
`resolution.open_items` — the GM's actual words, and any item a prior stage left
open. A finding whose subject already carries a GM ruling is **not** a fresh
question, and asking it as one invites the GM to reverse themselves without
knowing they are doing it.

> **Before presenting any finding, grep the rulings logs for its subject.** If a
> prior ruling exists, the card or row must quote it and say plainly that
> approving reverses it. If it exists and *contradicts* what the documents now say,
> do not present it as a finding at all — surface it as an open conflict and let
> the GM settle it with both sides in view. See the Ch 65 case in Notes.
>
> **And when a prior ruling looks wrong, check the rule before calling it wrong.**
> The Ch 65 miss was not only that a settled question got re-asked — the audit was
> confident about RAW while reading the wrong edition, twice (`/consistency-check`
> step 5).

Tell the user which stages were found and what will be checked. Some sessions may be partial. Run the check on whatever exists; don't try to generate missing artifacts (that's the pipeline's job, not this skill's).

**A stage that did not run did not pass, and the final summary must say so in those words.** The failure mode is a closing summary reading "Stages 0-3 complete, 13 issues, all resolved," which is true of every stage that ran and dangerously false about the three that didn't. Write `Stages 1-3: NOT RUN — no artifacts exist` and put it in the manifest as its own `carry_forward` item with `status: OPEN`, naming Stage 2 specifically. Then recommend the pipeline run and a re-invocation, rather than implying the session has been cleared.

When only Stage 0 exists, offer the choice explicitly rather than defaulting: run Stage 0 alone; run Stage 0 plus a hand VTT sweep of whatever attribution is most at risk; or stop and run the pipeline first.

### 1. Choose the Stage 2 call shape; review delivery follows the count

Once the inventory is in, one `AskUserQuestion`, asked every run (do not remember a default):

> **Stage 2 call shape — grouped or per-scene?**
> - **Grouped** — every scene in one `check_consistency.py` call, findings ruled on one review page for the stage (step 5).
> - **Per-scene** — one `/consistency-check` per scene, gated scene by scene.

Where the rulings are made is **not** a question; it follows the count, per stage:

- **3 or fewer** pending questions/approvals → ask them in chat (`AskUserQuestion`, or the "Going 1x1?" walk).
- **More than 3** → a Tailscale review page for that stage (see **Review page** below). Never a claude.ai Artifact.

The severity table is always presented in chat — it is the at-a-glance summary — whichever route the rulings take.

### 2. Locate the script, resolve config, and choose prep

**Locate the script; don't assume the path.** It lives at `<repo>/session_doc/check_consistency.py` (it moved out of the repo root), and the repo may be `~/CampaignGenerator` **or** `~/src/CampaignGenerator`. There is also an installed console script, `check_consistency`. `ls` before building any command.

**Validate the config here against the grounding paths resolved in step 0.** Run `/consistency-check` step 2's preflight and pass `--config <abs campaign>/config/config.yaml` at every stage. A misplaced config, unresolvable document paths or a missing registry is a STOP to report, never something to work around. Settle this before stage 0 — a config mistake repeated across every stage is the most expensive error this skill can make.

#### Prep discovery — delegate to `/consistency-check` step 2.5, do not use a shortened version

Run that step against the declared paths. Date-bound the prep search, check for matching beats and handouts, and present the HIGH/MEDIUM/LOW choices via `AskUserQuestion`. A declared empty prep kind supports a prep-less run.

Let `/consistency-check` own the per-file character counts, tier subtotals, and
choice totals. Do not recreate or shorten that calculation here. Hold the
approved `prep_selection`—tier, exact files, per-file counts, and prep-only
`total_chars`—and reuse it unchanged at every stage.

**Ask explicitly and do not proceed without an explicit answer.** If the user says `none` — or prep genuinely does not exist for this session — run anyway and record `session_prep_used: false` with the reason in every stage's manifest.

For a backfilled chapter, match the session to a declared summary using its date and distinctive events. Chapter numbers can drift after renumbering. Use reviewed session summaries for campaign history and the selected session's transcript for what happened at the table. If the session has no declared summary, report the gap and adjudicate against the available session evidence. Keep campaign-bible chapter splits out of the review context.

Hold the resolved prep list in the conversation. **Discover once, reuse at every stage** — that is the one thing this skill legitimately does differently from N independent `/consistency-check` runs.

#### The campaign-standard context set — present at EVERY stage

Per `/consistency-check` step 3, the registry is auto-loaded as authoritative canon. The remaining sources go in a single `--context` flag (`nargs="+"` — a second flag silently overwrites the first):

- `docs/entity_registry.yaml` — auto-loaded canonical entities, aliases, `distinct`, and `rejected_aliases`; do **not** pass the raw YAML through `--context`.
- The PC roster selected from the declared `party` paths in step 0.
- `notes/vtt_transcription_corrections.md` — the wrong→right ASR glossary. Literally a table of the errors this skill hunts.
- `notes/vtt_known_additions.md` — names confirmed real but not yet promoted to the registry.

Pre-read the glossaries while building the tiers; they routinely surface findings outright.

### 2b. The verbatim sweep — run this on every prose document, before the LLM check

A deterministic pass that catches what an LLM reviewer reads straight past:
inline quotes spliced from two moments minutes apart, and quotes completed with
words nobody said. It complements `sd_verify_quotes` (steps 4 and 5), which checks
only `> "…"` blockquotes — this checks the inline `"…"` quotes in prose that
`sd_verify_quotes` skips.

```bash
python3 ~/.claude/skills/staged-consistency/verify_quotes.py \
  --doc "$SESSION/<artifact>.md" --vtt "$SESSION"/*.transcript.cleaned.vtt
```

It prints every quoted span whose text is not contiguous in the transcript. Expect
false positives from deliberate stutter-smoothing — **each hit is a lead, not a
finding.** Open the transcript at that point and decide. It answers *were these
words said*, **not** *who said them* — attribution is still a speaker-label
question (`/consistency-check` step 4.7).

⛔ **Do not hand-roll this with `grep`.** A grep over the raw `.vtt` fails on every
quote that crosses a cue boundary, because the cue index and timestamp line sit
between the halves — you get a page of false positives and stop trusting the
output. The script strips to cue text first, then joins.

## Report format (mandatory at every stage)

After each stage's check, **always** present findings as a severity-ranked table before asking about fixes:

```
● Stage N complete — M issues in <filename>. Going 1x1?

  Quick preview:

  ┌─────┬──────────┬──────────────────────────────────────────────────────┐
  │  #  │ Severity │                        Issue                         │
  ├─────┼──────────┼──────────────────────────────────────────────────────┤
  │ 1   │ Critical │ <one-line description>                               │
  │ 2   │ Moderate │ <one-line description>                               │
  │ 3   │ Minor    │ <one-line description>                               │
  │ 4   │ Trivial  │ <one-line description>                               │
  └─────┴──────────┴──────────────────────────────────────────────────────┘
```

**Severity rubric:**

| Level | Meaning |
|---|---|
| **Critical** | Contradicts established canon (NPC fates, event timing, faction state, established mechanics); would cause player confusion or DM embarrassment if it reaches narration. Must fix before narrating. |
| **Moderate** | Framing drift — what happened is right but characterised wrongly; wrong kill attribution; characterisation that conflicts with the voice file; missing context that changes meaning. Should fix before narrating. |
| **Minor** | Misspelling of a proper noun, wrong pronoun, single-word transcription error, inconsistency within the same document. Easy to fix; fix before narrating. |
| **Trivial** | Stylistic quirk, table-chatter artifact, item you flagged as "leave as-is" in a prior stage, or flavour call that is defensible either way. Surface but do not push. |

Sort by severity (Critical first). Number issues sequentially across the whole table.

**Severity ranks findings; it does not rule on them.** `/consistency-check` step 5's false-positive filters and its canon-judgment rule still apply underneath — a **canon-judgment** finding (a new fact no doc establishes, or a beat that contradicts prep because play diverged) is the user's call regardless of how severe it looks. Mark those in the table (e.g. `Critical · GM ruling needed`) and never auto-apply one. Run step 5's false-positive filters — table rulings that outrank the PHB, module-vs-table vocabulary, backfilled-chapter anachronism, the report pointing at the wrong half of a contradiction — **before** anything reaches this table.

**Never auto-advance on a zero count from the banner.** `check_consistency.py` counts the literal string `**Location**`, but models routinely emit `**Location:**`, so `No issues found.` is an unreliable false negative while the body lists a dozen issues. Derive your own count from the saved report the way `/consistency-check` step 4 does: the finding delimiter changes from run to run, even for the same stage on the same campaign, so no single pattern is safe. `grep -c "^### "` can return a confident 0 on a report with twelve findings, and `^- \*\*` can return 48 against 12. Run every candidate pattern, read enough of the body to see which one matches, and record the delimiter you counted. Advance automatically only when *your* count is zero and you have read the body. (A grouped Stage 2 report counts differently — see step 5.) Likewise, if `--backend claude-code` printed an auto-continuation warning, inspect the report for a seam before believing any count.

### Review page (more than 3 rulings at a stage)

Chosen by the count rule in step 1. Replaces the "Going 1x1?" adjudication at that stage. The
severity table, the stage order, the fix-propagation pass and the final summary
are all unchanged. Full contract: `~/.claude/skills/_shared/review-artifact/CONTRACT.md`;
serving and lifetime rules: `~/.claude/skills/_shared/review-artifact/SERVING.md`.
For more than one chapter at a time (a general-purpose agent and a page per chapter, plus read-back, all-or-nothing apply and manifest), use `/batch-chapters`; its mechanics are in
`~/.claude/skills/_shared/batch-chapters/BATCH.md`.
It pays off most at Stage 2's normal scale — 8–10 scenes, 5–15 findings each,
60+ findings total — where a chat 1x1 walkthrough is exhausting for both sides
(Phandalin Ch. 3, 2026-08-17: a 64-finding, 8-scene Stage 2).

**Do not publish claude.ai Artifacts for these pages.** Serve them on the tailnet through `/tailscale-publish` with the shared decision server.

#### One page per stage — never one end-of-run page

This is the whole point of the staged pattern: a stage-1 error ruled on now is
fixed in one file, and stage 2 runs on corrected input instead of copying the
error forward. Do not collate all stages into a single end-of-run page — that
gives up the gate the skill exists for.

Sequence per stage: run the check (at Stage 2 grouped, the grouped call — step 5) →
VTT-adjudicate every finding exactly as you would 1x1 (still required) → present
the severity table in chat → build the items → render → serve → **stop** → the save
comes back → read back → apply → **then** start the next stage.

⛔ **Every file is per stage: items, page and decisions.** A later stage must never
overwrite the question an earlier stage asked — that card text and its evidence is
what step 9's `consistency_report_stage<N>_*.md` is written from, and what step 0
of the *next* run reads to avoid re-asking a settled question. Neither the applied
diffs nor `decisions_stage<N>.json` can reconstruct it. (Phandalin Ch 50,
2026-08-28: stages 0 and 1 had to be rebuilt from diffs and the GM's saved notes;
the card wording was unrecoverable.) Give each stage its own `reviewId`
(e.g. `<chapter>:stage-<N>`).

**At most 100 decision items per page.** Above that, split the stage's queue into
pages, each with its own review ID, exact item subset and decisions file, covering
every item exactly once (SERVING.md).

```bash
REVIEW=~/.claude/skills/_shared/review-artifact
python3 "$REVIEW/build_review.py" --save local \
    --in  <session-dir>/staged_review/review_items_stage<N>.json \
    --out <session-dir>/staged_review/review_stage<N>.html
python3 "$REVIEW/serve_review.py" \
    --page  <session-dir>/staged_review/review_stage<N>.html \
    --items <session-dir>/staged_review/review_items_stage<N>.json \
    --out   <session-dir>/staged_review/decisions_stage<N>.json \
    --host <current tailscale IPv4> --port <port>
```

Follow `/tailscale-publish` for the bind address, process lifetime (run it in the
background, or a managed service for a long review; reuse a healthy existing
review server) and diagnostics. GET the capability URL once to confirm it serves
and shows **Save to VM**, give the GM that URL, and keep the server running until
the save is read back.

Every card follows the review-artifact **Card standard** (`CONTRACT.md`): the exact before → after goes in `edit`, which renders first in bold, and every card you are not confident about carries your pick in `guess`/`guessWhy`.

**Audio evidence.** When a ruling depends on uncertain recorded wording and the
matching audio is available, put an inline original-audio player on that card
(the GM preferred this layout in Hillsfar chapter 38). Follow
`~/.claude/skills/_shared/review-artifact/AUDIO.md` for the clip, the
transcript/ASR comparison, provenance, and the unchanged decision gates.

**How the save reaches you.** The GM presses **Save to VM**, which writes the
validated decisions file, and then tells you they are done. Fallbacks: they paste
the exported JSON, or point you to the downloaded file. **Never poll**, and never
infer a save from a page load, the HTML or decisions file's existence or mtime, or
browser storage.

Validate the export before applying anything:

```bash
python3 "$REVIEW/read_decisions.py" \
    --in  <session-dir>/staged_review/decisions_stage<N>.json \
    --items <session-dir>/staged_review/review_items_stage<N>.json
```

It exits non-zero on an unsaved, stale or foreign export — stop there. Then apply
the approved fixes, take every `discuss` item into one grouped chat pass, carry
unmarked ids forward as unresolved, and only then advance to the next stage. A
"done" message triggers read-back; it does not approve unmarked cards.

Set the `eyebrow` to `<campaign> · <chapter> · stage N — <filename>` so the GM
can tell which stage they are looking at.

#### What is auto-applied, footer only

- **Trivial**, per the rubric — surface but do not push. List them; do not ask.
- Unambiguous corrections with exactly one right answer: a two-word factual
  correction, or a proper-noun spelling already settled in the glossary or the
  entity registry.

Everything else — every Critical, Moderate and Minor needing a judgement —
becomes a card. So does **any real-name scrub in a speaker label**: it asserts
who said the line, which is an attribution change (`/consistency-check` step 5),
not a mechanical fix. Name the auto-applied count and the files touched in the
`footer`.

#### Card shape

Reuse the finding's table number as the id (`s1-03` = stage 1, finding 3) so
the shell table and the page line up.

```json
{ "id":  "s1-03",
  "t":   "Manshoon in person, or a simulacrum?",
  "y":   "Edit <code>entity_registry.yaml:2361</code> to drop “appears as Manshoon’s Simulacrum.” The recap and both grounding docs are correct; the registry is the stale side.",
  "n":   "He was a simulacrum. The recap, campaign_state and world_state get corrected instead.",
  "ev":  "All four checks ruled against the recap citing the registry under “canon outranks generated docs.” But <code>20260810_race_to_the_vile_door.md:28</code> rebuilds him as “the real man, depleted” at CR 12." }
```

Say which file each fix lands in on the card — one page often spans fixes in
different documents (a scene, `gm-assist.md`, a glossary). **Where the audit
itself may be wrong, say so in `ev`.** The most valuable cards are the ones
where a check fired against stale canon — the GM is the only one who can
overturn that, and they can only do it if the card shows both sides. A finding
that carries a prior GM ruling (step 0) quotes it in `ev`.

#### Verdict mapping

| verdict | action |
|---|---|
| **approve** | Apply the fix with `Edit`, then run the step-7 fix-propagation grep across every touched artifact |
| **reject** | Log as deferred, with the location, for the final summary |
| **discuss** + note | **Read the note first.** GMs often write the ruling itself there ("Fix to Norbus", "It was on Valphine") — an unambiguous note is a ruling; apply it without a redundant round of questions. If it settles a canon question, the fix may belong in a grounding doc rather than the recap. Take it to conversation only when the note is ambiguous or asks you to check something first |
| **discuss**, no note | Back to the shell, grouped with the other discussed findings for that stage |
| **unmarked** | Undecided — carry into the final summary as unresolved, and do not advance past a stage with unresolved Criticals without saying so |

**Grounding-doc rewrites still stop.** `campaign_state.md`, `world_state.md`,
`planning.md` and `party.md` are CampaignGenerator outputs. An approved card
that implies changing one of them means fixing the *source* and regenerating
— never a hand-edit. Say this on the card's `y` when it applies.

**Fix-propagation (step 7) still applies at full strength**, including to
sibling documents outside the page's scope. The review scope decides what gets
*reviewed*; it does not excuse skipping propagation of an *approved* fix to a
sibling — and check every section of the sibling (Summary prose, Scenes
bullets, Items), not just the first place the fact appears.

**Visible external actions still need a separate go-ahead.** An approve
authorizes the *content* of, say, a GitHub comment drafted from a finding;
posting it is a separate yes in chat. Record the resulting URL in the manifest.

Manifest each ruling like any other (step 8), noting it came via the review page
and whether a `discuss` item was settled from the note or needed back-and-forth.

### 3. Stage 0 — gm-assist check

> Stage 0 — running `/consistency-check $SESSION/<stage-0 file>` with the standard context set + prep.

The Stage 0 file is `gm-assist.md`, its `gm-assist-update.md` (caveat below), or a GMAssistant export under its real filename (step 0's "Filenames vary"). Whichever it is, it is the **Stage 0 source** from here on. Run the full `/consistency-check` workflow against it, passing the standard context set and every prep file from step 2 in one `--context` flag, with `--backend claude-code`. Then:

- Present the severity table (format above).
- Ask: "Apply any of these fixes to the Stage 0 source before moving to stage 1?"
- If yes, edit that file directly. If no, log what was deferred so it can be revisited.

**Stage 0 pays for itself, and the evidence is worth citing when the user asks whether to skip it.** On Ch 48 of `out-of-the-abyss` the order was spell pass → Stage 0 → `/enhance-summary` → Stage 1, and the effect was measurable: **Stage 0 found 12 issues; Stage 1 then found 6**, on a document three times longer. Every one of Stage 0's fixes survived the regeneration, because `gm-assist.md` is the structural spec the enhancement renders from — so a class of error fixed at Stage 0 *usually* does not recur at Stage 1. Usually, not always: see the survival check in step 4.

One fix did more than survive, it **generalised**: an out-of-character label applied to a table-chatter quote at Stage 0 was re-applied by the enhancement to a second, previously unseen quote in the same anecdote, with the correct speaker. Fixing the spec changes what the renderer *produces*, not just what it copies.

The corollary is an ordering rule: **fix gm-assist before enhancing, never after.** Stage 0 on a gm-assist that has already been enhanced from is still worth running, but it is no longer a virgin pass — Stage 1's rulings will have been propagated back into it, the check cannot re-find them, and the manifest has to say so or the finding count reads as a clean bill of health.

**Important caveat about gm-assist.md**: this file may be the user's preserved-original artifact (paired with a `gm-assist-update.md` next to it). If a `gm-assist-update.md` exists, ask the user whether to check that file instead and treat it as the canonical first-pass artifact. The convention is "original preserved, corrected version alongside" — apply fixes to the `-update.md` if present, otherwise the original.

### 4. Stage 1 — session-summary check

> Stage 1 — running `/consistency-check $SESSION/session-summary.md` with the standard context set + prep.

Same flow. **Also pass the Stage 0 source that was actually checked as context** — `gm-assist.md`, `gm-assist-update.md`, or the GMAssistant export under its real filename, whichever step 3 ran against; never `gm-assist.md` by default. `session-summary.md` is an `enhance_summary` output built from it plus the VTT, so every difference between them is *something the enhancement pass added* — exactly the material under test. `/consistency-check` step 3 calls this the single highest-value context file for this document class.

**Check that every Stage 0 ruling survived the enhancement, before reading the report.** The enhancement reads the VTT as well as the spec, and where the tape seems to disagree with a ruling, the tape can win. On OOTA ch02 (2026-09-25) the GM ruled at Stage 0 that Thorin flattered Buppido and that Gracklstugh stays a *duergar* city; the enhancement credited the flattery to Gyrgum (following the diarization labels on the pitch and the roll) and rewrote Gracklstugh as *"a major city of Buppido's people"* (following the GM's hedged table line). Neither was flagged by the check — both contradicted only the Stage 0 manifest, which the check never sees. For every entry in the Stage 0 manifest's `resolution.applied` and `gm_rulings_this_run`, grep `session-summary.md` for the subject and confirm the ruled reading is what it says. A reversal is carded as a **conflict with a prior ruling** (quote the ruling, and say approving the old reading means editing the Stage 0 source too), never as a fresh finding.

**That context file is also this stage's dominant false-positive source, so grep the target before believing any finding.** The two documents are near-paraphrases, and the check routinely quotes Stage 0 source prose while naming a `session-summary.md` section as the **Location**. `/consistency-check` step 5 carries the test — run `grep -nF` for a fragment of every finding's quoted text against the target, first, before any other adjudication. A miss means the finding does not apply to this document; applying it would re-introduce into the recap an error the enhancement pass had already removed. Expect a cluster of these and read them as evidence the enhancement pass worked, not as noise.


**Run `sd_verify_quotes` FIRST, before the check and before any hand adjudication.** It is deterministic, calls no model, needs no backend, costs nothing, and the pipeline diagram puts it at exactly this gate. Skipping it means hand-checking a sample of quotes when an exhaustive pass was free:

```bash
python -m session_doc.sd_verify_quotes \
  --vtt <the VTT the artifact was generated from> \
  --summary "$SESSION"/session-summary.md \
  --out "$SESSION"/quote_report_stage1.md --report-only
```

Exit `1` means the verifier ran and found unverified quotes or refusals; review them. Exit `2` means it could not run; mark quote verification degraded and do not describe the stage as fully cleared. Use `--report-only` until the GM has ruled — without it the tool writes `<!-- cg:unverified -->` markers into the artifact. The `--vtt` must be the *same* transcript the artifact was generated from; a different one reports edits nobody made.

**Read a 100% result narrowly — the tool names its own two blind spots, and they are where the interesting defects live.** It checks only `> "…"` blockquotes, not inline `"…"` in prose; and it answers *were these words said*, **not** *did this person say them*. On Phandalin ch08 it returned 27/27 verified while the same document carried an invented "Santorini" (inline prose) and the upstream recap carried a quote attributed to the wrong player. It is a complement to VTT adjudication, never a substitute — and `near`, not just `unverified`, is the verdict to skim, because `near` means traceable but *edited*. And a result of **"No quotes found" is zero coverage**, not 100%: an enhancement that quotes inline in curly marks (OOTA ch02: 40 spans, no blockquotes) gives the verifier nothing to check, so step 2b's `verify_quotes.py` is then the only quote check this stage has. A blockquote led by a bold speaker label (`> **Zalthir:** “…”`, OOTA ch03: all 26 lines) was skipped the same way until CampaignGenerator `d4e8047` taught the verifier the label form; on an older install, a nonzero `grep -c '^> '` beside "No quotes found" is that gap.

What it does buy that hand-checking never does is exhaustiveness. It is also the cleanest evidence available that an enhancement pass is quote-faithful: on ch08 the pass added 26 blockquotes to gm-assist's 1, and every one was verbatim — which localises the remaining error surface to prose, attribution and numbers.

The **enhancement-pass failure modes** in `/consistency-check` step 4.7 apply in full here, and none are catchable from grounding docs — verify each against the tape:

- Invented precise dice values (grep the VTT for the literal number; timestamp-only hits mean invented)
- Attribution drift toward the prominent character (heals and kills migrate)
- Event duplication alongside event loss
- Quote truncation with the `*(truncated)*` marker left in
- DM asides relocated onto the wrong mechanical result

Plus the classic session-summary catches: cross-section contradictions (Summary prose vs. bulleted scene log), pronoun drift on PCs, NPC affiliation fabrications (Prutha "committed to the Order of the Gauntlet" — `party.md` says Lathander convert), and killing-blow attribution.

### 5. Stage 2 — scene extractions check (the load-bearing one)

Stage 2 has **two call shapes**. Which one you use follows the review mode chosen in step 1 — settle it with the user *before* running anything:

- **Interactive (per-scene).** Run `/consistency-check` once per scene extraction (`scene_extractions/` or `scene_extractions_new/`, whichever this session has — step 0) in numbered order, present a severity table per scene, and gate each scene on the previous one's fixes. Unchanged.
- **Batch (grouped).** Pass **every selected scene path, in scene order, to one `check_consistency.py` invocation**. The script audits all of them in a single model call: the shared material (system prompt, canon section, `campaign_state` + `world_state`, registry, glossaries, prep) is transmitted once instead of N times, and the model must return one result section per scene plus one cross-scene section. Use this when the rulings will go to a review page.

In both shapes, exclude `.prev`, `.reviewed` and `.scaffold` scene files and enumerate the scenes explicitly. **Never say "all" and never let a shell glob decide the list** — the manifest has to record exactly which documents were audited, and in grouped mode the order you pass is the order attribution is keyed to.

**Do not fake grouped mode.** N single-document checks with their reports concatenated is a different run: it re-sends the whole context N times, produces no cross-scene section, and gets none of the attribution validation below. Grouped mode is not a flag — the script switches on it as soon as it receives more than one document path, and loads a different agent prompt (`config/agents/session_doc/consistency_grouped.md`).

#### The grouped invocation

```bash
python <repo>/session_doc/check_consistency.py \
  "$SESSION"/<scene-dir>/<scene-01>.md \
  "$SESSION"/<scene-dir>/<scene-02>.md ... \
  --config <abs campaign>/config/config.yaml \
  --backend claude-code \
  --context "<declared party roster>" notes/vtt_transcription_corrections.md notes/vtt_known_additions.md <approved prep files...> \
  --output "$SESSION"/consistency_report_stage2_scenes.md
```

Spell every scene out as a literal path in scene order — the `...` above is a placeholder for the rest of them, not a glob. Everything `/consistency-check` says about config resolution, the standard context set, the single `--context` flag and `--backend claude-code` still applies verbatim. Only the document list changes. Duplicate paths are rejected outright, so de-duplicate the list before you build the command.

**Size the output ceiling before a large batch.** `check_consistency.py` reads `CG_CONSISTENCY_MAX_TOKENS` (default `32000`) for `max_tokens`, and the `claude-code` backend forwards it as `CLAUDE_CODE_MAX_OUTPUT_TOKENS`. Eight scenes of findings plus a cross-scene section is several times a single-scene response, so raise it up front (`CG_CONSISTENCY_MAX_TOKENS=64000 python <repo>/session_doc/…`) rather than discovering the ceiling from an auto-continue warning — and in grouped mode a seam is likely to break the marker protocol and cost you the whole run.

**The grouped run is fail-closed. A failure is a stopped stage, not a prompt to retry differently.** On any setup, login, model, timeout, empty-result, context or grouped-protocol error:

- stop Stage 2 — do not build the review page, and do not write the Stage 2 manifest;
- do not quietly retry per scene, split the batch, or switch backends. Each of those audits something different from what just failed, and reporting it as the same run is the lie this rule exists to prevent. Changing the shape is fine *if you say so* and re-record it;
- an older `consistency_report_stage2_scenes.md` is history, not evidence this run succeeded. The script validates first and replaces the report atomically, so a failed run leaves the previous file untouched — check its timestamp before you believe it.

It fails closed on: a missing, duplicated, out-of-order, nested, empty or unknown section; a finding with an incomplete field set; a cross-scene finding without **Affected documents**; and — the load-bearing one — a scene finding whose **Target text** excerpt does not occur verbatim in the scene that section is attributed to.

**Attribution is validated, so never hand-repair it.** Every scene-level finding carries a single-line **Target text** excerpt copied from its own scene, and the script checks it against that scene's text. When validation rejects a run, do not move a finding into the section it "obviously" belongs to, trim an excerpt until it matches, or edit the report until it parses. Cross-scene misattribution is precisely the failure that grouping introduces — the model has all eight scenes in view at once — and this check is what catches it. Re-run instead.

**Glossary anchors are attention aids, not rulings.** The script scans each scene for exact wrong-form matches drawn from the correction glossaries you passed in `--context`, and lists them ("Mechanical glossary matches") ahead of that scene's text. This buys recall on the late scenes of a long batch without re-sending the glossary per scene. It pre-approves nothing: the glossary's own exceptions, longest-match notes and `DO NOT CORRECT` rulings still govern, and VTT adjudication below is still mandatory. An anchored match is a place to look, exactly like a reported finding.

**Read and count the grouped report yourself.** It is `# Grouped Consistency Report`, then one `## D01 — <path>` section per scene in the order you passed them, then `## Cross-document findings`; a clean scene is the literal word `CLEAN`. A single-document heading count such as `grep -c "^### "` returns 0 here — count `**Location**` within each `## D` section instead, and reconcile the per-scene totals against the banner before building the severity table. Grouped mode is at least stricter about the `**Location:**` variant that makes single-document runs report a false zero: there, format drift is a protocol failure that stops the run rather than a scene quietly reported clean.

**The cross-scene section is new information, not a summary.** It carries contradictions *between* scenes — an NPC in two places, an item changing hands twice, a chronology that only breaks when the scenes are read together — which N independent per-scene runs structurally cannot produce. Adjudicate it like any other finding, and hold onto the rule the grouped prompt is given: peer targets are not evidence for each other. Two scenes agreeing on a name does not make the name right, and neither the model nor you should pick a winner by frequency.

**Run `sd_verify_quotes --scene-extractions <dir>` before the grouped check here as well** — same flags, same `--report-only` discipline, same exit codes: Exit `1` means the verifier ran and found unverified quotes or refusals; review them. Exit `2` means it could not run; mark quote verification degraded and do not describe the stage as fully cleared. At Stage 2 it also applies the extraction contract's refusal rules (R1/R3), which the Stage 1 shape cannot produce: R1 fires when a span's `## Scene summary` and `## Verbatim moments` copies disagree and *neither* is verbatim, R3 when a span marked verbatim carries an editorial insertion. A refusal is a stronger signal than an unverified quote — it is the pipeline declining to decide — so read the `## Refused` section before the findings table.

This stage exists because **the scene extractions contain the verbatim quotes the narrator reads literally**. Fixes applied only at the session-summary layer get silently undone the next time the narrator runs.

**This is the stage where VTT adjudication is not optional.** A quote is a span of the tape or it isn't, and no grounding doc can settle one. For every flagged quote, go to the transcript per `/consistency-check` step 4.7 — and watch for its two highest-value catches:

- **Retracted GM slips** — a name the GM misspoke, was corrected on, and fixed *on tape*, which the extractor captured in its uncorrected form. Grep ±20 lines for `"I meant"`, `"sorry"`, `"you're right"`, `"hold on"`, `"different character"`.
- **A garble that fused two characters.** A single invented name can hold two PCs' actions; a blind glossary replace then credits one character's deeds to another and looks *more* canonical afterwards. Read every instance in context and discriminate by class feature before replacing. A race+class pair matching nobody in `party.md` ("the tortle barbarian") is the loudest possible signal.

When applying fixes to verbatim quotes:
- **Preserve the speaker attribution and tone** of the original quote when correcting transcription drift — the players' table voice is the whole point of these quotes.
- **Add an italic editorial note** in the speaker attribution explaining the discrepancy between raw Otter/Zoom capture and prep canon, so the next narrator pass has an audit trail.
  - Example: `**GM** — *voicing Prutha (transcript per session-prep canon; raw Otter capture said "my uncle Seidan comes for everyone" — a mishearing of "great-uncle said dawn")*`
- **Do not strip table chatter, jokes, or player improvisations** that the table values. Some "errors" the check flags are intentional flavor. The Phandalin "blacklist" / "blood money list" terminology is real OOC table vocabulary — preserve it.

In the interactive shape, after each scene's fixes ask: "Continue to next scene, or revisit this one?" Don't auto-advance through all scenes silently. In the grouped shape that gate moves to the review page (or to chat, if 3 or fewer rulings) rather than disappearing: the grouped report is advisory until the user rules on it, and every finding still needs an explicit Accept / Reject / Discuss before an edit lands. **This is the stage where finding counts routinely exceed the 3-question threshold** (step 1). One grouped call plus one review page is the flow that scales.

### 6. Stage 3 — narration check (optional)

If a final narration file exists, run `/consistency-check` on it and present a severity table.

At this stage the check is mostly catching narrator-layer voice drift and prose fabrications. Findings here are usually candidates for a narrator re-run (after fixing upstream) rather than direct edits, since editing final prose tends to fight the narrator's voice.

### 7. Fix-propagation pass

After all stages have been checked and fixed, sweep for residual bad patterns — fixes applied to a deep stage may need to propagate upward, and vice versa:

```bash
grep -n "<bad pattern>" $SESSION/gm-assist.md $SESSION/gm-assist-update.md \
  $SESSION/<stage-0 source, if named otherwise> \
  $SESSION/session-summary.md $SESSION/narration/enhanced_sections.md \
  $SESSION/scene_extractions{,_new}/0*.md 2>/dev/null | grep -v ".prev\|.reviewed\|.scaffold"
```

⛔ **Use `grep -F` with a full distinctive phrase, never a short token.** A bare
`grep -ci "Mechanis"` matches `Mechanist` and reports a fix that never regressed;
a bare `grep -c "damage stands"` matches your own corrected `**no damage stands**`.
Both produce phantom findings you then have to retract. Match on a whole clause.

Run this for every applied fix. If grep finds the bad pattern in a file that wasn't checked or fixed, surface it and ask whether to apply the fix there. **This step is what catches the scenario where session-summary was fixed but the scene extractions still carry the original error.**

**Check the declared grounding and party files for propagation.** Per `/consistency-check` step 5, a VTT-confirmed correction may also affect a timeline or a per-character note. Follow the step 0 file list. Check the direction before editing: in one run the GM asked for a grounding-doc fix and the docs were already right; the recap was the wrong one. Survey first, then say plainly which file was actually wrong. Anything you don't fix goes in `carry_forward`.

**Never bulk-replace a name, colour, adjective or title across the campaign.** Enumerate and read every hit first.

⭐ **Upward propagation is the case that actually bites.** The stage-0 artifact is
the *pipeline's input* — `.cg/activity.jsonl` shows `enhance` reading it and
writing the stage-1 file. A ruling applied only at stage 1 leaves the error sitting
upstream, and the next `enhance_summary` run re-injects every one of them. When the
sweep finds residue there, say plainly that a re-run would undo the work, and ask:
edit the stage-0 file in place, write a `-update.md` alongside it, or accept the
regression. Check first whether a prior run already edited that file — if it did,
it is not a preserved original and editing in place is the honest option.

⭐ **A flag written into a regenerated file does not survive.** Scene extractions
are rebuilt by `extract`; anything you add to them — a ⚠️ to-do, a "needs a GM
call" marker — is gone on the next pipeline run. When a ruling produces future
work rather than a correction, write the durable copy to `notes/issues/`
(`YYYYMMDD_slug.md`, matching the existing files there) and reference it from the
inline flag. Ask before filing; where a note lives is the GM's call.

⛔ **Never edit `logs/*_enhance_summary.md`.** It is a run log — an append-only
record of what the pass was given and what it produced. Correcting it falsifies the
evidence of what the pipeline actually did. Residue there is expected and correct;
name it as out of scope and move on.

### 8. Manifests — REQUIRED

Per `/consistency-check` steps 4.5 and 6, every check gets a provenance record. Staging changes only the granularity:

- **One manifest per stage**, in the session dir, named for the stage: `consistency_stage0_gmassist.sources.yaml`, `consistency_stage1_summary.sources.yaml`, `consistency_stage2_scenes.sources.yaml`, `consistency_stage3_narration.sources.yaml`.
- Copy the approved `prep_selection` block into every stage manifest unchanged. Stage-specific inputs such as the Stage 0 source recap remain ordinary context and do not alter the prep-only total.
- Stage 2 gets **one manifest for the whole stage**, not one per scene — with a `scenes:` list recording per-scene issue counts and rulings. N per-scene manifests are unreadable and nobody will consult them.
- **A grouped Stage 2 run manifests the batch, not N checks.** Record `grouped: true`, a `documents_checked:` list in the exact order passed to the script, and the telemetry line the script printed (`model_calls`, `shared_context_chars`, `target_chars`, `repeated_context_chars_avoided`). That is what lets a later reader tell one grouped call from N concatenated single ones — a distinction no report body carries. Keep the per-scene `scenes:` counts too, derived from the `## D` sections, and give cross-scene findings their own `cross_scene:` list since they belong to no single scene.
- Use the schema from `/consistency-check` 4.5 (sources half) + 6 (ruling half), including `document_class`, `speaker_map`, `vtt_adjudicated`, and `carry_forward` with a `status:` on every entry.
- Record which transcript was consulted, and note it was read **by hand** — it is provenance for the ruling, not a `--context` input.

Validate each parses (`python -c "import yaml; yaml.safe_load(open(...))"`).

Carry `carry_forward` forward *between stages within this run*, not just between runs — an item opened at stage 0 is often closed at stage 2.

### 9. Final summary

End with a tight summary:

- Stages run, issue counts per stage (your counts, from the report bodies — not the banner)
- Fixes applied per stage
- **What the VTT caught that the check structurally could not** — on this skill's target artifacts that is usually most of the real defects
- Anything deferred, with its location
- Whether prep was available (or whether the run was prep-less and possibly blind to transcription errors)
- Whether `zoom-summary.md` was available, and what it actually changed — name the findings it caught and the ones it got wrong. It is a source with a known bias; reporting its scorecard each run is how that bias stays visible.
- Which stages did **not** exist (step 0's "NOT RUN" rule). If stage 2 was absent, say plainly that the per-scene verbatim layer was not exercised and that the step 2b sweep only partly covered for it.
- **Offer to write `consistency_report_stage<N>_<artifact>.md`** beside each stage's `.sources.yaml` (step 8), matching whatever prior-stage reports the session already has. This is what step 0 of the *next* run reads; without it the next pass re-derives settled questions from scratch. Record `resolution.open_items` even when the list is empty, and put anything a stage could not settle there rather than in prose.
- The merged `carry_forward` list across stages
- Recommendation on next action — usually one of:
  - "Re-run `sd_narrate` to produce a clean narration from the corrected scene extractions"
  - "Ready to share session-doc with players"
  - "Stage X still has unresolved issues — revisit those before narrating"

Don't commit unless asked.

## Notes

- This skill is intentionally heavy. It exists for sessions that matter — chapter releases, sessions you're sharing externally, sessions where you've already produced a bad narration and need to root out why. For a quick sanity check on a single document, use `/consistency-check` directly.
- **Method lives in `/consistency-check`; sequencing lives here.** When adding a lesson learned about *how to check*, put it there — it will reach this skill through the delegation. Only staging, gating and propagation rules belong in this file. Duplicating method here is how the two drifted apart before.
- Skipping the prep step (step 2) collapses the value of this skill the same way it collapses `/consistency-check`. The whole reason this pattern beats a one-shot check is that prep is wired into every stage's check. Do not skip.
- **Use the full campaign-standard context set.** The auto-loaded registry and explicitly passed VTT glossaries carry the name/alias/garble finding class this skill exists to catch. Do not reintroduce the raw registry into `--context`.
- Different pipeline stages fail differently, and the staging should reflect it: **gm-assist** fails on names (prep + glossaries catch it), **session-summary** is an enhanced recap and fails on numbers, attribution and ordering (only the VTT catches those), **scene extractions** fail on verbatim quote fidelity (only the VTT), **narration** fails on voice drift. Expect a poor report hit-rate on the enhanced and verbatim stages and say so, so it doesn't read as the documents being clean.
- **Grouped Stage 2 (#362) is a call-shape change, not a review-gate change.** It batches the Stage 2 audit into one model call so shared context is sent once and cross-scene contradictions become visible at all; it removes no human checkpoint. Findings remain advisory, still need VTT adjudication, and still need an explicit ruling before an edit. If a grouped report ever starts auto-applying anything — glossary anchors included — that is the bug, not a shortcut.
- **The OOTA Ch 65 stage 2 run (2026-08-27) is why step 0 reads `.sources.yaml` before presenting anything.** It carded "did Manshoon take 13 psychic damage?" as a document-internal contradiction and the GM approved the fix — while `consistency_report_stage0_gmassist.sources.yaml:56` already held an explicit, opposite GM ruling from earlier the same day. The card never showed it. Worse, that earlier ruling was right: the audit had been reading the wrong PHB edition (`/consistency-check` Notes). **A prior ruling makes a finding a conflict to surface, never a question to re-ask.** The method half of that run — attribution, retraction, read-aloud and edition — lives in `/consistency-check`'s Notes.
- The Phandalin Ch 41 run (2026-05-17) was the discovery case — 11 prep-canonical issues survived a late-stage one-shot check that returned "no major issues." The same issues were trivially catchable at stage 0 with prep wired in. That's the failure mode this skill exists to prevent.
- See `$CAMPAIGNS_ROOT/STAGED_CONSISTENCY_HOWTO.md` (`$CAMPAIGNS_ROOT` defaults to `~/src/campaigns`) for the methodology rationale, the pipeline diagram, and the per-stage table of what each check catches that the others miss.
