---
name: session-summary-consistency
description: Quote-level consistency check on scene_extractions_new/ or scene_extractions/ for VTT transcription errors, garbled phrases, proper-noun misspellings, and clarity issues in verbatim quote blocks. Use for session-summary-consistency [session-dir].
---

# Session Summary Quote Consistency Check

Check the verbatim quote blocks in `scene_extractions_new/` or
`scene_extractions/` for VTT transcription errors, garbled phrases, proper-noun
misspellings, and pronoun or clarity issues. Propose fixes before touching
anything; apply only fixes the user approves, apart from the narrow auto-apply
class in Batch Review Queue.

This skill is quote-level only. It does not check scene summaries for canon
facts, mechanical accuracy, or prose quality, except for player-name scrubs
described below. It restores what was said, meaning it fixes transcription
errors; it does not smooth grammar, style, or voice. For higher-level campaign
consistency, use `consistency-check`. For VTT cleanup before extraction, use
`vtt-spell-pass` if available. Voice-aware sentence smoothing belongs to the
narration layer, not here.

## Hard invariants

- Batch reviews must produce `<session-dir>/quote_review/review.html`, a
  standalone interactive page built with the shared review-artifact builder
  (`--save local`) and served over Tailscale (`serve_review.py`). Markdown and
  JSON are supporting artifacts, not substitutes for the HTML page.
- Ask the review mode at the start of every run (Step 0); do not remember a
  default across runs.
- Do not apply edits merely because the workflow found likely fixes. User
  approval is the gate, apart from the narrow auto-apply class in Batch Review
  Queue.

## Inputs

- `session-dir`: the `summaries/YYYYMMDD/` directory to check. Default to CWD
  only when it is already a session directory. If CWD is a campaign root, ask
  which session to use or choose the most recent `summaries/*/` that has a scene
  extraction directory.
- Scene files are in `<session-dir>/scene_extractions_new/` or
  `<session-dir>/scene_extractions/`. Detect whichever exists and call it
  `<scene-dir>`.
- Corrections glossary is at
  `<campaign-root>/notes/vtt_transcription_corrections.md`.

## Workflow

### 0. Choose the Review Mode

Before locating anything, ask in chat and wait for an explicit answer:

> Review the proposed quote fixes on a review page, or here in chat?
> - Page: one standalone page for the whole run; mark the rulings at your own
>   pace and export once with Copy output or Save output.
> - Chat: the grouped proposal report and "apply all / selective / item ids".

Ask this every run; do not remember a default. On the page route the per-scene
counts and category totals are still given in chat, but the rulings move to the
page. See Batch Review Queue below.

### 1. Locate Files

Find the scene extraction directory:

```bash
ls <session-dir>/scene_extractions_new/ 2>/dev/null || ls <session-dir>/scene_extractions/
```

If neither exists, tell the user and stop. Scene files are expected to be named
`NN_<slug>.md` and contain `## Verbatim moments` sections.

Walk up from `session-dir` to the nearest ancestor containing `.mneme/` to
establish the managed campaign root. **If there is no `.mneme/` ancestor, stop
and ask the GM for a session directory in the intended managed campaign.** Read
`<campaign-root>/notes/vtt_transcription_corrections.md`; it is the
primary reference for known proper nouns and mishearing patterns.

Also check for `docs/entity_registry.yaml` or `docs/entity_inventory.md` at the
campaign root. The glossary documents mishearing patterns; the registry is the
identity authority for canonical spelling, aliases, and known entities. Use both
when a name-like garble's referent is uncertain.

### 2. Read Scene Files

Read every `*.md` in `<scene-dir>`. For each file:

- Extract every quote block under `## Verbatim moments`, usually lines inside
  Markdown blockquotes.
- Note the scene filename, line number, and speaker label above each quote.
- Sweep speaker labels and `## Scene summary` prose for player-name leaks.

Do not quote-correct or reword `## Scene summary`. The only exception is the
player-name scrub rule below. If a summary-level garble cannot be safely scrubbed
as a name replacement, flag it as an upstream scene-extract issue rather than
rewriting the summary.

### 3. Classify Quote Problems

For each quote problem, classify it:

| Category | Meaning | Action |
|---|---|---|
| VTT mishear | Single word or name is phonetically garbled and the correction is clear | Replace with corrected word |
| Proper noun error | Name is misspelled and canonical form is known | Replace with canonical form |
| Garbled phrase | Multi-word phrase is scrambled but meaning is reconstructable | Replace with reconstruction and bracket uncertain words |
| Unrecoverable | No reconstruction is possible | Replace with `[inaudible]` or `[inaudible -- probable "X"]` if a guess exists |
| Grammar/pronoun error | Wrong pronoun, article, or verb changes meaning | Replace with correct form |
| Duplicate across scenes | Same garbled line appears in multiple scene files | Flag each instance for the same fix |

Cross-reference rules:

- Check every proper noun in a quote against the glossary. If a name appears in
  a wrong-form column, consider the paired canonical correction.
- Context overrides the glossary for identity. The same garble can map to
  different names in different scenes, so confirm against the scene summary,
  surrounding dialogue, and entity registry before applying. Example:
  `Alley`/`Alle` phonetically matches the glossary alias for A'lai, but the
  scene summary made one instance clearly Alkrist ("...didn't realize what was
  going on"). Never blind-apply a glossary alias to a name-garble; surface
  identity calls for user ruling.
- Watch for glossary-substitution artifacts where an earlier replacement left
  doubled reads or false choices, such as the same referent appearing as both
  sides of an "X or Y" phrase. Example: `Semenor`/`Fembidor -> Fembris Lancer`
  produced "one of Fembris Lancer or, Fembris Lancer". The same duplication can
  pose as a real choice: "the man or the bowl cut" read as two things, but "the
  bowl cut" was a mishearing of the same person's name (Tadric). Reconstruct to
  a single clean form.
- Do not assume a suspicious name variant is an authentic nickname. Check the
  registry, glossary nickname entries, and DO-NOT-CORRECT list first. If neither
  corroborates it, surface it for user ruling. Example: "Grygumite" is a real,
  recurring GM nickname for Grygum; "Gaz" and "Dad" for Daz looked the same way
  and were plain mishearings, caught only after the GM corrected them.
- Once a garble is confirmed, search the whole scene set for phonetically
  similar variants before calling the fix complete. Example: `Bolkut`,
  `Boldcut`, `bald cat`, `bowl cut`, and `bolt cut` were all one mishearing of
  Tadric, found in separate rounds because each pass searched only the spelling
  already flagged.
- Use the scene summary as ground-truth paraphrase for meaning, not exact
  wording.
- Use surrounding dialogue to resolve garbled phrases.

Speaker label and player-name rule:

- Speaker labels must use the character name or `GM`, never the player's real
  name.
- Use the campaign's own glossary `## Player names -> characters` section for
  the mapping. Do not hardcode player names; they vary by campaign (Out of the
  Abyss: `Joe -> Thorin`, `Gabe -> Zalthir`, `Mike -> Daz`, `Ben -> Grygum`,
  `Kostadis (Roussos) -> GM`).
- Label format varies across scenes, including `[GM]`, bold names, or other
  Markdown forms. Sweep every scene's labels before producing the report; one
  scene labelled the GM `**Kostadis Roussos**` 47 times while its siblings used
  `[GM]`.
- A real-name scrub in a speaker label is an attribution change, not a
  mechanical fix: replacing a player's name with a character name asserts who
  said the line, which `consistency-check` step 5 classes that way (Gabe ->
  Zalthir, where the speaker was actually Daz). Always propose it for a ruling,
  a card in batch mode, and never apply it on confidence.
- Apply the same player-name scrub to `## Scene summary` prose. This is a name
  replacement, not a summary rewrite. Summaries leak the GM's real name
  (`Kostadis laid out three options...`, `per Kostadis`) and can carry Otter
  garbles (`go to "LI"` -> A'lai); flag a garble you cannot safely scrub as an
  upstream scene-extract issue.
- Player names inside verbatim quote content may be left as-is when they are
  actual out-of-character table speech, but flag them as observations for the
  user.

Do not change:

- Genuine speech disfluencies, repetitions, false starts, `um`, or `uh`.
- Grammar, run-ons, or phrasing that reflect how someone actually spoke. The
  verbatim quote is a record, and it is the raw material the voice files are
  built from; grammar-smoothing it here would erase the very evidence that
  calibrates them.
- Profanity or table vocabulary. Reproduce profanity faithfully; "passes" ->
  "asses" only when the correction is already in the glossary.
- Clearly marked out-of-character crosstalk.
- Numbers, dice results, or mechanics, even if oddly phrased. A number inside a
  quote may be corrected only when the transcripts settle it, and always as a
  ruling (a card in batch mode), never auto-applied, because numbers feed
  mechanics rulings downstream.
- Speaker attribution without user confirmation. Flag suspected attribution
  errors as notes.

### 4. Produce a Proposal Report

Group findings by scene file. For each issue, show:

```markdown
**Scene N - `filename.md`**

Line <N> - [Category] ([Speaker])
> Original: "quoted text with the problem"
> Proposed: "corrected text"
Reason: one sentence explaining the correction.
```

Include a summary table:

| Category | Count |
|---|---:|
| VTT mishear | N |
| Proper noun error | N |
| Garbled phrase | N |
| Unrecoverable -> [inaudible] | N |
| Grammar/pronoun | N |
| Duplicate across scenes | N |

If the user chose the page at Step 0, follow Batch Review Queue below and link
`<session-dir>/quote_review/review.html` as the primary deliverable. Summarize
per-scene counts and category totals in chat. A Markdown report may supplement
the page. If the user chose chat, the report stays in chat.

### 5. Wait for User Approval

After presenting the report, ask:

> Want me to apply all of these, or go through them selectively?

Supported responses:

- `apply all`: apply every proposed fix.
- `selective`: walk through the report item by item and apply only confirmed
  fixes.
- Item ids or ranges: apply only those accepted ids, and leave the rest.
- `none` or `just the report`: stop without editing.

### 6. Apply Fixes

For each approved fix, edit the scene file with enough surrounding context to make
the edit unique (parallel edits across different files are fine; apply edits sequentially
within the same file). If the exact string cannot be found because the file changed,
search for the current line and retry with fresh context.

After edits, verify that original target strings no longer remain:

```bash
grep -rn "<original garbled string>" <scene-dir>/
```

Any remaining hits mean a fix was missed or a duplicate variant exists. Inspect
and either apply the approved fix or report why it remains.

### 7. Feed Confirmed Garbles Back to the Glossary

This pass catches classes that `vtt-spell-pass`'s deterministic scanner
structurally cannot: lowercase name-garbles (`glabbagel`), sentence-initial
one-offs it filters out (`Ragum`, `Dorin`, `Hulkrist`, `Demonor`, `Fembrance`),
and meaning-dependent real-word swaps (`fake` -> point, `teeth` -> tea). So it
is the natural place to grow the glossary.

After approved fixes are applied, identify new VTT patterns not already in
`notes/vtt_transcription_corrections.md` and ask:

> Found N new VTT patterns not yet in the glossary. Want me to add the safe ones?

Only add safe, non-word garbles. Real English words are context-dependent and
must not become global replacements because the applier is case-insensitive
across the whole transcript.

Safe examples:

- `glabbagel -> Glabbagool`
- `Ragum -> Grygum`
- `Hulkrist -> Alkrist`
- `Demonor('s) -> Deneir('s)`
- `Fembrance -> Fembris`
- `graffled -> grappled`
- `stinge -> singe`
- `abald -> Avowed`

Unsafe examples:

- `teeth -> tea`
- `high -> ki`
- `fake -> point`
- `snake -> sneak`
- `allowed -> Avowed`

Append only user-approved safe pairs to the appropriate glossary section. This
closes the loop: what this pass confirms once, `vtt-spell-pass` applies
automatically next session. If the
user confirms a suspicious variant is authentic table speech or a nickname, add
it to the glossary's DO-NOT-CORRECT area instead of the garble table.

## Batch Review Queue

Use this when the user chose the review page at Step 0.

Read [CONTRACT.md](../_shared/review-artifact/CONTRACT.md). Resolve `$SKILL_ROOT` from your harness's global Harness Runtime Mapping.
All review files live in the session directory under
`<session-dir>/quote_review/`, not in a scratch location, so the run leaves an
audit record beside the scenes it changed. Create the required standalone
`<session-dir>/quote_review/review.html` with Approve, Reject, Discuss, notes,
Copy output, and Save output controls. Use the shared builder rather than
inventing a separate review UI:

```bash
REVIEW_PAGE="$SKILL_ROOT/_shared/review-artifact"
mkdir -p <session-dir>/quote_review
python "$REVIEW_PAGE/build_review.py" --save local \
  --in <session-dir>/quote_review/review_items.json \
  --out <session-dir>/quote_review/review.html
python "$REVIEW_PAGE/serve_review.py" \
  --page <session-dir>/quote_review/review.html \
  --items <session-dir>/quote_review/review_items.json \
  --out <session-dir>/quote_review/decisions.json
```

This skill builds one page per run, so the plain names are correct, and the
`--out` html stays on that one path for the whole run.

Keep exact edit data in `<session-dir>/quote_review/quote_consistency_review.json`;
map the same stable IDs into the shared-schema `review_items.json` fields `id`,
`t`, `y`, `n`, and `ev`. Show file, line, category, speaker, original, proposed text,
and evidence on every card, including any associated label edit. Escape all
transcript text before placing it into trusted HTML fields.
Use a run-specific `reviewId` (e.g. `<campaign>:<chapter>:scene-quotes:<YYYYMMDD-HHMM>`) and `outputName: decisions.json`. Follow the review-artifact **Card standard** (`CONTRACT.md`): put the exact before → after in `edit` (rendered first in bold), and put your pick in `guess`/`guessWhy` on every card you are not confident about.
Verify the generated page contains every queued ID and preserves the exact
proposals. Link the HTML page in the final response; JSON/Markdown alone does
not complete a batch review. Keep per-scene counts and category totals visible
in the page or accompanying chat summary.

### What is auto-applied, footer only

A quote fix needs no ruling only when two independent transcripts agree on the
correction, or it is a plain homophone with exactly one possible reading. The
glossary/registry settling a proper noun AND the surrounding dialogue confirming
the referent also counts:

- Glossary/registry proper nouns whose corrected form is confirmed in a second
  transcript (`Helspergaster` -> House Margaster; `Brewerdin` -> Vukradin).
- Plain homophones with one possible reading (`and no true power` -> `and know
  true power`; `Constitution safe` -> `Constitution save`).

Nothing else is auto-applied. Player-name / real-name scrubs are not in this
class: in a speaker label, a real-name scrub asserts who said the line, which
`consistency-check` step 5 classes as an attribution change, so it is always a
card. Numbers are never in it either. Apply this class before building the page
and list the count and the files in the page `footer` and the chat summary.

### What is always a card

- Reconstructions: any fix that splices two transcripts, or where both
  transcripts are garbled and you are proposing the intended words. Say in `ev`
  which transcript said what.
- Identity calls: a name-garble whose referent is uncertain or could map to more
  than one entity.
- Possible authentic coinages: a variant that might be a real table nickname or
  in-character malapropism rather than a mishearing. The DO-NOT-CORRECT list
  exists because that call was got wrong before (`find-us fee`, `Big Al`,
  `Orcanese`). Check the glossary's garble lists and DO-NOT-CORRECT first, and
  say in `ev` that the check found no corroboration rather than asserting it is
  an error.
- Unrecoverable lines where the choice is between `[inaudible]` and a bracketed
  guess.
- Player names inside quote content: they may stand; whether they do is the
  user's call.
- Player-name / real-name scrubs in speaker labels and scene summaries. Say in
  `ev` which character the glossary mapping gives and whether the tape or the
  other transcript confirms that speaker.
- Numbers inside a quote, and only when the transcripts settle them. Say in
  `ev` which transcript gives which number.

### Cards and decisions

Use stable ids like `s03-04`: scene number, then the finding number within that
scene. Include:

```json
{
  "id": "s03-04",
  "t": "Scene 03 (line 120) — Brewbarry — VTT mishear",
  "edit": "Brube's world → Brewbarry's world",
  "y": "Replace `Brube's world` with `Brewbarry's world` in `scene_extractions_new/03_example.md`.",
  "n": "Keep `Brube's world` verbatim as transcribed.",
  "ev": "The alternate transcript and surrounding dialogue identify Brewbarry.",
  "guess": "approve",
  "guessWhy": "Matches the glossary and alternate transcript."
}
```

Keep full structured edit metadata (file, line, category, speaker, original, proposed) in `quote_consistency_review.json` keyed by the same `id`.

Give the user the server's capability URL and keep it running. After **Save to
VM** succeeds, or after the user supplies Copy output or a downloaded decision
file, validate its reviewId and item IDs against this run before applying
decisions. Save pasted or downloaded output to
`<session-dir>/quote_review/decisions.json` first:

```bash
python "$REVIEW_PAGE/read_decisions.py" \
  --in <session-dir>/quote_review/decisions.json \
  --items <session-dir>/quote_review/review_items.json
```

Do not apply anything from a read that did not exit 0. Explicit chat approvals
supported in Step 5 also remain valid; merely generating or opening the page is
never approval, and only saved decisions authorise changes. Map decisions this
way:

| Decision | Action |
|---|---|
| approve | Apply the exact edit, then run verification grep |
| reject | Leave the quote as transcribed and log the ruling |
| discuss + note | Follow the note; confirmed coinages go to DO-NOT-CORRECT |
| discuss without note | Bring the item back to chat for ruling |
| unmarked | Leave unchanged and mention it in the summary |

Outside the auto-apply class above, apply only after explicit user approval.
Even in a batch queue, do not silently edit files based on confidence.

## Conventions

- Bracket notation for preserved artifacts:
  `[Corrected form; VTT: "original garbled text"]`.
- Inaudible tag: `[inaudible]` for total loss;
  `[inaudible -- probable "X"]` when context suggests a likely word.
- Unclear tag: `[unclear -- possibly "X" or "Y"]` when two interpretations are
  equally plausible and the distinction matters.
- A quote can be garbled while the summary's paraphrase is accurate. Fix the
  quote to match the intended speech, not to copy the summary wording.
- This skill does not update session-summary or gm-assist docs. Flag any
  upstream errors as out-of-scope observations.
