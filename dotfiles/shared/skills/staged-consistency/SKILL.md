---
name: staged-consistency
description: "Run CampaignGenerator consistency checks at each session-doc pipeline boundary: gm-assist, session-summary, scene extractions, and narration. Use when the user asks for staged consistency or invokes staged-consistency [session-dir]."
---

# Staged Consistency

Run a consistency check at each LLM pipeline boundary, with a human review gate
between stages. This prevents a stale quote or summary error from being fixed in
one layer and then reintroduced by the next layer.

Keep each ruling's target layer explicit. A native human label does not settle
which PC voiced a line; a summary-only naming choice does not amend the tape or
registry. State persistent facts as current or previous-session facts, distinguish
plans from completed actions and impressions/claims from established outcomes.
Carry unresolved source discrepancies as notes, with the exact evidence and
scope, rather than silently rewriting an earlier layer. Batch application and
resume rules are in [BATCH.md](../_shared/batch-chapters/BATCH.md).

**Where this sits:** phase 0 runs after `vtt-spell-pass` and **before** `enhance_summary` (it checks the spec the enhancement renders from); phase 1 runs on its output, before `remove-recap` and `scene-extract` (together they supersede `gmassist-precheck`); phase 2 after `session-summary-consistency`; phase 3 on the final selected narration. Full order: `~/src/CampaignGenerator/docs/design/SkillPipelineOrder.md`.

Resolve `SKILL_DIR="$SKILL_ROOT/staged-consistency"` using `$SKILL_ROOT` from your harness's global Harness Runtime Mapping. Keep the user informed as each stage starts, stops, or reaches its review gate. For batch review (`> 3` items), use the shared page kit at [CONTRACT.md](../_shared/review-artifact/CONTRACT.md) built with `--save local` and served via `$SKILL_ROOT/_shared/review-artifact/serve_review.py` (**Save to VM**; Copy output and standalone download remain fallbacks; never infer a save from a page load or file timestamp). For the single-document check procedure, read [consistency-check/SKILL.md](../consistency-check/SKILL.md).

Pass the user's selected backend and consistency/adjudication model explicitly (per the global Harness Runtime Mapping). Preserve any setup, login, model, timeout, or empty-result failure from `check_consistency.py` and stop the current stage; do not switch providers or advance on partial output.

## Orchestration Boundary

This skill owns sequencing: which artifact is checked, in what order, and where
the human gates occur. The `consistency-check` skill owns the check method,
including config resolution, prep selection, context, VTT adjudication, the
false-positive filters and canon-judgment rule behind the severity table, and
the sources-and-rulings manifest. Run that full procedure at every stage.
When the two skills differ on method, `consistency-check` wins; this skill
overrides only the sequencing and stage-level manifest granularity described
below.

Do not shortcut the delegated procedure. These `consistency-check` steps are
required at every stage:

| Step | What it is | Why staging makes it more important, not less |
|---|---|---|
| 0 | Campaign corpus | Resolve session summaries, grounding, party and prep through Mneme before reading campaign context. |
| 2 | Config resolution | The only valid config is `<campaign>/config/config.yaml`, always passed with `--config`; anything else is a STOP. Get it wrong once and every stage fails, or checks the wrong campaign. |
| 2.5 | Prep discovery + tiered choice | Prep is what catches transcription errors, the reason this skill exists. |
| 3 | Campaign-standard context set | A staged run uses it N+3 times; a dropped source is dropped N+3 times. |
| 4.7 | VTT adjudication | Stage 2 is made of verbatim quotes. Grounding docs are blind to them; only the tape settles a quote. |
| 4.5 + 6 | YAML manifest (sources + rulings) | With many stages, the manifest is the only record of what was ruled where. |

Read [consistency-check/SKILL.md](../consistency-check/SKILL.md) before the first stage and keep it in
play throughout.

CampaignGenerator auto-loads `docs/entity_registry.yaml` as authoritative canon,
including aliases, `distinct`, and `rejected_aliases`. Reuse that automatic
context at every stage; do not pass the raw registry through `--context`.

## When to Use

Use this skill when preparing a session document for players, when narration does
not match the session prep or transcript, or when the user explicitly asks for
`staged consistency`.

For a quick check of one file, use `consistency-check` directly.

Use `gmassist-precheck` when only the gm-assist-to-summary boundary is in scope.
Use `session-doc-run` when the required pipeline artifacts do not exist yet;
return to this skill after that runner creates them.

## Workflow

### 0. Locate the Session and Inventory the Run

If the user passed a session directory, use it. Otherwise:
- Confirm the campaign root by walking upward until `docs/`, `summaries/`, and
  `config/` are present.
- List recent directories under `summaries/`.
- Ask which session directory to use.

Current campaign layout is:

```text
<campaign>/
  config/config.yaml
  docs/
  summaries/<session>/
```

Do not require a root `config.yaml`.

Inventory the stage artifacts before resolving config, selecting prep, or
spending a model call:

```bash
SESSION=<session-dir>
ls "$SESSION"/gm-assist-update.md "$SESSION"/gm-assist.md 2>/dev/null
ls "$SESSION"/session-summary.md "$SESSION"/session_summary.md 2>/dev/null
ls "$SESSION"/scene_extractions{,_new}/0*.md 2>/dev/null | grep -v ".prev\|.reviewed\|.scaffold"
ls "$SESSION"/narration/enhanced_sections.md 2>/dev/null
ls "$SESSION"/narration/*.md 2>/dev/null
ls -t "$SESSION"                                     # input mtimes
cat "$SESSION"/.cg/activity.jsonl 2>/dev/null         # stage, rc, real input/output paths
ls "$SESSION"/consistency_report_stage*.md 2>/dev/null
cat "$SESSION"/consistency_*stage*.sources.yaml 2>/dev/null   # prior rulings
ls "$SESSION"/logs/*_enhance_summary.md 2>/dev/null
```

Exclude `.prev`, `.reviewed`, and `.scaffold` scene files.

**Filenames vary.** Do not call a stage missing from one failed `ls`; read the
directory listing. A GMAssistant export is the Stage 0 source under its own name
(`session_<date>_session_<date>.md`), the summary may be `session_summary.md`,
and scenes live in `scene_extractions/` or `scene_extractions_new/`. Use the
real names everywhere below where this skill writes the usual ones.

**Check input mtimes before anything else.** They show whether stage N was
generated from corrected stage N-1 input or from the pre-review version; if the
extract ran before Stage 1 fixes landed, this run is a redo, and the opening
message says so. `.cg/activity.jsonl` names which file fed which; confirm that
mapping with the user before checking anything.

**Resolve campaign context before checking the roster or selecting evidence.**
Set `CAMP` to the absolute campaign workspace Mneme owns. The directory
inventory above selects this run's inputs and derived artifacts.

```bash
CORPUS=$(python3 "$SKILL_ROOT/_shared/corpus/corpus_files.py" --campaign-dir "$CAMP" \
  grounding party prep summaries) || exit 2
printf '%s\n' "$CORPUS"
```

Use the returned kind, trust and absolute path rows for campaign context. If
Mneme refuses, surface its diagnostic and stop before running a check. Report
missing corpus entries through `corpus-gaps`. The selected session's pipeline
artifacts, transcripts, manifests, activity log and immediate upstream inputs
remain scoped to that session. When a stage artifact is also a declared summary,
use its declared path for historical corroboration.

Keep the TOC for the config check and the approved context list. If the
delegated check refreshes its TOC at a later stage and an approved path is
absent, stop and resolve that discrepancy before continuing.

Also inventory transcripts and `zoom-summary.md`, and check which carry speaker
labels:

```bash
ls -la "$SESSION"/*.vtt "$SESSION"/*.md
grep -oE '^\*\*[a-zA-Z][a-zA-Z ._-]{1,30}:\*\*' <candidate>.md | sort | uniq -c | sort -rn
```

Prefer `*.retranscribed.cleaned.vtt` for wording and a speaker-labelled source
(a Zoom `.md`, or the raw `*.transcript.vtt` real-name labels) for attribution.
Compare its distinct speakers with the declared `party` roster; a missing player
often means another player ran that PC and attribution needs extra scrutiny. How to weigh each transcript and
the zoom summary, attribution, retracted slips, and rules editions are method:
they live in `consistency-check`, not here.

**Read prior rulings before presenting any finding.** For each prior stage, the
`.sources.yaml` (`consistency_stage<N>_*` or the older
`consistency_report_stage<N>_*`) holds `resolution.gm_rulings_this_run`,
`resolution.applied`, and `resolution.open_items`. Search them for each
finding's subject. A finding with a prior ruling is not a fresh question: quote
the ruling on its row or card, say that approving reverses it, and never re-ask
it as new. If the ruling contradicts what the documents now say, present it as an
open conflict with both sides, not as a finding. Example: OOTA Ch 65 re-asked a
damage question the GM had ruled on earlier that day, and the GM reversed a
correct ruling without seeing it. When a prior ruling looks wrong, check the rule
before calling it wrong: that audit was confident about RAW while reading the
wrong rules edition, twice (`consistency-check`'s edition guidance). If a `consistency_report_stage*.md` exists,
ask whether to re-check that stage or take it as settled; if settled, its
rulings become the propagation checklist for step 8. Prior manifests are otherwise hypotheses and
history, not proof: re-verify any ruling touched by the current findings.

Tell the user exactly which stages and transcripts were found before continuing.
Do not generate missing artifacts.

A stage that did not run did not pass. Report it as `NOT RUN` in the final
summary and add an `OPEN` carry-forward item to the latest manifest actually
produced by this run; do not fabricate a manifest for an unrun stage. Name Stage
2 explicitly when scene extractions are absent. If only Stage 0 exists, offer
these choices before doing setup work: check Stage 0 alone; check Stage 0 plus a
focused manual VTT sweep; or stop and run `session-doc-run` first.

### 1. Choose the Stage 2 Call Shape; Review Delivery Follows the Count

Once the inventory is in, ask one question in chat every run (do not remember a
default):

> **Stage 2 call shape: grouped or per-scene?**
> - **Grouped**: every scene in one `check_consistency.py` call, findings ruled
>   on one review page for the stage (step 5).
> - **Per-scene**: one `consistency-check` per scene, gated scene by scene.

Where rulings are made is not a question; it follows the count, per stage:

- **3 or fewer** pending questions or approvals: ask them in chat.
- **More than 3**: a Tailscale review page for that stage (see **Batch Review
  Page**, served via `serve_review.py` with `--save local`).

The severity table is always presented in chat, whichever route the rulings take.

### 2. Resolve Config and Choose Session Prep

Locate the CampaignGenerator script (`<repo>/session_doc/check_consistency.py`,
repo at `~/CampaignGenerator` or `~/src/CampaignGenerator`) or the installed
`check_consistency` command; `ls` before building any command.

Validate the config against the grounding paths resolved in step 0: run
`consistency-check` step 2's preflight and pass
`--config <abs campaign>/config/config.yaml` at every stage. A misplaced config,
unresolvable document paths or a missing registry is a STOP to report, never
something to work around (no temporary config, symlink or path rewrite). Settle
this before Stage 0; a config mistake repeated across every stage is the most
expensive error this skill can make.

Delegate prep discovery to `consistency-check` step 2.5; do not use a shortened
version. Run it against the declared `prep` paths: date-bound the search, check
for matching beats and handouts, and present the HIGH/MEDIUM/LOW choices in chat.
A declared empty prep kind supports a prep-less run. Let `consistency-check` own
the per-file character counts, tier subtotals and choice totals. Hold the
approved `prep_selection` (tier, exact files, per-file counts, prep-only
`total_chars`) and reuse it unchanged at every stage: discover once, reuse at
every stage.

Ask explicitly and do not proceed without an explicit answer. If the user says
`none`, or prep genuinely does not exist, run anyway and record
`session_prep_used: false` with the reason in every stage's manifest.

For a backfilled chapter, match the session to a declared summary using its date
and distinctive events. Chapter numbers can drift after renumbering. Use reviewed
session summaries for campaign history and the selected session's transcript for
what happened at the table. If the session has no declared summary, report the
gap and adjudicate against the available session evidence. Keep campaign-bible
chapter splits out of the review context.

Use one `--context` flag (`nargs="+"`; a second flag silently overwrites the
first) containing the complete selected prep set plus every standard context
file that is not auto-loaded:

- the PC roster selected from the declared `party` paths in step 0;
- `notes/vtt_transcription_corrections.md`, the wrong-to-right ASR glossary;
- `notes/vtt_known_additions.md`, names confirmed real but not yet promoted to
  the registry.

Reuse the identical resolved list at each stage; the registry remains present
through CampaignGenerator's automatic canonical rendering. Pre-read the
glossaries while building the tiers; they routinely surface findings outright.

### 2b. Verbatim Sweep

Before the model check on every prose document, run the deterministic sweep for
inline `"…"` quotes, which `sd_verify_quotes` does not check (it reads only
`> "…"` blockquotes):

```bash
python3 "$SKILL_DIR/verify_quotes.py" \
  --doc "$SESSION"/<artifact>.md --vtt "$SESSION"/<transcript>.vtt
```

It prints each quoted span that is not contiguous in the transcript. Each hit is
a lead to check in the transcript, not a finding; stutter-smoothing produces
false positives. It shows whether the words were said, not who said them. Do not
replace it with `grep` over the raw VTT, which misses every quote that crosses a
cue boundary.

### 3. Stage 0: gm-assist

If `gm-assist-update.md` exists, ask whether to check that instead of
`gm-assist.md`. The common convention is that `gm-assist.md` is preserved and
`gm-assist-update.md` is the corrected first-pass artifact. A GMAssistant export
under its own filename is checked under that name. The file chosen here is the
**Stage 0 source** for the rest of the run.

Run the `consistency-check` procedure against the chosen file with the selected
prep and standard context.

Fix gm-assist before enhancing, never after. It is the spec `enhance_summary`
renders from, so a Stage 0 fix usually does not recur at Stage 1 (usually: see
the survival check in step 4). Example: on OOTA Ch 48,
Stage 0 found 12 issues, then Stage 1 found only 6 on a summary three times
longer. Every Stage 0 fix survived the regeneration. One fix also generalised:
an out-of-character label applied to a table-chatter quote at Stage 0 was
re-applied by the enhancement to a second, previously unseen quote in the same
anecdote, with the correct speaker. Fixing the spec changes what the renderer
produces, not just what it copies. If the file has already been enhanced from,
Stage 0 is not a first pass: Stage 1 rulings will have been propagated back into
it and the check cannot re-find them. Say so in the manifest, or its finding
count will read as a clean result.

After the report:
- Present a severity-ranked table.
- Ask whether to apply fixes before moving to stage 1.
- Apply approved edits.
- Grep touched files for residual bad forms.

### 4. Stage 1: session-summary

Run the `consistency-check` procedure against `session-summary.md`. Pass the
Stage 0 source that was actually checked in step 3 (`gm-assist.md`,
`gm-assist-update.md`, or the GMAssistant export under its real filename) as
additional context, never `gm-assist.md` by default. The enhanced summary was
built from that recap plus the VTT, so its differences are the material under
test.

Check that every Stage 0 ruling survived the enhancement before reading the
report. The enhancement also reads the VTT, and where the tape seems to disagree
with a ruling the tape can win. On OOTA ch02 (2026-09-25) the GM ruled at Stage 0
that Thorin flattered Buppido and that Gracklstugh stays a duergar city; the
enhancement credited the flattery to Gyrgum (following diarization labels) and
rewrote Gracklstugh as "a major city of Buppido's people". The check flagged
neither, because they contradict only the Stage 0 manifest, which it never sees.
For every entry in the Stage 0 manifest's `resolution.applied` and
`gm_rulings_this_run`, grep `session-summary.md` for the subject and confirm the
ruled reading. Present a reversal as a conflict with a prior ruling (quote the
ruling; approving the old reading means editing the Stage 0 source too), never as
a fresh finding.

Run deterministic quote verification first, using the exact VTT that generated
the artifact:

```bash
python3 -m session_doc.sd_verify_quotes \
  --vtt <generation-vtt> \
  --summary "$SESSION"/session-summary.md \
  --out "$SESSION"/quote_report_stage1.md \
  --report-only
```

Exit `1` means the verifier ran and found unverified quotes or refusals; review
them. Exit `2` means it could not run; mark quote verification degraded and do
not describe the stage as fully cleared. `--report-only` is required until the
user rules, because the default mode annotates checked artifacts.

Read a 100% result narrowly. The verifier checks blockquotes, not inline quoted
prose, and establishes that words occur in the transcript, not who said them.
Review `near` as well as `unverified`, because `near` means the quote was edited.
"No quotes found" is zero coverage, not 100%: when the enhancement quotes
inline (OOTA ch02: 40 curly-quoted spans, no blockquotes), the inline sweep
(`verify_quotes.py`) is the only quote check this stage has.
Labelled blockquotes (`> **Zalthir:** “…”`, OOTA ch03: all 26 lines) were
skipped the same way until CampaignGenerator `d4e8047`; on an older install, a
nonzero `grep -c '^> '` beside "No quotes found" is that gap.

Before adjudicating any model finding, use `grep -nF` with a distinctive excerpt
to confirm its quoted target text occurs in `session-summary.md`. A miss usually
means the checker quoted the near-paraphrase Stage 0 source while naming the
summary as the location. Do not reintroduce an error that the enhancement pass
already removed.

Pay special attention to:
- contradictions between summary prose and scene bullets
- pronoun drift on player characters
- NPC affiliation inventions
- combat attribution errors
- details added by the enhancement pass that do not appear in the source recap
- invented precise dice values, duplicated or lost events, and truncated quotes
- DM asides relocated onto the wrong mechanical result

Example NPC affiliation invention: Prutha "committed to the Order of the
Gauntlet" when the party roster says Lathander convert. None of the
enhancement-pass failure modes are catchable from grounding docs; verify each
against the tape (for dice values, grep the VTT for the literal number;
timestamp-only hits mean invented).

Apply only approved fixes before moving to stage 2.

### 5. Stage 2: Scene Extractions

`<scene-dir>` below is `scene_extractions_new/` or `scene_extractions/`,
whichever this session has (step 0). The call shape is the one
chosen in step 1:

- **Per-scene:** run the `consistency-check` procedure for each
  `<scene-dir>/0*.md` file in scene order. After each scene, ask whether to
  continue or revisit before advancing.
- **Grouped:** enumerate every selected `<scene-dir>/0*.md` path
  explicitly in scene order and pass the complete ordered path list to one
  CampaignGenerator `check_consistency` invocation. This is a grouped document
  audit: common context is transmitted once, and the CLI requires an explicit
  result section for every scene plus a cross-scene section. Do not emulate
  grouped mode by running one command per scene and concatenating the reports
  locally.

In both modes, exclude `.prev`, `.reviewed`, and `.scaffold` files. Enumerate
the scenes explicitly; never let a shell glob decide the list, and never
represent an empty scene selection as "all".

Before either call shape, run the same deterministic verifier against the scene
directory, with the exact generation VTT and `--report-only`:

```bash
python3 -m session_doc.sd_verify_quotes \
  --vtt <generation-vtt> \
  --scene-extractions "$SESSION"/<scene-dir> \
  --out "$SESSION"/quote_report_stage2.md \
  --report-only
```

Exit codes are as in Stage 1: `1` means review the unverified quotes or
refusals, `2` means quote verification is degraded. Read both the quote verdicts
and `## Refused`. R1 means the summary and verbatim copies disagree and the
transcript settles neither; R3 means a purportedly verbatim span contains an
editorial insertion. Quote verification complements, but never replaces, manual
VTT adjudication of wording and speaker attribution.

For the grouped shape, follow the ordinary `consistency-check` context and
backend rules, but invoke the CLI once with every scene path before the flags:

```bash
python3 <campaign-generator-repo>/session_doc/check_consistency.py \
  "$SESSION"/<scene-dir>/<scene-01>.md "$SESSION"/<scene-dir>/<scene-02>.md ... \
  --config <campaign>/config/config.yaml \
  --backend <authorized-backend> --model <authorized-model> \
  --context <file1> <file2> ... \
  --output <session-dir>/consistency_report_stage2_scenes.md
```

Grouped mode is selected by passing more than one document; it is not a flag.
The `...` is a placeholder for the remaining literal paths, not a glob. The
input order keys the output sections and the manifest. The CLI rejects duplicate
paths, so de-duplicate the list first.

Size the output ceiling before a large batch. `check_consistency.py` reads
`CG_CONSISTENCY_MAX_TOKENS` (default `32000`) for `max_tokens`, and the
`claude-code` backend forwards it as `CLAUDE_CODE_MAX_OUTPUT_TOKENS`. Eight
scenes of findings plus a cross-scene section is several times a single-scene
response, so raise it up front (`CG_CONSISTENCY_MAX_TOKENS=64000 python3 <repo>/session_doc/...`)
rather than hitting an auto-continue seam that can break the grouped marker
protocol. However, `codex exec` has no output-token flag, so `--backend codex-cli`
ignores it (CampaignGenerator #414): on that backend, output from a large batch
that gets cut off fails the grouped protocol check and stops the run — say that
the ceiling was not enforced; do not assume it applied.

The grouped command is fail-closed. If it reports any setup, login, model,
timeout, empty-result, context, grouped-protocol, or validation failure:

- stop Stage 2;
- do not build or update the Stage 2 review page or sources manifest;
- do not quietly retry per scene, split the batch, or switch backends or
  providers. A changed call shape is a different run: do it only after telling
  the user, and record it as that;
- preserve any older report as historical output, not evidence that this run
  succeeded. A failed run leaves the previous report untouched, so check its
  timestamp.

The grouped engine requires every scene-level finding to include a single-line
**Target text** excerpt that occurs verbatim in the scene assigned to that
section, and it rejects the run when one does not. Never hand-repair a rejected
run: do not move a finding to the section where it seems to belong, trim an
excerpt until it matches, or edit the report until it parses. Re-run instead.
Cross-scene misattribution is the failure grouping introduces, and this check
is what catches it.

The engine also derives per-scene review anchors from exact wrong-form matches
in the supplied correction glossaries. These anchors are attention aids, not
rulings: apply glossary exceptions and `DO NOT CORRECT` rulings, and never turn
a match into an automatic edit.

Read and count the grouped report body yourself. Its shape is
`# Grouped Consistency Report`, then one `## D01 — <path>` section per scene in
the order passed, then `## Cross-document findings`; a clean scene is the
literal word `CLEAN`. Count `**Location**` within each `## D` section and
reconcile the per-scene totals with the command summary. Do not use a
single-document heading count for grouped output. Review the cross-document
section as new findings, not a recap. Grouped mode is stricter about the
`**Location:**` variant that makes single-document runs report a false zero:
there, format drift is a protocol failure that stops the run rather than a scene
quietly reported clean. Peer scenes are not evidence for each
other: two scenes agreeing on a name does not make it right, so never pick a
winner by frequency.

After a successful grouped run, write the Stage 2 sources manifest with the
complete ordered `documents_checked` list plus the CLI telemetry (`model_calls`,
`shared_context_chars`, `target_chars`, and `repeated_context_chars_avoided`).
Adjudicate the grouped report against transcript and campaign evidence before
building review cards; the model report remains advisory.

This is the load-bearing stage because scene extractions contain quote blocks
that narration may reuse literally. A fix made only in `session-summary.md` can
be undone later if the scene extraction still carries the bad quote or wrong
attribution.

VTT adjudication is not optional here. A quote is a span of the tape or it is
not, and no grounding doc can settle one. For every flagged quote, go to the
transcript per `consistency-check`, and watch for its two highest-value catches:

- **Retracted GM slips**: a name the GM misspoke, was corrected on, and fixed on
  tape, which the extractor captured uncorrected. Grep ±20 lines for
  `"I meant"`, `"sorry"`, `"you're right"`, `"hold on"`, `"different character"`.
- **A garble that fused two characters**: one invented name can hold two PCs'
  actions; a blind glossary replace then credits one character's deeds to
  another and looks more canonical afterwards. Read every instance in context
  and discriminate by class feature before replacing. A race+class pair
  matching nobody in the party roster ("the tortle barbarian") is the loudest
  signal.

When correcting quote-level transcription drift:
- Preserve speaker attribution and table tone.
- Add an italic editorial note in the speaker attribution explaining the
  discrepancy between raw ASR capture and prep canon, so the next narrator pass
  has an audit trail. Example: `**GM** — *voicing Prutha (transcript per
  session-prep canon; raw Otter capture said "my uncle Seidan comes for
  everyone" — a mishearing of "great-uncle said dawn")*`
- Do not strip table chatter, jokes or player improvisations the table values.
  Some flagged "errors" are intentional flavor; the Phandalin "blacklist" /
  "blood money list" terminology is real out-of-character table vocabulary, so
  preserve it.

In the per-scene shape, after each scene's fixes ask whether to continue or
revisit; do not auto-advance. In the grouped shape that gate moves to the review
page (or chat, for 3 or fewer rulings): the grouped report is advisory until the
user rules, and every finding needs an explicit ruling before an edit lands.
Finding counts here routinely exceed the 3-ruling threshold.

### 6. Stage 3: Narration

If final narration exists, check it last.

Narration findings usually indicate upstream fixes or a narration rerun rather
than direct prose edits. Direct edits are acceptable only when the user asks and
the fix is narrow.

### 7. Report Format at Each Stage

Always present findings as a severity-ranked table before asking about fixes.

Severity rubric:
- `Critical`: contradicts established canon or would confuse players if shipped.
- `Moderate`: correct event, wrong framing, wrong attribution, or voice conflict.
- `Minor`: proper noun, pronoun, one-word transcription, local inconsistency.
- `Trivial`: style, defensible flavor, or already-deferred table vocabulary.

Severity orders review; it does not authorize a fix. Mark canon judgments as
`GM ruling needed`, even when Critical, and never auto-apply them. Apply the
`consistency-check` false-positive filters before placing a finding in the
table.

Never auto-advance on a zero count from the banner. `check_consistency.py`
counts the literal string `**Location**`, but models routinely emit
`**Location:**`, so `No issues found.` can be a false negative while the body
lists a dozen issues. Derive your own count from the saved report: the finding
delimiter changes from run to run, so no single pattern is safe (`grep -c "^### "`
can return 0 on a report with twelve findings, and `^- \*\*` can return 48
against 12). Run every candidate pattern, read enough of the body to see which
matches, and record the delimiter you counted. Advance automatically only when
your count is zero and you have read the body. Grouped Stage 2 counts by its
per-document sections (step 5). If the backend reported an auto-continuation,
inspect the report for a seam before believing any count.

### 8. Fix Propagation

After all approved fixes, sweep for residual bad patterns across every stage
artifact:

```bash
grep -nF "<whole bad clause>" "$SESSION"/gm-assist.md "$SESSION"/gm-assist-update.md \
  "$SESSION"/<stage-0 source, if named otherwise> \
  "$SESSION"/session-summary.md "$SESSION"/narration/enhanced_sections.md \
  "$SESSION"/scene_extractions{,_new}/0*.md 2>/dev/null | grep -v ".prev\|.reviewed\|.scaffold"
```

Use `grep -F` with a whole distinctive clause, never a short token. For example,
`Mechanis` also matches `Mechanist`, so it reports a regression that never
happened. If a bad pattern remains in an unchecked or untouched file, surface it
and ask whether to apply the corresponding fix.

**Upward propagation matters most.** The Stage 0 source is the pipeline's input:
`enhance_summary` reads it, and a ruling applied only at Stage 1 is re-injected by
the next run. When the sweep finds residue in the Stage 0 source, say that a
rerun would undo the work, then ask the user to choose: edit it in place, write a
`-update.md` alongside it, or accept the regression. If a prior run already
edited that file, it is no longer a preserved original, and editing in place is
the honest choice.

A flag written into a regenerated file does not survive. Scene extractions are
rebuilt, so a to-do or "needs a GM call" marker added there is lost on the next
run. When a ruling creates future work, ask before filing it, then write the
durable copy to `notes/issues/YYYYMMDD_slug.md` and reference it from the inline
flag.

Never edit `logs/*_enhance_summary.md`. It is the run log, and residue there is
expected; name it as out of scope.

Check the declared grounding and party files from step 0 for propagation; a
VTT-confirmed correction may also affect a timeline or a per-character note.
Check the direction before editing: in one run the GM asked for a grounding-doc
fix and the docs were already right; the recap was the wrong one. Survey first,
then say plainly which file was actually wrong. Never bulk-replace a name, title, color, or other
ambiguous token across the campaign; enumerate and read each hit first. Put any
known but unapplied sibling or grounding-document correction in `carry_forward`.

### 9. Stage Manifests

The `consistency-check` sources-and-rulings manifest is required at every stage.
Staging changes its granularity:

- Write one manifest per stage:
  `consistency_stage0_gmassist.sources.yaml`,
  `consistency_stage1_summary.sources.yaml`,
  `consistency_stage2_scenes.sources.yaml`, and
  `consistency_stage3_narration.sources.yaml`.
- Copy the approved `prep_selection` block into every stage manifest unchanged.
  Stage-specific inputs such as the Stage 0 source recap are ordinary context
  and do not change the prep-only total.
- Stage 2 uses one manifest for the stage. Record a `scenes` list with per-scene
  counts and rulings. For grouped mode also record `grouped: true`, the ordered
  `documents_checked`, CLI telemetry, and a separate `cross_scene` list.
- Record the transcript used for quote verification and the transcript manually
  consulted for VTT adjudication. A manually read transcript is provenance, not
  a `--context` input.
- Preserve `document_class`, `speaker_map`, `vtt_adjudicated`, and a status on
  every `carry_forward` item. Carry unresolved items into later stages of the
  same run and close them there when evidence settles them.
- Validate every manifest by parsing it as YAML.

### 10. Final Summary

End with:
- stages run and issue counts taken from report bodies
- stages `NOT RUN`, with the missing artifacts stated plainly
- fixes applied per stage
- findings rejected, deferred, or unresolved
- what deterministic quote verification and manual VTT review caught
- whether prep was available
- whether `zoom-summary.md` was available, with its scorecard: which findings it
  caught and which it got wrong
- propagation sweep result and merged carry-forward items
- recommended next action

If Stage 2 did not run, say that the per-scene verbatim layer was not exercised
and that the step 2b sweep covered it only in part. Offer to write
`consistency_report_stage<N>_<artifact>.md` beside each stage's `.sources.yaml`,
matching any prior-stage reports in the session; step 0 of the next run reads
them. Record `resolution.open_items` even when empty, and put anything a stage
could not settle there rather than in prose.

Likely next actions:
- rerun `session_doc.py` from corrected upstream artifacts
- rerun narration from corrected scene extractions
- share the session doc with players
- revisit a stage with unresolved Critical or Moderate findings

## Batch Review Page

This replaces each stage's interactive adjudication only. Read the full shared
contract at [CONTRACT.md](../_shared/review-artifact/CONTRACT.md) before building a
queue.

When a ruling depends on uncertain recorded wording and matching audio is
available, include an inline original-audio player on that card. The GM
preferred this layout in Hillsfar chapter 38. Follow the shared
[audio-evidence pattern](../_shared/review-artifact/AUDIO.md) for the clip,
transcript/ASR comparison, provenance, and unchanged decision gates.

Use one page per stage. Do not combine all stages into one end-of-run review:
the user must rule on a stage, approved fixes must be applied, and only then may
the next stage run against the corrected input.

For every stage:

1. Run the consistency check and present the severity-ranked table in chat.
   Stage 2 is the exception to the single-document call shape: use the grouped
   invocation defined in step 5, then consolidate its per-scene and cross-scene
   findings into this stage's one table.
2. Auto-apply only Trivial items (list them, do not ask) and unambiguous
   corrections with exactly one right answer: a two-word factual correction, or
   a proper-noun spelling already settled in the glossary or entity registry.
   Name their count and touched files in the review `footer`. Everything else
   (every Critical, Moderate and Minor needing judgement) becomes a card. So does
   any real-name scrub in a speaker label: it asserts who said the line, which is
   an attribution change, not a mechanical fix.
3. Create `<session-dir>/staged_review/review_items_stage<N>.json` using the
   shared input schema, with its own `reviewId` (e.g. `<chapter>:stage-<N>`).
   Every Critical, Moderate, or Minor judgement call gets one item; reuse the
   table number as a stable id such as `s1-03` (stage 1, finding 3). At most 100
   decision items per page; above that, split the queue into pages, each with
   its own review ID, item subset and decisions file, covering every item once.
   Set `eyebrow` to `<campaign> · <chapter> · stage N — <filename>`. Per the contract's multi-page
   rule, each stage has its own items, page and decisions files, so a later
   stage never overwrites the question an earlier one asked.
4. Render the page:

   ```bash
   REVIEW_PAGE="$SKILL_ROOT/_shared/review-artifact"
   python "$REVIEW_PAGE/build_review.py" --save local \
     --in  <session-dir>/staged_review/review_items_stage<N>.json \
     --out <session-dir>/staged_review/review_stage<N>.html
   ```

5. Prefer starting `serve_review.py` with that stage's page, items, and decision
   paths (`--out <session-dir>/staged_review/decisions_stage<N>.json --host
   <current tailscale IPv4> --port <port>`), following `tailscale-publish` for
   bind address, lifetime and reuse of a healthy server. GET the capability URL
   once to confirm it serves and shows **Save to VM**, give the user that URL,
   and keep it running until the save is read back. Otherwise give the HTML
   path. Never poll. Resume only after **Save to VM** succeeds, they paste the
   exported JSON, or they point to the downloaded file.
6. Save the export as `<session-dir>/staged_review/decisions_stage<N>.json` and
   validate it: `python "$REVIEW_PAGE/read_decisions.py" --in
   <session-dir>/staged_review/decisions_stage<N>.json --items
   <session-dir>/staged_review/review_items_stage<N>.json`. It exits non-zero on
   an unsaved, stale or foreign export. Then apply the approved fixes, group all
   discussed items with their notes into one chat pass, and carry unmarked ids
   forward as unresolved. Then advance to the next stage.

Each card follows the review-artifact Card standard (`CONTRACT.md`): the exact
before and after go in `edit`, and every card you are not confident about
carries your pick in `guess`/`guessWhy`. Each card must state the actual
consequences of both choices and say which file each fix lands in; one page
often spans a scene, `gm-assist.md` and a glossary. Where the audit may be wrong
because its grounding source is stale, say so in `ev` with evidence for both
sides; those are the most valuable cards. A finding that carries a prior GM
ruling (step 0) quotes it in `ev`. Write each card to the stage's own items file
named above.

```json
{ "id":  "s1-03",
  "t":   "Manshoon in person, or a simulacrum?",
  "y":   "Edit <code>entity_registry.yaml:2361</code> to drop “appears as Manshoon’s Simulacrum.” The recap and both grounding docs are correct; the registry is the stale side.",
  "n":   "He was a simulacrum. The recap, campaign_state and world_state get corrected instead.",
  "ev":  "All four checks ruled against the recap citing the registry under “canon outranks generated docs.” But <code>20260810_race_to_the_vile_door.md:28</code> rebuilds him as “the real man, depleted” at CR 12." }
```

Verdict mapping:

| verdict | action |
|---|---|
| **approve** | Apply the card's stated fix, then run the propagation sweep across every touched artifact |
| **reject** | Leave files unchanged and log the finding as deferred |
| **discuss** + note | Read the note first. GMs often write the ruling itself there ("Fix to Norbus", "It was on Valphine"); an unambiguous note is a ruling, so apply it without another round of questions. A canon ruling may belong in a grounding doc. Take it to chat only when the note is ambiguous or asks you to check something first |
| **discuss**, no note | Return all such findings to chat as one grouped pass |
| **unmarked** | Keep unresolved; do not silently treat it as rejected or advance past unresolved Critical findings without saying so |

Never infer approval from an HTML or queue file's existence, mtime, or browser
storage. Only pasted or saved decision JSON authorizes edits.

Grounding-doc rewrites still stop. `campaign_state.md`, `world_state.md`,
`planning.md` and the party roster are CampaignGenerator outputs: an approved
card implying a change to one means fixing the source and regenerating, never a
hand-edit. Say so on the card's `y` when it applies.

An approval on the page authorizes the stated file edit, not an external action
such as posting a GitHub comment; obtain separate confirmation immediately
before that visible action, and record the resulting URL in the manifest. An
accepted fix still receives the full propagation sweep, including sibling
artifacts outside the page's review scope, and every section of each sibling
(Summary prose, Scenes bullets, Items), not just the first place the fact
appears. Review scope
and propagation scope are different: do not silently broaden the former or
truncate the latter.

Manifest each ruling like any other (step 9), noting it came via the review page
and whether a `discuss` item was settled from the note or needed back-and-forth.

## Notes

- This skill is intentionally heavy. It exists for sessions that matter: chapter
  releases, sessions shared externally, sessions whose narration already went
  wrong. For a quick check of one document, use `consistency-check` directly.
- Method lives in `consistency-check`; sequencing lives here. Put a lesson about
  how to check there; only staging, gating and propagation rules belong here.
- Skipping prep collapses the value of this skill. Prep wired into every stage is
  why the staged pattern beats a one-shot check.
- Use the full campaign-standard context set; do not reintroduce the raw
  registry into `--context`.
- Stages fail differently: gm-assist on names (prep and glossaries catch it),
  session-summary on numbers, attribution and ordering (only the VTT), scene
  extractions on verbatim quote fidelity (only the VTT), narration on voice
  drift. Expect a poor report hit-rate on the enhanced and verbatim stages and
  say so.
- Grouped Stage 2 is a call-shape change, not a review-gate change. It removes no
  human checkpoint. If a grouped report ever auto-applies anything, glossary
  anchors included, that is the bug.
- The OOTA Ch 65 Stage 2 run (2026-08-27) is why step 0 reads `.sources.yaml`
  first: it carded a question the Stage 0 manifest had already ruled on the
  opposite way, and that earlier ruling was right. A prior ruling makes a finding
  a conflict to surface, never a question to re-ask.
- The Phandalin Ch 41 run (2026-05-17) was the discovery case: 11 prep-canonical
  issues survived a late-stage one-shot check that returned "no major issues",
  and were trivially catchable at Stage 0 with prep wired in.
- See `$CAMPAIGNS_ROOT/STAGED_CONSISTENCY_HOWTO.md` (`$CAMPAIGNS_ROOT` defaults
  to `~/src/campaigns`) for the methodology rationale and pipeline diagram.

Do not commit unless asked.
