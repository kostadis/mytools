---
name: vtt-spell-pass
description: Clean up Otter/Zoom VTT transcripts for a D&D campaign — applies the known-misspellings glossary and prompts the user about unrecognised proper nouns. Invoke as /vtt-spell-pass [vtt-path].
tools: Read, Glob, Grep, Bash, Edit, Write, AskUserQuestion, TaskCreate, TaskUpdate, ToolSearch, WebFetch
---

# VTT Spell Pass

Clean up a campaign session's VTT transcript with two complementary passes:

1. **Known-misspellings pass** — apply every wrong→right replacement already
   recorded in the campaign's corrections glossary.
2. **Unknown-proper-noun pass** — flag every Capitalised token (or run) in
   the transcript that is **not** in the campaign's known-names set
   (glossary canonicals + NPC dossiers + extras). Treat each unknown as a
   suspect new misspelling. Ask the user, one at a time, what each one
   should map to (or whether it's a real new name to add to the known set,
   or table-chatter to ignore).

The user's stated invariant: *"I know all the NPCs. If a proper name appears
in a transcript that isn't in our notes, it's a misspelling."* The skill
operationalises that: the unknown set IS the candidate-misspelling set.

**Where this sits:** after `/speaker-attribution` (or `/transcript-rebuild`), before
`/staged-consistency` phase 0 and `enhance_summary`. For an unlabelled archive with a
separate attributed `.speakers.vtt`, run the glossary against the unlabelled archive —
never on a `.speakers.vtt`, where the glossary's player→PC rows would rewrite the
speaker labels — and carry the approved labels onto the generated cleaned tape.
Native Zoom archives may already contain human display-name labels; retain those
archive labels and apply corrections only to cue bodies. Do not run player→PC rows
over speaker prefixes or manufacture an extra speaker layer merely to fit a filename
convention. Full order: `~/src/CampaignGenerator/docs/design/SkillPipelineOrder.md`.

## What this skill delivers — read this before Phase 5

**The deliverable is a set of entries in `transcript_corrections.yaml`, not a
cleaned `.vtt`.**

A session's `<stem>.transcript.cleaned.vtt` is *generated* by
CampaignGenerator's `sd_corrections apply` from that cue-indexed record
(issue #250 R4); the raw `<stem>.transcript.vtt` is the archive and is never
written. So this skill never writes either file. It writes a **candidate**
transcript to scratch, and Phase 7 converts the candidate's diff into record
entries the GM reviews.

This is not bookkeeping pedantry. The arrangement that predated the record —
a spell pass writing the cleaned tape directly — put 74 unenumerated
substitutions into Phandalin ch46, three of which inserted a surname nobody
spoke. Every verbatim guarantee downstream is measured against that file. If
you write it here instead of recording the diff, `sd_corrections check`
reports the cues as unexplained and the next `apply` throws the whole pass
away.

Two consequences to keep in mind from Phase 0 onward:

- **Never write a transcript into the session directory.** Not the cleaned
  tape, not the candidate, not a filtered or deduped copy, and not a stray
  `.vtt` of any kind: `sd_corrections` finds the raw tape by globbing every
  non-`.cleaned` `*.vtt` in the directory and demands exactly one, so a
  candidate parked next to the original makes its commands fail. Every
  transcript this pass produces goes to `$SCRATCH`. The one exception is the
  review record: the batch review page's queue, page and decisions files live
  in `<session-dir>/spell_review/` (see Batch review page), so the question the
  GM was asked survives beside the tape. That folder holds `.json`/`.html` only —
  never a `.vtt`.
- **`apply_replacements.py --output` is required and has no default**, and it
  refuses to write a file an existing record claims. There is no `--in-place`.

## The goal is accuracy, not faithfulness to the slip

**Correct a name to its canonical spelling even when the speaker fumbled it**:
a false start, a stumble, a half-remembered name, or the GM's own slip of the
tongue. The exception is a speaker who is **deliberately vague** or wrong in
character: a PC who can't remember a name, an NPC lying, a joke mangling.
Those stay as spoken.

The reason is what the tape is for. The cleaned VTT is the evidence the rest
of the pipeline uses to work out *what happened in the game*: who was met,
which place, which item. A stumble like *"the Element of — the Elemental
Evil"* or *"Gooding — Gundigoot"* is noise about the recording, not a fact
about the game. Kept, it gets read later as a second name or a different
entity. (GM, 2026-10-24: *"if there is a false start, it's better to have the
correct spelling. Unless the speaker is being deliberately vague … the vtt is
being used to figure out what happened in the game, and having precise
wording matters."*)

What this changes in practice:

- **Card guesses** (`guess`/`guessWhy`) lean to Approve on a slip. Never
  propose "keep as spoken" just because the speaker said it that way.
  Propose it only with the in-fiction reason the vagueness is deliberate,
  quoted from the surrounding cues.
- **A false start is corrected, not deleted.** Fix the spelling of the words
  that were said. Don't collapse a repeated phrase into one: if approving the
  substitution would put the same phrase twice in a row, say so on the card.
  The per-cue `was`/`now` text must stay a recognisable reading of the audio.
- **Still one ruling per pair.** This principle sets the direction of the
  default. It doesn't let you apply a correction the GM hasn't ruled on, and
  it doesn't settle a spelling that isn't in the canon chain.

## Required inputs

Detect or ask:

1. **VTT path** — from args, or default to the most recent
   `summaries/*/[Gg][Mm][Tt]*.vtt`. List candidates if ambiguous.
2. **Campaign root** — use the nearest ancestor of the selected VTT's session
   directory containing `.mneme/`. Use that root for the glossary and mneme
   lookup. If there is no such ancestor, stop and report that the session
   does not belong to a managed campaign. The VTT discovery pattern above
   selects the raw session input.
3. **Glossary path** — `<campaign>/notes/vtt_transcription_corrections.md`.
   If missing, abort and tell the user to seed it (this skill assumes a
   glossary already exists in the documented format — see Out of the Abyss
   for the canonical example).
4. **NPC dossiers** — resolve the campaign's `npcs` kind with the shared
   `_shared/corpus/corpus_files.py` helper. Phase 1's staging adapter queries it
   and links only the returned files into scratch for the existing scanners.
   Stop on refusal and report the reason to the GM. A successful declaration
   of zero files gives the scanners an empty directory.
5. **Entity registry — the canonical known-names source.** If
   `<campaign>/docs/entity_registry.yaml` exists, pass it directly via
   `--registry` on **both** scripts (`find_unknowns.py`
   and `cluster_unknowns.py` read it natively — no flattening, no
   `registry.py project` regeneration first, always current with the last
   registry edit). A registry name or alias is, by construction
   (`registry-cleanup/SKILL.md`'s rule), an approved canonical alternate
   name — **never** a mishearing — so it is always safe to treat as known.
   If no registry exists yet but `docs/entity_inventory.md` (its older,
   generated markdown projection) does, fall back to flattening that one
   file per the bullet steps below and pass it via `--extra-known` instead.

6. **Verified-noun dictionaries** — flat, one-name-per-line files of
   confirmed proper nouns (module NPCs, creatures, spells, locations,
   deities) that should be treated as known and therefore never surfaced
   as candidate misspellings. These are *not* the glossary — they are
   pre-verified vocabulary that suppresses false positives and improves
   clustering (dictionary entries also become canonical replacement
   targets). **Auto-detect the conventional flat path
   `<campaign>/notes/proper_nouns_adventure.txt`. Surface what you found
   and ask the user to confirm or add more before running Phase 1.** Pass
   every confirmed flat file to both scripts via `--extra-known` (the flag
   accepts multiple paths).

   Format matters: `--extra-known` treats every non-`#` line as a name, so
   only feed flat one-per-line dumps. Do **not** pass a markdown file raw
   (tables, `- **Name** — description` bullets, prose) — it injects markup
   and prose fragments into the known set and can silently suppress real
   unknowns.

   **Flatten generated markdown sources first.** `notes/vtt_known_additions.md`
   (and `docs/entity_inventory.md`, only when used per #5's fallback) are
   valuable name sources but are markdown, not flat. Extract each into a
   throwaway `.txt` in your scratchpad, then pass the `.txt`:
   - pull every `**bold**` span from each `- ` bullet line;
   - split each span on ` / ` (multi-alias entries like
     `**Whistlerites / Miloites / Protanthians**` become three names);
   - unescape `\'` → `'` (e.g. `Drow\'s`);
   - dedupe case-insensitively, one name per line.

   **`vtt_known_additions.md` can hold stale entries.** It records
   "real name, not a misspelling" rulings from prior passes, but some may
   since have been reclassified — a name the glossary now treats as a
   *wrong-form*. This run, `Callan Strongbench` was listed here as canonical
   but the glossary maps it → `Kalan Strongbranch`; a stale "known" entry
   silently suppresses a real unknown. When you flatten it, flag any entry
   that also appears as a glossary wrong-form to the user — the glossary wins.
   (`vtt_known_additions.md` is also not yet fed into the registry's own
   `triage-candidates` queue — CampaignGenerator#141 — so a name confirmed
   here today does not promote itself into the registry; that's still a
   separate, manual step via `/entity-triage` or `registry add`.)

   If no dictionary exists, proceed without one — it is an enhancement, not
   a hard dependency.

7. **Retranscription context (when available)** — if `<vtt>`'s filename
   contains `.retranscribed` or `.retranscribed.cleaned` (i.e. it's an
   `audio-to-vtt` output, not a plain Otter/Zoom export), two extra
   sources exist and should be used:
   - **Zoom's original transcript**, the sibling file with those suffixes
     stripped (`<x>.transcript.retranscribed.cleaned.vtt` →
     `<x>.transcript.vtt`). `zoom_context.py` (this skill's directory)
     looks up Zoom's original cue for any context excerpt — see "Cross-
     referencing Zoom's original" under Phase 3.
   - **`<vtt-stem>.proper_nouns.md`**, if `retranscribe.py` already
     produced it — a report (from the sibling `audio-to-vtt` project)
     flagging cue groups where the campaign vocabulary is confidently
     present in the retranscription but doesn't appear in Zoom's original
     for that span. Skim it before Phase 3; it's the same underlying
     technique as `zoom_context.py` run in bulk ahead of time, and gives
     useful priors on which names this session's ASR struggled with most.
   Both are enhancements, not hard dependencies — a plain Otter/Zoom VTT
   with no `.retranscribed` sibling has neither, and the skill runs
   exactly as it always has.

8. **A second, independent transcription (when one exists)** — the same
   session transcribed by a *different* tool, with no shared timestamps and
   different segmentation (e.g. a voice-detection markdown export alongside a
   D&D-tuned WebVTT). This is NOT the `.retranscribed` pairing in #7, which is
   filename- and cue-aligned; here nothing lines up, so matching is by text.
   Use `sibling_context.py` (Phase 3). Check the session directory for one
   before starting — if two transcripts of the same date exist, you have this.

9. **The published module, via the `5etools` MCP server (when the campaign
   runs one).** The campaign's own stores — glossary, registry, dossiers —
   only know names the table has already written down correctly at least
   once. A name the party met for the *first time* this session is in none of
   them, so every fuzzy-match and cluster signal will call it new canon. The
   module knows it, and knows how it is spelled.

   `search` (the whole name, or a distinctive fragment) and `get_section` are
   the two verbs. Scope with `source_ids` when you know the module, or search
   unscoped and read which source comes back. See "Consult the module" under
   Phase 2.5 for when to reach for it.

10. **Session-start trims (when the campaign keeps them).** If
    `<campaign>/notes/session_start_trims.json` exists, it records where each
    recorded session's opening table chatter ends (`trim_before_s`, keyed by the
    session directory name). **No question is asked about anything said before
    that point.** A garble in the catch-up talk about jobs, kids and software is
    not worth the GM's attention, and it was never going to reach a narrated
    scene. Resolve the time once, before Phase 1:

    ```bash
    TRIM_S=$(python3 -c 'import json,sys; r=[x for x in json.load(open(sys.argv[1])) if x["session"]==sys.argv[2]]; print(r[0]["trim_before_s"] if r else "MISSING")' \
      <campaign>/notes/session_start_trims.json "$(basename <session_dir>)")
    ```

    `MISSING` means the file does not list this session. Ask the GM whether to
    scan the whole tape (`--skip-before 0`) or add the session to the file first;
    do not guess a trim. Pass `--skip-before "$TRIM_S"` to **every**
    `find_unknowns.py` call in this run (Phase 1, the collapse re-scan, Phase 6).
    `--session-trims <file>` does the same lookup itself, but only when the VTT
    sits in the session directory: on a `$SCRATCH` copy it exits with an error,
    because the parent folder is not the session.

    What it does and does not change:
    - Cues that **start** before the trim are not scanned, so a name heard only
      there never becomes a candidate. A name heard both before and after is
      still asked, with its count and contexts taken from the kept part only.
    - **Glossary replacements still apply to the whole tape**, chatter included.
      `apply_replacements.py` and the correction record are unchanged, and
      `applied_replacements` counts the full tape.
    - It is a WebVTT-only feature: `find_unknowns.py` exits if asked to skip on
      an input with no cue timestamps, rather than silently scanning everything.
    - Say it in the review: the page footer (or the shell summary) states the
      trim time and `cues_skipped` from the JSON, so the GM knows the opening was
      deliberately not reviewed.

## Workflow

### Phase -1 — choose the review mode

Resolve the review mode from the current run's explicit choices first. If none
applies, one `AskUserQuestion`:

> **Review the candidates in a batch review page, or here in the shell?**
> - **Batch page** — one Tailscale-served page, every pair that needs a ruling, mark them at your own pace, save once.
> - **Shell** — one cluster at a time, the way this skill has always worked.

Reuse an explicit choice already made for the current conversation/batch, including the
Tailscale threshold; do not ask again solely because another chapter or stage starts. If
no applicable choice exists, ask. Do not infer a permanent preference for unrelated
runs. The routing rule in Phase 3 still binds: more than three pending questions go
to a Tailscale review page whatever the mode. If they choose the batch page,
Phases 0–2.7 run exactly as written and **Batch review page** below replaces
Phase 3. Phases 4–7 are shared.

### Scratch files — one namespace per run, never a fixed path

Every intermediate below goes in a per-run scratch directory. Set it once and
use `$SCRATCH` everywhere:

```bash
SCRATCH="${CLAUDE_SCRATCH:-/tmp}/spell_pass_$(basename <session_dir>)_$$"
mkdir -p "$SCRATCH"
```

This matters because the intermediates are **read back**, not just written.
Phase 1's collapse step writes a preview, then re-scans that preview to compute
the true residual. With a fixed `/tmp/preview_current.vtt`, two runs in flight at
once — two chapters, two terminals, two agents — silently interleave: run A
writes its preview, run B overwrites it, run A scans B's chapter. Nothing
crashes and no output looks wrong; run A just reports a residual for a transcript
it never read. Same hazard for `/tmp/scan_src.txt` and the cluster JSON.

If you are processing more than one transcript, **assert before every re-scan**
that the file you are about to read is the one you just wrote — compare line
count or sha256 against your own input. A cheap check here is the difference
between a wrong answer and a caught mistake.

### Phase 0 — normalise the input (deterministic, no LLM)

Do not assume the input is a plain Otter/Zoom WebVTT. Run:

```bash
python ~/.claude/skills/vtt-spell-pass/prepare_input.py \
  --input <transcript> --scan-copy "$SCRATCH/scan_src.txt"
```

It reports three things that change the rest of the run:

- **`format`** — `webvtt`, `labelled_markdown`, `labelled_text` or `plain`.
  `find_unknowns.py` strips `Name:` / `Name (Player):` labels but NOT
  markdown-bold ones (`**dave:**`), so for `labelled_markdown` you MUST scan
  the `--scan-copy`, not the original. Apply replacements to the ORIGINAL in
  Phase 5 — the scan copy is only for candidate gathering.
- **`speakers`** — who is attributed and how often. A file reporting *no*
  speakers cannot support quote attribution at all; if the GM needs speakers
  (they usually do), that file cannot be the deliverable no matter how clean
  its text is. Say so before doing the work, not after.

  `prepare_input.py` counts `Name:` cue labels in WebVTT and plain labelled
  text as well as `**name:**` in markdown. (It used to count markdown only, and
  reported `speakers: none detected` on a WebVTT whose 1,008 cue lines *all*
  carried `Name:` prefixes — acting on that false negative would have meant
  telling the GM their transcript could not be used.) A `none detected` is
  still worth one cheap cross-check before you tell the GM anything:

  ```bash
  grep -oE '^[A-Za-z][A-Za-z ._()-]{1,30}:' <vtt> | sort | uniq -c | sort -rn
  ```

  A speaker count is also a party roster check. Four labels where the campaign
  has five players means **someone was absent**, which changes how you read
  third-person references to their character — see the absent-player failure
  mode in `/consistency-check`.
- **people in the room who are not at the table.** A partner, a child, or a
  housemate wandering through gets transcribed like anyone else, and every
  proper noun in their speech becomes a candidate the GM must dismiss by hand
  (`Ben didn't find this funny` → `Ben`). If the speaker list contains a label
  you don't recognise as a player or the GM, **ask** who it is before Phase 1
  rather than scanning their lines. Then:

  ```bash
  # keep their lines in the file, just don't mine them for names
  prepare_input.py --input <t> --exclude-speaker natasha --scan-copy "$SCRATCH/scan.txt"
  # a label-preserving copy without their lines, for reading only
  prepare_input.py --input <t> --exclude-speaker natasha --filtered-output "$SCRATCH/filtered.md"
  ```

  `--scan-copy` filtering is always safe. `--filtered-output` writes a copy
  with content deleted — a reading and scanning aid, never the deliverable —
  so it goes to `$SCRATCH` like every other derived transcript.

  **But do not feed a `--filtered-output` or `--dedup-output` file to Phase 5.**
  Both drop cues, and `sd_corrections import` pairs the two transcripts by cue
  index — it refuses a mismatched pair outright (*"the two transcripts do not
  carry the same cue indices"*), so a filtered candidate cannot be recorded at
  all. Filtered and deduped copies are for **scanning**; apply against the full
  transcript. If the GM genuinely wants a speaker's lines gone from the tape,
  that is a separate cue-level decision recorded in
  `transcript_corrections.yaml`, not a side effect of the spell pass.
- **`duplication`** — whether the body is recorded twice. This does not break
  replacement, but it **doubles every occurrence count**, so every "26x" you
  put in front of the GM is really 13. Detect it here, and pass
  `--dedup-output` to write a single-copy file. Do not eyeball this with a
  midpoint split: one split or merged utterance shifts everything after it and
  makes a 99.8%-identical duplicate look ~60% similar. The script anchors on
  the repeated first line and aligns with difflib.

For a native labelled archive, build any glossary candidate in scratch without
rewriting its speaker prefixes: use a body-only transformation or restore the
original prefix on each matching cue before import. Compare every candidate cue's
index, timing and prefix with the immutable archive, then review the body diff
through the correction record. A globally safe spelling row is not permission
to turn a human display name into a PC label.

### Phase 1 — gather candidates (deterministic, no LLM)

Create `$SCRATCH` for this run, then resolve the dossier files and run
`find_unknowns.py`, piping into `cluster_unknowns.py`:

```bash
NPCS_DIR=$(python3 ~/.claude/skills/vtt-spell-pass/stage_corpus_npcs.py \
  --campaign-dir "$CAMPAIGN_ROOT" --scratch "$SCRATCH") || exit $?
python ~/.claude/skills/vtt-spell-pass/find_unknowns.py \
  --vtt <vtt> \
  --glossary <campaign>/notes/vtt_transcription_corrections.md \
  --npcs-dir "$NPCS_DIR" \
  --extra-known <campaign>/notes/proper_nouns_adventure.txt \
  --registry <campaign>/docs/entity_registry.yaml \
  --min-count 1 --skip-before "$TRIM_S" \
| python ~/.claude/skills/vtt-spell-pass/cluster_unknowns.py \
  --glossary <campaign>/notes/vtt_transcription_corrections.md \
  --npcs-dir "$NPCS_DIR" \
  --extra-known <campaign>/notes/proper_nouns_adventure.txt \
  --registry <campaign>/docs/entity_registry.yaml \
  > "$SCRATCH/clusters.json"
```

`--skip-before "$TRIM_S"` comes from required-input #10; drop it only when the
campaign keeps no `session_start_trims.json`.

`--registry <campaign>/docs/entity_registry.yaml` is the canonical
known-names source. Omit it only when the campaign has no registry; then, and
only then, required-input #5's fallback applies — flatten
`entity_inventory.md` and pass the `.txt` via `--extra-known`.

`--extra-known` accepts multiple paths — pass every dictionary the user
confirmed in required-input #6 (omit the flag if none exist), plus the
flattened inventory when #5 fell back to it.

Pass the staged `"$NPCS_DIR"` and the same existing registry/dictionary
paths to both commands. The adapter runs
`python3 ~/.claude/skills/_shared/corpus/corpus_files.py npcs --campaign-dir "$CAMPAIGN_ROOT"`
on each invocation. If mneme refuses, stop. Never substitute an NPC directory
or a filesystem search. If the corpus declares zero NPC files, pass the empty
staged directory to both scanners.

`find_unknowns.py` emits the raw unknown-token list with counts and
contexts. `cluster_unknowns.py` then:

- **Bound clusters** — every token within edit distance ≤ 1/2/3 (length-
  scaled) OR matching phonetic key of a known canonical or wrong-form
  is grouped under that canonical. *One question per canonical replaces
  N questions per variant.*
- **Cross-unknown clusters** — remaining tokens that look like each
  other (ed ≤ 2 with first-letter match, or matching phonetic key) get
  grouped together. The user names the canonical once and all members
  get glossed.
- **Singletons** — leftovers each get a one-member cluster.

Each cluster carries a confidence (high/medium/low) and a reason
(`exact` / `substring` / `edit_distance` / `metaphone` / `phonetic` /
`cross-unknown` / `singleton`). `metaphone` = a vendored Double Metaphone
code match (models pronunciation, links variants that cross the first
letter like Elvara↔Ilvara); `phonetic` = the crude devowel fallback key,
used when Double Metaphone finds nothing or its module is unavailable.

Also run the state filter:

```bash
python ~/.claude/skills/vtt-spell-pass/state.py \
  --state <campaign>/notes/.vtt_spell_pass_state.json show
```

Drop any cluster whose only member is in `ignored_tokens` — the user
already said "not a name, ignore" in a prior run.

**Sanity check before continuing:** `find_unknowns.py`'s
`known_names_count` should be in the hundreds for a mature campaign. If
it's <50 the glossary or staged NPC files may not be read correctly —
investigate before bothering the user with hundreds of false positives.
If `--registry` was passed, also check `registry_names_count` is nonzero
(0 with a real registry file usually means the wrong path was passed, or
the YAML has no `entities:` key).

**Collapse the set first: apply the current glossary, then re-scan.**
Before surfacing anything, run `apply_replacements.py` with the *existing*
glossary to a throwaway copy, then re-run `find_unknowns.py` +
`cluster_unknowns.py` on that cleaned copy. This removes every token the
glossary already knows how to fix (e.g. `Bookworm`, `Alcrist`, `Gergam`)
and leaves the **true residual** — the tokens that actually need a decision.

```bash
python ~/.claude/skills/vtt-spell-pass/apply_replacements.py \
  --vtt <vtt> --glossary <glossary> --output "$SCRATCH/preview_current.vtt"
python ~/.claude/skills/vtt-spell-pass/find_unknowns.py \
  --vtt "$SCRATCH/preview_current.vtt" --glossary <glossary> \
  --npcs-dir "$NPCS_DIR" --extra-known <dicts> --registry <registry> --min-count 1 \
  --skip-before "$TRIM_S" \
| python ~/.claude/skills/vtt-spell-pass/cluster_unknowns.py \
  --glossary <glossary> --npcs-dir "$NPCS_DIR" --extra-known <dicts> --registry <registry>
```

Many survivors are **false residuals**: multi-word capitalised runs whose
embedded name is *already correct* — `And Kalan`, `The Helmed Horror`,
`But Alkrist`, `How's Grygum`. The scanner flags them only because it can't
split the run. Don't ask about these; the name is right. Only surface a
residual when the embedded proper noun is actually wrong.

**An interjection can look like a garbled name.** `Okay, Doki` clusters with
`Droki` at high confidence, but it is *okey-doki*: the same corpus has
`Okie Doki` in four other sessions, and a `Doki → Droki` row would rewrite all of
them. Grep every occurrence of a short token corpus-wide before proposing a
row, and read the line before and after (OOTA ch16 cue 1118: the GM saying it
right before narration).

### Phase 2 — pre-classify candidates (LLM judgment, MINIMAL filtering)

Use only the approved prep/evidence set for this session to identify misspellings and
support proposed canonical spellings. If the GM says no prep exists, record none and
proceed from tape and canon. Keep any separately authorized bounded prep/module lookup
distinct from generation prep; such text supports spelling or context, never restoration
of absent speech. For any low-confidence candidate, read the surrounding
transcript context and propose a specific correction option for the GM to
review; do not present only a fuzzy-match score or an unexplained unknown.

Read the unknown list. Before asking the user, **only filter what is
unambiguously not a campaign name**. When in doubt, surface — the user
explicitly prefers being asked over silent dismissal.

Drop ONLY:

- **Confirmed real-world places** the user has previously talked about
  (e.g. "Greece", "Europe" in conversational context — but if a token
  doubles as a campaign location, surface it).
- **Pure stopwords** that snuck past the helper's list ("Sounds",
  "Mr" — pronouns and articles).
- **Capitalised mechanics** that are clearly D&D rules text ("Wisdom"
  in "Wisdom save", spell names like "Misty Step", "Tremor Sense").
- **Obvious garbage** — single letters, all-caps acronyms with no context.

DO NOT drop:

- **Anything that looks like a personal name**, even if you suspect it's
  a player name. (User invariant: there are very few players, the user
  knows them all by name, and if you guess wrong about whether something
  is a player vs an NPC misspelling, you will silently lose a real
  correction. Always ask.)
- **Anything that could be a place, faction, item, or deity** the user
  hasn't dossiered yet.
- **Multi-word capitalised phrases** — these are almost always real.

For everything that survives, you have your **candidate list**.

**Real-world names go to the GM as one list, not one question each.** A
personal name that is **in none of** the entity registry, the published
module (5etools, or the local module text; a hit only in the credits or
playtester list does not count) or `config/party.yaml` is, by the GM's
standing rule (OOTA ch004, 2026-09-25), out-of-game table chatter: the
chance it matters to the game is effectively zero. Still surface it. That
rule covers the players' coworkers, pets, celebrities and executives who
dominate pre-roll chat (`Pat`, `Rajiv`, `Marissa Meyer`, `Willard` the dog).
But put them all in **one** grouped question: *"None of these is in the
registry, the module or party.yaml; all table chatter? Pick any that are
real."* Show each with its count and one line of context. Names picked go
back into the normal flow. The rest are `state.py ignore`d in one call, and
their cues stay on the tape as spoken. In batch-page mode this is one
multi-select question in chat before (or beside) the page, never a card per
name. An empty or unanswered pick is **not** "all chatter": ask again with
an explicit "none are real" option.

Run the three lookups before listing a name as real-world. A name that hits
any of them is not chatter and takes the normal per-pair route.

### Phase 2.5 — adjudicate against the second transcription (MANDATORY when one exists)

If Phase 0 / required-input #8 found a second transcription, check **every**
candidate against it BEFORE putting any of them to the GM:

```bash
python ~/.claude/skills/vtt-spell-pass/sibling_context.py \
  --sibling <other-transcript> --context "<excerpt from the candidate's contexts>"
```

This is not a spot-check and not an optional enrichment. It is the only
evidence available that distinguishes *a real name transcribed badly* from
*a word the ASR invented*, and fuzzy-match confidence cannot tell them apart —
a garbled token scores just as well against a known name whether or not the
underlying audio contained a name at all.

Read the result four ways:

- **Sibling spells the name correctly** → confirms the proposed canonical.
- **Sibling has ordinary words at that span** → *probably* no name here; the
  token is likely an ASR hallucination. Real examples:
  `You can just barely see the Grygum` vs `…see the game`; `Oh yeah, it's me.
  Summer, all right` vs `Oh, yeah, it's me. All right.` — neither name was
  spoken. **But run the two checks below before ruling**: this is the reading
  that has been wrong in practice, because it is also exactly what a
  *successful* vocabulary-primed recovery looks like from the other side.
- **Both transcriptions produce the same odd string** → usually genuine audio.
  Route it to "new canon", not to a correction — but see the contamination
  warning below before trusting agreement on a *name*.
- **Sibling shows a DIFFERENT plausible name** → do not rule. See below.

A low score (<0.55) is inconclusive, not negative — the sibling may not cover
that span. Say so rather than ruling.

**Two checks before calling any name invented.** Both were skipped in the
Phandalin chapter-04 pass, and skipping them produced a confident, fully
evidenced, wrong ruling.

1. **Normalise every source through the glossary first.** Run
   `apply_replacements.py` over the sibling and the pre-retranscription VTT,
   not just the file under review. A raw token comparison reports "the sibling
   does not contain this name" whenever the sibling spelled it a *different
   wrong way* — and the glossary exists precisely because names have many wrong
   spellings. Also flatten the sibling across speaker labels before testing
   containment: a mid-sentence speaker flip puts the corroborating half of a
   sentence under someone else's label, where a per-line search will not see it.

2. **Grep the previous session's transcripts for the candidate.** A name the
   table used recently is live vocabulary and is the single strongest signal
   that the audio really contained it.

Worked example — the ruling this section used to cite as a hallucination, and
which was wrong. The re-transcription read *"He's not late-stage Orsik. He's
not Orsik."*; the pre-retranscription pass read *"He's not late stage or not or
sick"*, and a raw search said Zoom had no "Orsik". All three readings of that
evidence were artifacts:

- Zoom **did** have it, spelled `Orsick` — an existing glossary wrong-form.
- Zoom's sentence was split four ways by mid-sentence speaker flips, so the
  corroborating fragment sat under a different speaker.
- `Orsik` is a real NPC, and the same player had said the name three times in
  the *previous session*.

The vocabulary priming had recovered a real name that generic ASR mangled into
"or sick" — the success case, misread as the failure case. **A
vocabulary-primed recovery and a hallucination are indistinguishable from the
transcripts alone**; what separates them is whether the name is already canon
and recently spoken.

**Establish what kind of transcriber the sibling is before weighing it.**
An acoustic ASR fails phonetically: it turns a name into a similar-sounding
non-word. An LLM-based, domain-tuned transcriber fails *semantically*: it
substitutes a plausible name it already knows — including one from a
**different campaign** — for the name actually spoken. The second failure mode
produces confident, well-formed, entirely fictitious output that looks like
strong evidence.

Confirmed instance (Phandalin chapter 04): the D&D-tuned VTT rendered
**Valphine** as **"Bramgrim"** five times. Bramgrim is a cleric in another of
the GM's campaigns; Valphine is a cleric in this one. Nothing phonetic connects
them. Reasoning from the sibling's spelling produced a proposal to rewrite a PC
name to another campaign's NPC — caught only because the GM recognised the
name. Note this also poisons the "both agree" rule: agreement with an LLM
transcriber is not independent corroboration.

So weight the sibling's evidence **by kind, not by score**:

| Sibling shows | Trust | Why |
|---|---|---|
| ordinary words / plain prose | medium | contamination swaps names for names, so this is usually a real absence — but only *after* the two checks above. Un-normalised, it is also what a correct recovery looks like (`Orsick` → "or sick") |
| a campaign-correct name | high | it is recovering real vocabulary |
| a *different* plausible name | **none** | possible cross-campaign substitution — GM rules, you do not |

When the two transcriptions disagree on *which character* was named, that is a
question for the GM with both readings shown, never a proposal.

**The auto-dismissal gate — the only candidate you may drop without asking.**
A candidate may be auto-dismissed only when **`count == 1` AND its sibling
reading is `ordinary_words`** (after the two checks above). Never on an
`inconclusive` reading (score < 0.55, or the span isn't covered), never on
`count ≥ 2`, never on a `different_name` or `campaign_correct_name` reading.
This is the same gate `batch/AGENT_BRIEF.md` sets for `auto_dismissed[]`, and
it applies in shell mode too. Every auto-dismissed candidate is **listed** —
token, count and the sibling line — in the review page footer (the queue's
`summary.auto_dismissed`) in batch-page mode, or
in the chat summary before Phase 3 in shell mode, so the GM can pull any of
them back. A dismissal nobody can see is a silent drop, which is the thing this
skill refuses to do.

**Why this is mandatory.** In the session this phase was written from, five
candidates (`Grygum`, `Grym`, `Gryumary`, `Gilly`, `Summer`) were proposed
from fuzzy matching, approved by the GM on that framing, applied, and only
then caught by the sibling check — every one was a hallucinated word, and one
more (`Thalne`) pointed at the wrong character. Confirmation by the GM does
not validate the evidence you gave them; it only validates their reading of
it. Get the evidence right first.

**The error runs both ways, and the second direction is worse.** That session
over-corrected — it proposed fixes for words nobody said. The Phandalin
chapter-04 pass made the opposite mistake: it presented a real, canon, recently
spoken NPC name as an invented one, with a confident three-source table behind
it. The GM caught it from memory alone. An over-correction adds a phantom the
registry audit will eventually surface; **a wrongly rejected name deletes a real
one and leaves nothing behind to notice** — no unknown token, no candidate, no
audit trail. When the two readings are close, prefer the one that keeps a name
alive and put it to the GM with both spellings shown.

**Consult the module before calling anything new canon.**

The sibling check answers *"was a name spoken here?"* It cannot answer *"is
that a real name, and is this how it is spelled?"* — for that, ask the module.

Run a `5etools` `search` for any candidate that is about to be routed to
**new canon**, and for any candidate whose surrounding line describes a thing
the module would name: a creature guarding a room, a clan, a shop, a deity, a
titled NPC, a magic item. Two lookups per session is typical; it is cheap and
it is often decisive.

Three outcomes:

- **The module has it, spelled differently** → it is a *correction*, not new
  canon. This is the case the rest of the skill cannot reach on its own.
- **The module has it, spelled exactly** → confirms the name and gives you the
  section to cite in the question.
- **The module does not have it** → genuinely new (GM invention, or a name the
  party coined). Route to `vtt_known_additions.md` as before.

Worked example (obelisk session 8). `Sarnak` appeared 5×, **both**
transcriptions agreed on the spelling every time, and the line was an NPC
introducing himself — textbook "real new name", and it was about to be logged
to `vtt_known_additions.md` as one. A `5etools` search returned *Phandelver
and Below: The Shattered Obelisk*, ch. 2, R8: *"a nothic named **Ssarnak**
guards this cave."* Double S. Independent-ASR agreement had confirmed that a
name was spoken; it said nothing at all about the spelling, because both
systems heard the same audio and neither had read the book.

That search paid a second dividend. Its results also named the magic sword
**Talon** — one letter from `Talan`, a wrong-form approved earlier in the same
run for `Thel`. The party looted Talon at the end of that session, so from the
next session on the rule is a live hazard. **Read what the module search
returns around your hit, not just the hit** — near-collisions with the row you
are about to write are exactly what you cannot see from the transcript.

### Phase 2.6 — known-name cross-check (MANDATORY when the sibling shares the timeline)

Phases 1–2.5 only ever see **unknown** tokens. An LLM-based transcriber can
also write a **correct canon name for the wrong person**. The token is known,
so it never becomes a candidate, and every downstream document inherits it.
In one nine-chapter batch this happened in five chapters, 3 to 15 times each.

When the sibling is on the same timeline (a Zoom per-participant VTT against
a GMAssistant tape agrees to within about a second):

1. Glossary-normalise both files (Phase 2.5 check 1).
2. For each occurrence of a registry name or alias in the target, collect the
   registry names the sibling has within ±4 s of that cue.
3. Flag occurrences where the sibling has a **different** registry name and
   not this one. Rank names with zero agreement first. Generic aliases ("Hold"
   in "hold on") give false positives, so read each flagged cue.
4. Each confirmed occurrence becomes a **cue-scoped card**: one cue, the exact
   `was` → `now`, and both readings in `ev`. Never a glossary row, since both
   names are canon.

The same timeline also speeds up Phase 2.5. Restrict each `sibling_context`
lookup to the sibling cues within ±90 s of the candidate's own cue. A
whole-file search is quadratic and also matches the wrong span.

### Phase 2.7 — complete-utterance coverage and merged previews

A successful name replacement is not proof that the passage is repaired. Read
the whole transcript for obvious ASR corruption beyond capitalised candidates,
including lowercase spell/ability names and mangled ordinary phrases. Preserve
actual spoken grammar, false starts, self-corrections and numbers; this is not
a prose rewrite. Use the independent sibling and original audio to support
repairs, and explicitly retain uncertain words when no defensible reading exists.

Confirm the referent before choosing a recognised name: nearby explicit
introductions, attendance and role matter more than a close spelling match.
An accompanying warrior must not become a distant archwizard merely because
an independent ASR also printed that wizard's name. Agreement between ASRs
corroborates a reading, not its canonical identity. When a GM role correction
exposes this kind of collision, census already-approved substitutions as well
as pending ones, quarantine the affected edits, and distinguish unsupported
name insertions from genuine recorded slips before proposing a repair.

For every affected cue, compose its vetted glossary baseline and already
approved peer corrections before displaying a proposal. Show the full raw cue
and the complete proposed cue, with the new changes clearly identified. If
several pending cards share it, show their combined candidate and state exactly
which pending changes this approval covers, or bundle the remaining repairs
into one explicit cue-level decision. Preserve existing rulings as history;
rejecting a new proposal must not silently undo them. Approval is not evidence
that the proposed replacement was correct. If a systemic review defect or the
user's concern calls earlier proposals into question, re-audit those replacements
and every targeted occurrence without assuming the approved wording is true.
Separate a correct fix with leftover corruption from a wrong or unsupported
replacement. Hold questionable edits out of application, show the raw wording,
previous ruling and new evidence together, and obtain a fresh ruling under a
new review ID before changing an earlier decision. A newly challenged baseline
also requires checking dependent passage proposals and their scores.

Keep label identity and wording scope separate: a native display-name alias resolves a
human participant, not the fictional speaker of every line. A character name chosen only
for derived prose is not a transcript correction, registry alias, or instruction to
rewrite historical names globally.

Keep the source of a prior disposition explicit. An agent’s ignored, benign or
false-positive classification is not a saved GM keep-verbatim ruling. Recheck
those dismissed spans against the recording when the complete-utterance audit
exposes a possible error; disclose any corrected interpretation. Require a
prior-ruling conflict only when proposing to change an actual GM decision.

Check the entire proposed utterance for leftover corruption. For example,
Dion→Daein does not finish a sentence still containing “mass healing boards”
and “told the dud”. Each remaining suspect span must be covered by a linked
pending repair or explicitly marked unresolved/keep-verbatim. Do not label a
partially repaired excerpt as the final corrected passage.

When using a decision scorer, score the full proposal actually shown, including
its complete cue and exact new-write scope. A score for one word pair cannot be
reused as approval confidence for a larger sentence repair. If a handed-off
proposal's edit scope changes, preserve its earlier question and rulings and
issue a new review ID. After decisions, compose approved changes once per cue
and verify that the applied text equals that merged result.

### Phase 3 — review every cluster

**Route by size first.** Count the complete pending set — every question and
approval the GM must rule on — before choosing the review channel. **More than
three** goes to a Tailscale review page (**Batch review page** below), whatever
mode Phase −1 chose; do not split a larger set into small chat groups to avoid
that threshold. **Three or fewer** stay in chat, walked one cluster at a time.
Do not publish a claude.ai Artifact for this review.

**Limit every review page to 100 decision items.** For larger queues, split
into numbered pages with an index and previous/next links. Keep requested
Clef batches ahead of individual cases, retaining separate score-group bulk
buttons when a page contains more than one group. Scores must still cover the
actual complete-passage proposal; pagination does not change its edit scope.
Give each page a unique review ID, its exact item subset and its own decisions
file. Preserve item IDs and maintain a manifest proving that the pages cover
the full pending queue exactly once. Show per-page saved progress and restore
saved decisions when returning to a page. Save before navigating away.

Keep saved decisions on durable storage and host long reviews with the lifecycle and
hydration checks in `~/.claude/skills/_shared/review-artifact/SERVING.md`. A fresh page
starts unmarked; a return to the same frozen queue may restore its validated saved
decisions, picks and notes, never unsaved guesses.

Validate each saved export against that page's item subset before merging
rulings into the full queue. A finished page does not complete the spell pass:
missing pages, unmarked items and unresolved Discuss notes remain open. Do not
apply corrections or advance to consistency/enhancement until the complete
queue resolves. If earlier approvals are challenged, keep their history,
quarantine questionable replacements and hold dependent pages until their
wording and scores have been revalidated.

For chat review (three or fewer), per the user's stated preferences (memories:
`feedback_question_style`, `feedback_scope_discipline`,
`feedback_vtt_spell_pass_confirm`), use TaskCreate to enumerate clusters and
AskUserQuestion to walk them one at a time as multiple choice. Wait for the
user's answer before recording a ruling or moving to the next cluster.

**Cross-referencing Zoom's original (when a `.retranscribed` sibling
exists — see Required input #7).** Before asking about a cluster, look up
Zoom's original text for one representative context excerpt:

```bash
python ~/.claude/skills/vtt-spell-pass/zoom_context.py \
  --vtt <vtt> --context "<a ~40-80 char excerpt containing the candidate>"
```

Prints `null` if there's no `.retranscribed` sibling, the pair doesn't
align (different `--max-group-seconds` than the original retranscribe.py
run — pass `--max-group-seconds` to match if known), or the excerpt isn't
found verbatim (try a shorter/exact substring from the candidate's own
`contexts` field). When it returns a hit, include Zoom's original line in
the question — it's often decisive, not just supporting color:

- It can **confirm a proposed canonical is right** even for a large,
  unusual mangle a fuzzy-match cluster would otherwise flag as
  low-confidence (obelisk session 6: "Zerabira" looked like a new
  character on its own, but Zoom's original for that exact cue was
  "...sorry, Vera is a 19" — clearly the existing PC "Veyra", not new).
- It can **overturn a high-confidence bound-cluster match**. Run this
  check even for clusters `cluster_unknowns.py` already scored high-
  confidence — a strong edit-distance/phonetic match to a known canonical
  says nothing about whether the underlying cue was intelligible speech at
  all (obelisk session 6: "Redbrand Exo" edit-distance-matched "Redbrand"
  at high confidence, got confirmed, and was only caught as wrong after
  the fact — Zoom's original for that exact cue turned out to be
  "Welcome Maxwell Press PS6 Short Short Short", equally unintelligible
  gibberish on both sides, not a real Redbrand mention either system
  missed).
- It can **rule out a mangle as a real name entirely** when Zoom's
  original is a plausible, coherent ordinary phrase at that span
  (obelisk session 6: retranscription's "...in the back of and Povit"
  vs. Zoom's cleaner "...back and forward" — "Povit" was a Whisper
  hallucination of "forward", not a name to fix).

This is a deterministic lookup (no LLM judgment), so it's cheap enough to
run for every cluster and singleton when the sibling exists — do not
skip it just because a cluster already looks high-confidence.

**Hard rule: every new wrong→right mapping requires explicit user
confirmation before being written to the glossary.** The cluster
proposal is exactly that — a *proposal*. The user always picks.

**Cluster ordering:** present in this order so the user makes the
highest-yield decisions first:

1. High-confidence bound clusters (proposed canonical, ≥2 members)
2. Medium-confidence bound clusters
3. Cross-unknown clusters (≥2 members, no canonical)
4. High-count singletons (count ≥ 3)
5. Low-count singletons (final bulk dismissal batch — acceptable to
   ask "any of these N tokens look like real names you want to address?"
   with a multi-select)

For each multi-member cluster, your AskUserQuestion shows the proposal:

```
Cluster #2  (3 members, 5 occurrences total)
Proposed canonical: "Glabbagool"
Members:
  - "And Glabbagool"   1x   "And Glabbagool, of course, is really happy to..."
  - "Does Glabbagool"  1x   "Does Glabbagool have anything that he wants to..."
  - "Globagool"        1x   "How many eyes you can have, Globagool?"

A) Confirm — all members → Glabbagool
B) Different canonical — I'll type it
C) Split — not all the same; ask me one at a time
D) All ignore (table chatter)
```

For singleton clusters (one member), use the per-token form:

```
Token: "Vulking Valve"  (3 occurrences)
Context: "...we returned to Vulking Valve and..."

A) Misspelling of <closest known suggestion>      ← if cluster has a proposed canonical
B) Misspelling — I'll type the right form
C) New canon — add to known set
D) Not a name (ignore — saved to state)
```

When `zoom_context.py` returns a hit for either template, add it as a
line under the context/members before the options, e.g.:

```
Token: "Povit"  (1 occurrence)
Context: "...what could be useful to us in the back of and Povit."
Zoom's original for this cue: "...what could be useful to us back and forward."

A) Misspelling — I'll type the right form
B) New canon — add to known set
C) Not a name (ignore — saved to state)
```

Let it inform your own recommended default (if the question format
supports one) as well as the user's decision — Zoom's original is often
the tie-breaker between "real garbled name" and "ASR noise on both sides."

**(D) "Ignore" decisions** must be persisted via `state.py` so the same
token doesn't resurface next session:

```bash
python ~/.claude/skills/vtt-spell-pass/state.py \
  --state <campaign>/notes/.vtt_spell_pass_state.json \
  ignore "Joe" "Gabe" "Christmas" ...
```

**No assumed table chatter.** If a token looks like a personal name and
you don't know whether it's a player or an NPC, ask. (The one batching exception is the
real-world list in Phase 2: names in none of the registry, the module or
party.yaml are asked once, as a group.) Mistakes here cost
real corrections. Clustering already cuts the question count — don't
compound that with silent dismissals.

### Phase 4 — record decisions

For each "misspelling" decision (A or B), call:

```bash
python ~/.claude/skills/vtt-spell-pass/add_to_glossary.py \
  --glossary <campaign>/notes/vtt_transcription_corrections.md \
  --section <pcs|npcs|items|factions|locations|table> \
  --wrong "<wrong-form>" \
  --right "<canonical>"
```

The script appends to the existing canonical's row if one exists, or
creates a new row, or creates a new section. You decide which section
based on what the canonical refers to (ask the user if unclear).

**Match `--section` to the canonical's *existing* row.** `add_to_glossary.py`
only looks for an existing row *inside the named section*. If the canonical
already has a row in a different section, a wrong `--section` silently
creates a **duplicate** row (this run: `Talon, Talen → Kalan` landed in
`## PCs` while the real `Kalan` row lives in `## NPCs and creatures`). Grep
the glossary for the canonical first (`grep -n '\*\*Kalan\*\*' <glossary>`)
and use whatever section its row is already in.

For "New canon" decisions: don't write to the glossary. Instead append a
line to a new file `<campaign>/notes/vtt_known_additions.md` listing
`<canonical>  — <context excerpt>  — <date>`. The user can promote that
into a real NPC dossier or world note later. This avoids polluting the
glossary with non-misspellings.

For "Ignore" decisions: take no action.

Mark the corresponding TaskUpdate as completed after each decision.

**Glossary entry vs. targeted edit — the case-insensitivity gate.**
`apply_replacements.py` matches `\bwrong\b` with `re.IGNORECASE`, so a
wrong-form that is also a common English word will over-replace anywhere it
appears lowercase. Before writing a *new* wrong-form to the glossary, grep
the VTT for lowercase occurrences of it. If any exist — or the wrong-form is
a common word (`Embrace`, `Close`, `Home`), a generic phrase (`Call and`),
or a non-name transcription fix (`Izzy` → `he's`) — **do not add it to the
glossary.** This keeps the glossary safe to auto-apply to every future
transcript. Examples this run: `Embrace → Fembris` (a blanket rule would
corrupt "corrosive embrace"), `Call and → Kalan`, `Izzy → he's`.

**The gate has a blind spot: REAL-WORLD PROPER NOUNS.** The lowercase grep and
`lint_glossary.py --corpus`'s `corpus_lower` check both fire only on wrong-forms
that appear *lowercase* — and a real-world proper noun never does. `Cisco`,
`Greg`, `Dave`, `Glenn`, `Zuck`, `Chris` are all legitimate capitalised words
that collide with campaign names, and **no automated check in this skill can
catch them.** Only grepping the corpus for the bare form will.

`Cisco → A'lai` sat in a blanket row and rewrote a real company across ~8
sessions: *"6 of the top 10 customers at Cisco are federal government"*, *"I went
to Cisco, Juniper, VMware, back to Cisco"*. `Ally → A'lai` rewrote the ordinary
D&D word inside a rules question — *"keep the daggers from hitting my ally"*.
The linter did warn on `Ally`; it could not warn on `Cisco`, and it never will.

Out-of-character pre-roll is where this bites, because that is where real-world
speech lives — jobs, tooling, sport. Expect it, and grep there first.

**A player's nickname for a real person is a real-world proper noun too, so check the corpus before making it a row.** On OOTA ch003 (2026-09-25) the GM approved `Kostas → Kostadis` from one cue. `grep -rhwc Kostas summaries/*/*.vtt` found **53 occurrences in 22 sessions**: it is what the players actually call the GM (*"Hey, Kostas, can you let me share screen"*). A standing row normalises every one of them. Put the count on the card: "53× in 22 sessions — a row rewrites all of them; a cue entry fixes only this one". Let the GM choose which with that number in view.

**Watch rows that chain into a scrub row, and settle the candidate to its fixed point.** OOTA's glossary maps mishearings to `Kostadis`, and a player-names section maps `Kostadis` to `GM`. The lint reports this as `chained`. Rules apply in file order, so a new row feeding `Kostadis` can stop halfway on a single pass: on ch003, `Costados` ended at `GM` while `Kostas` ended at `Kostadis`, and the idempotence check then failed. Re-apply until nothing changes, confirm the settled text is what the campaign's convention wants (chapter 2's record turned every mishearing of the GM's name into `GM`), and record that final text, not the half-applied one.

**NEVER promote a cue-scoped GM ruling into a glossary row.** This is how the
`Cisco` damage happened, and the glossary's own notes had recorded the decision
correctly:

> *targeted edits, all GM-confirmed: … "Cisco" → **A'lai** (GM ruling — "I don't
> trust Cisco anymore" is Gyrgum on the prisoner)*

The ruling was right **for that one line**. Someone later moved it into the
standing row, where it began firing on every genuine mention of the company. A
ruling about *a cue* and a rule about *every future transcript* are different
objects, and the record exists precisely so the first does not have to become
the second. When you find a wrong-form in a row that reads like it was meant for
one line, check the notes section for its origin before trusting it.

**This skill cannot see ordinary-word garbles at all — and that is fine, as long
as you know it.** `find_unknowns.py` surfaces unknown *capitalised* tokens, so an
ASR error that produces a correctly-spelled common word is structurally
invisible here: `"an associated feed"` (feat), `"plus 2 to decks"` (Dex), `"an
infinite diamond jack"` (damage hack). `sd_verify_quotes` cannot catch them
either — it scores them **verified**, correctly, because the recap quotes the
tape faithfully. They surface only in `/consistency-check`, which reads the
recap for *sense*. So a clean spell pass is not evidence the tape is clean, and
when a consistency check later reports a garbled quotation, the fix belongs back
here as per-cue record entries — never as glossary rows, for the reason above.

**Write these as record entries, not as edits.** A one-off fix used to be a
targeted `Edit` on the cleaned output; it is now a `transcript_corrections.yaml`
entry, which is a strictly better fit — the entry is *cue-scoped*, so it does
not need to be globally safe the way a glossary row does, and unlike an edit it
survives the next `sd_corrections apply`. Note the cue number and the exact
before/after text now (`find_unknowns.py` contexts give you the span; grep the
transcript for the cue index), and add them in Phase 7 alongside the imported
glossary entries:

```yaml
- id: cue-0224-fembris
  cue: 224
  was: 'Gary Young: The corrosive embrace of Embrace is upon us.'
  now: 'Gary Young: The corrosive embrace of Fembris is upon us.'
  recorded: <today>
  verified: true
  note: one-off; not glossaried because a blanket Embrace rule corrupts "corrosive embrace".
```

`was` must match the cue exactly, speaker prefix included — that check is what
makes a stale entry fail loudly instead of pasting an old repair over new words.

The glossary keeps its own running landmine list (a "Notes for future passes"
section flagging risky case-insensitive rows like `Char→Shar`, `Cal→Kalan`).
Re-read it and grep the VTT for those lowercase forms before every apply.

### Phase 5 — lint the glossary, then apply replacements

**Lint first.** The glossary is a standing rewrite rule applied to every
future transcript, so a bad row is not a one-off. Run:

```bash
python ~/.claude/skills/vtt-spell-pass/lint_glossary.py \
  --glossary <campaign>/notes/vtt_transcription_corrections.md \
  --corpus <vtt>
```

Exit 1 means ERRORs. Show them to the user before applying; each names the
offending row with a `<file>:<line>` location.

- `doubling` — the canonical contains the wrong-form as a word, so the rule
  fires on *already-correct* text (`Brin Bundlewine` →
  `Brin Bundlewine Bundlewine`). Note the trigger is a **correct** transcript,
  not a mangled one — the better the ASR, the more damage. `apply_replacements.py`
  now refuses these rules and prints what it skipped, so the row is inert until
  rewritten. Fix by dropping the row (a bare short name standing alone is fine)
  rather than by editing the canonical.
- `conflict` / `noop` — one wrong-form with two canonicals; or a row mapping
  a form to itself.
- `chained` (warn) — a canonical is also someone else's wrong-form, so output
  depends on rule order.
- `split_section` (warn) — same canonical with rows in two sections; the next
  `add_to_glossary.py --section` append will silently create a third.
- `common_word` / `corpus_lower` (warn) — the automated form of the
  case-insensitivity gate described in Phase 4. `common_word` consults a small
  built-in list; `--corpus` is the reliable one, flagging wrong-forms that
  genuinely occur lowercase in a real transcript. Warnings are for review, not
  automatic rejection: `Brewberry` and `Thunder Wave` both trip `corpus_lower`
  and both are correct rules.

Replacement is expected to be **idempotent** — running the pass twice must
equal running it once. Re-applying the glossary to the candidate (to a second
scratch path) should produce a byte-identical result; if it doesn't, a row is
corrupting correct text and the lint will say which. This property is what makes
Phase 7's import trustworthy — a non-idempotent row puts a corruption in the
record's `now` text, where it reads as an approved correction.

Then apply the now-updated glossary to the transcript, **to scratch**:

```bash
python ~/.claude/skills/vtt-spell-pass/apply_replacements.py \
  --vtt <vtt> \
  --glossary <campaign>/notes/vtt_transcription_corrections.md \
  --output "$SCRATCH/candidate.cleaned.vtt"
```

`--output` is required, there is no `--in-place`, and the script refuses to
write a `.cleaned.vtt` that an existing `transcript_corrections.yaml` claims
(see "What this skill delivers"). The candidate is an input to Phase 7, not the
deliverable — nothing downstream reads it.

Report the per-pair replacement count back to the user.

### Phase 5.5 — assert the output against canon (deterministic, no LLM)

Requires a CampaignGenerator checkout with `entity_registry/resolve.py`
(CampaignGenerator#477). Skip if the campaign has no registry.

```bash
python ~/.claude/skills/vtt-spell-pass/lint_glossary.py \
  --glossary <campaign>/notes/vtt_transcription_corrections.md \
  --campaign-dir <campaign> \
  --campaign-generator ~/src/CampaignGenerator \
  --verify-output <the .cleaned.vtt this run produced> \
  --quiet
```

Two checks, both ERROR, both assertions rather than review queues — there is no
card, no cluster, and nothing to decide per candidate. Either the output is
canon or it is not.

- **`canon_conflict`** reads the glossary rows. A row whose own **canonical**
  disagrees with `config/party.yaml` / the registry, or which is itself another
  row's wrong-form, is a standing rewrite rule that manufactures the error in
  every future transcript.
- **`output_not_canon`** reads what this run *produced*. Every proper noun in it
  must already resolve to itself; anything coming back `is_change: true` is a
  name written in a form the campaign's own canon chain rejects. `not_canon` is
  ignored — unknown names are this skill's normal input.

**Why the second one exists.** Out-of-the-Abyss accumulated 1,737 occurrences of
`Grygum` across 39 files, in every session with a cleaned transcript, while
`**Gyrgum**` was the canonical the whole time and `Grygum` sat in the *wrong*
column of its own row. No row-level check could see it: the glossary was
correct. It entered through a card decision and landed in the output. The
origin is still in `summaries/20260907/vtt_spell_pass_decisions.json` — the card
`gurrigam__grygum`, marked **discuss** with the note *"This is player Grygum
confirm spelling"*. The conversation that note asked for never happened.

A discuss note is an instruction to talk, not a pre-approval — and this phase is
the backstop for when that rule is broken anyway.

### Phase 6 — re-scan to confirm

Re-run `find_unknowns.py` against the candidate, with the same
`--skip-before "$TRIM_S"`. Any remaining
unknowns mean either (a) a candidate slipped through pre-classification
or (b) a new word the user didn't get to. Show the user the diff and ask
whether to do another pass.

Treat a residual that was never on the review page as a real question, not
noise: put it to the GM before Phase 7. *Evidence — OOTA ch15/ch19
(2026-09-27):* the re-scan surfaced `Erdin Blackskull` and `Gustavo`, both
absent from the pages; the GM made both rows.

Expect **false residuals** to remain (see Phase 1) — multi-word capitalised
runs like `And Kalan`, `The Helmed Horror`, `Helmed Horror No` whose embedded
name is already correct. These are *not* a reason for another pass; only a
residual whose embedded proper noun is actually *wrong* is. Also grep the
candidate for accidental doubling from full-name wrong-forms (e.g.
`Strongbranch Strongbranch`). **Fix these in the glossary and re-run Phase 5**,
not by editing the candidate — a doubling is a bad *row*, and an edit leaves it
in place to fire again next session. `lint_glossary.py` names the fix.

### Phase 7 — hand the diff to `sd_corrections`, then regenerate

The candidate is a proposal. Turn it into record entries, get them reviewed,
and let CampaignGenerator generate the tape:

```bash
cd <session-dir>

# 1. one entry per differing cue, all verified: false
sd_corrections import --dir . \
  --raw <stem>.transcript.vtt \
  --edited "$SCRATCH/candidate.cleaned.vtt" \
  --record "$SCRATCH/proposed.yaml"

# 2. review, then merge into ./transcript_corrections.yaml (hand-merge if one
#    already exists — `import --force` discards its notes and verified flags)

# 3. generate the tape and confirm
sd_corrections apply --dir .
sd_corrections check --dir .          # expect: no findings
```

Notes that matter:

- **Pass `--raw` explicitly whenever the session has more than one non-cleaned
  `.vtt`** (any `audio-to-vtt` run leaves `<stem>.transcript.retranscribed.vtt`
  beside the original). Auto-detection demands exactly one and exits 2
  otherwise. The raw you name is the one the record is written against, and it
  determines which `.cleaned.vtt` `apply` produces.
  `--raw` belongs to `import` only. Once the record exists, `apply` and `check`
  read the raw's name from the record's `transcript:` field; they reject
  `--raw`, and they ran cleanly beside a `transcript.speakers.vtt` (OOTA
  ch15/16/19, 2026-09-27).
- **Every imported entry lands `verified: false`.** Here that is a formality,
  not a backlog: Phase 3 already put each cluster to the GM. Flipping
  `verified: true` is transcribing rulings that were already made — so do it
  entry by entry against your Phase 3 answers, and **delete** rather than
  approve any cue the GM did not rule on. An import captures *whatever* differs,
  including a substitution a glossary row made in a context nobody looked at.
- **`import` writes one entry per cue, not per substitution.** Two glossary
  rows firing in one cue produce one entry whose `now` holds both fixes; that is
  correct, and the record refuses two entries on a single cue.
- Add the Phase 4 one-off entries here too, with `verified: true` — they never
  went through the glossary, so `import` does not know about them.
- **`apply` is all-or-nothing.** If any `was` no longer matches the tape,
  nothing is written and every failure is named. A stale entry means the raw
  tape changed under the record; fix `was` or drop the entry.
- Deleting an entry is how you *revert* a substitution: drop it and the next
  `apply` restores what was spoken.

Finally, record the transcript as processed so future runs against the same path
are no-ops:

```bash
python ~/.claude/skills/vtt-spell-pass/state.py \
  --state <campaign>/notes/.vtt_spell_pass_state.json \
  processed <vtt-path>
```

**Then verify the applicable speaker path.** For native labelled archives, assert
unchanged cue count, timing lines and every speaker prefix after regeneration; do not
reassign humans or PCs. If the archive is unlabelled and has a separately approved
speaker layer, carry those labels onto the cleaned tape as follows. In that path the
`.cleaned.vtt` is unlabelled, like its raw. Build `transcript.cleaned.speakers.vtt` cue
by cue:
the timing line from `.speakers.vtt`, its label, and the cleaned cue's text.
The two files must have the same cue count and identical timing lines; stop if
not. Copy the `.speakers.vtt` header `NOTE` and add one line naming the cleaned
source. Strip trailing whitespace: joining a file's final cue picked up a stray
space on OOTA ch15. Verify every cue, text against the cleaned tape and label
against `.speakers.vtt`, and expect zero mismatches. Rebuild it whenever either
input changes, e.g. after a late cue ruling in either skill.


## Batch mode — a whole campaign's backlog (`batch/`)

For many chapters at once, the deterministic half is scripted so every agent
computes the same residual:

- `batch/batch_scan.py --campaign-dir <c> --dir <chapter> --scratch <s>`
  resolves the declared NPC files through the same staging adapter, runs
  Phase 0, Phase 1 (apply then re-scan) and the sibling lookups for one chapter,
  and writes `<batch-dir>/<chapter>/scan.json`.
- An agent per chapter fills in judgments per `batch/AGENT_BRIEF.md` and writes
  `proposals.json` beside it.
- `batch/merge_proposals.py --campaign-dir <c> --wave <n>` merges a wave into one
  GM question queue, applying the two checks no single agent can make: the
  corpus-wide lowercase gate (against `<batch-dir>/corpus_all.txt`) and
  cross-chapter conflicts for the same wrong form.
- `batch/stage_c.py --campaign-dir <c> --scratch <s> --dry-run` applies the
  glossary to every manifest target in scratch, before anything is written,
  and reports chained rules, doubling artefacts the apply introduced, and any
  file a second apply still changes (not idempotent). Exit 1 means it found
  one of those. `--apply` is not implemented yet; Phase 5 still writes the
  cleaned files.

Run data (`manifest.json`, `known_flat.txt`, the per-chapter folders) stays in
the campaign under `--batch-dir`, default `<campaign>/notes/spell_pass_batch/`.
Only the orchestrator writes the glossary.

## Batch review page

Replaces Phase 3's chat walk whenever more than three questions are pending (and
whenever the GM chose the batch page). Phases 0–2.7 and 4–7 are unchanged, and the
shell path stays exactly as documented for three or fewer. Full contract:
`~/.claude/skills/_shared/review-artifact/CONTRACT.md`; hosting, pagination and
saved-state rules: `~/.claude/skills/_shared/review-artifact/SERVING.md`. Do not
publish this review as a claude.ai Artifact.

**Where the review files live.** This skill keeps its review record in the
session directory, not `$SCRATCH`: `<session-dir>/spell_review/review_items.json`
(the queue), `review.html`, `decisions.json`, and the id sidecar map
`spell_review/review_map.json`. They are `.json`/`.html`, so they cannot trip
`sd_corrections`' `*.vtt` glob, and they are the only trace of the question the
GM was actually asked. Nothing else this pass writes goes under the session
directory (see "What this skill delivers"). For a paginated queue, each page
gets its own queue/page/decisions files plus the coverage manifest (Phase 3).

```bash
REVIEW="<session-dir>/spell_review"; mkdir -p "$REVIEW"
python ~/.claude/skills/vtt-spell-pass/render_review.py \
  --queue "$REVIEW/review_items.json" \
  --output "$REVIEW/review.html"
```

`render_review.py` is a VTT-specific adapter over the shared review-artifact
renderer (`_shared/review-artifact/build_review.py`), shared byte-for-byte with
the Codex port. It turns each queue item into a card — title, the approve
outcome, the reject outcome chosen by `reject_as`, and the verbatim evidence —
derives a valid `reviewId` from `vtt-spell-pass:<target_vtt>`, lists
`summary.auto_dismissed` and `summary.phase2_dropped` in the footer, and passes
a queue-level `extraVerdicts` through to the page. The HTML is standalone,
keeps no browser storage (a reload loses unsaved marks), opens unmarked unless
the hosted page restores validated decisions from this same frozen queue, and
exports the shared decision schema through Copy output or Save output. Never put
a verdict in the queue: `decision`/`note` from an earlier run render as text,
never as a pre-marked card.

Serve it with `/tailscale-publish`, using the decision-saving server:

```bash
python3 ~/.claude/skills/_shared/review-artifact/serve_review.py \
  --page "$REVIEW/review.html" --items "$REVIEW/review_items.json" \
  --out "$REVIEW/decisions.json" --host "$(tailscale ip -4 | head -1)" --port 8765
```

Summarize the counts, hand over the capability URL, and keep the server running
(prefer a durable managed process per SERVING.md for a long review). Fall back
to the HTML path only when the user explicitly asks for a local review or the
Tailscale address is unavailable — say which. Do not modify the glossary or
transcript while the page is awaiting review.

### The consent unit: pair or explicit complete-cue repair

**This is not negotiable and it is why this skill produces more cards than the
others.** The batch merger, `batch/merge_proposals.py`, states it directly:

> *"Consent granularity: the unit is the (wrong_form → canonical) PAIR.
> Questions are grouped by canonical for batching, but every member carries
> its own count and sibling verdict so the GM can accept some and reject
> others. **Collapsing a group into one yes/no would approve hallucinated
> members invisibly.**"*

Use one queue item per `(token → canonical)` pair for independent name
decisions. Phase 2.7 also permits an explicitly bundled complete-cue repair;
list every changed span and its exact write scope as that one consent unit. Do
not turn an unrelated canonical cluster into one blanket approval. Group
independent pair items by canonical in queue order so the GM reads its members
together, but never let approving one independent pair imply another. Every
member must retain its own count, context, and sibling verdict.

### A Table chatter button on every page

Declare it at the top level of the queue, so the GM can dismiss out-of-game
talk in one click instead of reading which reject a card means (OOTA ch004,
2026-09-25); `render_review.py` passes it through to the page:

```json
"extraVerdicts": [{"key": "chatter", "label": "Table chatter",
  "outcome": "Out-of-game talk, not a campaign name. Saved as ignored in <code>notes/.vtt_spell_pass_state.json</code>; the cue stays as spoken."}]
```

It is an ignore, never a correction. Reject still carries the card's own
reject text (usually "add to the known set" when `reject_as: known`).

### What needs no review

- `action ∈ {leave_alone, add_to_known_set}` (batch proposals) — no ruling needed.
- Glossary rows that already exist; Phase 0's known-misspellings pass applies
  those deterministic rules.
- Tokens Phase 2 drops as unambiguously non-campaign names. Summarize their
  counts and reasons, but do not create queue items for them.
- Candidates that pass the Phase 2.5 auto-dismissal gate (**`count == 1` AND
  `ordinary_words`**; never `inconclusive`, never `count ≥ 2`).

Record these in a top-level `summary` object — `phase2_dropped` and
`auto_dismissed` as lists of `{token, count, reason}` — and **list every
auto-dismissed token by name** (put the sibling line in `reason`); a count
alone does not let the GM pull one back. `render_review.py` renders it into
the page footer.

### What becomes a queue item

Every surviving candidate (batch: `action ∈ {propose, propose_low_confidence,
escalate, escalate_blocking}`), including low-confidence and blocking cases.
The queue must support correction, new-canon, ignore, chatter and discuss
rulings.

**Approve always means apply the correction; "real name, not a misspelling"
comes back as reject.** Each item's `reject_as` picks which reject its card
offers: `ignore` (not a name; saved to state) or `known` (*"not a misspelling —
add to the known set"*). Use `known` when the evidence leaves open that the
token is a real name — a module hit, both transcriptions agreeing, a named
thing in the line. An item with a null `canonical` defaults to `known`, and its
approve asks the GM to name the right form in the note. Never write an item
whose approve keeps the token as it is. Set `edit_mode: "targeted"` when the
fix fails the Phase 4 case-insensitivity gate, so approve means a cue-scoped
record entry, not a glossary row. Your recommendation goes in
`recommended_decision` (required on every item you are not sure of).

```json
{
  "id": "vucherton__vukradin",
  "token": "Vucherton",
  "canonical": "Vukradin",
  "section": "npcs",
  "count": 3,
  "chapters": 2,
  "context": "...a no-skimming clause that Mr. Vucherton insisted...",
  "reason": ["edit_distance", "metaphone"],
  "confidence": "medium",
  "sibling_verdict": "agent_corrected",
  "reject_as": "ignore",
  "recommended_decision": "approve_correction",
  "decision": null,
  "note": null
}
```

The queue's top level carries `target_vtt`, `session_dir`, `summary`,
`extraVerdicts` and `items`. Item ids must round-trip to the pair. Use
`<token>__<canonical>`, lowercased and non-alphanumerics collapsed to `_`, and
keep a sidecar map in `spell_review/review_map.json` from id → `{token,
canonical, section, count, reject_as}` — the page returns ids only. For
paginated reviews, first retain and validate each page export separately;
`decisions.json` is then the validated full-queue merge, with page IDs and
source decision files recorded in the manifest.

**Always put the verbatim excerpt in `context`.** A pair judged without its
context is the exact failure the pair-consent rule exists to prevent.

### Hand off, then stop

Give the user the Tailscale index/page URL (or the HTML path for an explicitly
requested local review) and **stop**. Resume when the GM says they have saved
— **never poll**, not on a timer, not "just checking". For paginated queues,
read each page as it is saved and report remaining pages without inferring
that they are approved. Validate every export against the exact page subset:

```bash
python ~/.claude/skills/_shared/review-artifact/read_decisions.py \
    --in "$REVIEW/decisions.json" --items "$REVIEW/review_items.json"
```

It exits 1 on an export with no `savedAt` (never read that as "approved
nothing") and 2 on an unknown id, a bad verdict, or an export from a different
queue. Never infer approval from the HTML or queue file's mere existence or
modification time. A "done" message triggers read-back; it does not approve
unmarked cards or override discussion notes.

### Verdict mapping — feeds Phase 4 unchanged

| verdict | action |
|---|---|
| **approve**, proposed canonical exists | apply the correction: `add_to_glossary.py --wrong <token> --right <canonical> --section <matching the canonical's EXISTING row>`; when the item says `edit_mode: targeted`, add a cue-scoped entry to `transcript_corrections.yaml` in Phase 7 instead of a glossary row |
| **approve**, proposed canonical is null | apply the correction with the canonical the GM named in the note; no canonical in the note → treat as **discuss** |
| **reject**, `reject_as: known` | append `<token> — <context excerpt> — <date>` to `notes/vtt_known_additions.md`; no glossary row |
| **reject**, `reject_as: ignore` | `state.py ignore "<token>"` |
| **chatter** (Table chatter) | `state.py ignore "<token>"`, regardless of the item's `reject_as`. The cue stays as spoken. |
| **discuss** + note naming a canonical | treat as approve with the GM's canonical, not the proposed one |
| **discuss**, no note | back to the shell, grouped with the other discussed pairs (`AskUserQuestion` if three or fewer remain, otherwise a follow-up review page) |
| **unmarked** | undecided — leave the pair for the next run and say so |

Retain the original saved export when a later chat answer resolves Discuss or
unmarked items; record the follow-up options, the GM's reply and the derived
ruling separately.

Then Phase 5 as written: **lint before applying.** `lint_glossary.py` exit 1
blocks the run — a batch of approvals is exactly when a `doubling` or
`conflict` row does the most damage.

## Important conventions

- **Speaker labels are stable.** `Thorin (Joe):` does not contain
  misspellings of "Thorin" worth catching — the helper strips speaker
  labels before scanning. If you suspect a label is wrong, that's a
  separate manual fix.
- **Possessive `'s` is auto-handled.** The applier extends each wrong-form
  to also catch its possessive (`Lavagul'` → `Lavagul's` → `Glabbagool's`).
- **Never map a bare first name to a full "First Last" canonical.** If the
  surname is independently corrected by another row, the two fire together
  and *double* the surname (this run: `Kellen → Kalan Strongbranch` plus
  `Strongbench → Strongbranch` turned "Kellen Strongbench" into
  "Kalan Strongbranch **Strongbranch**"). Map a bare first name to the bare
  first-name canonical (`Kellen → Kalan`) and let the surname row fix the
  surname independently; reserve full-name wrong-forms for inputs that
  actually contain a surname token (`Callan Strongfeld → Kalan Strongbranch`).
  **`lint_glossary.py` does not catch this** — the row is fine in isolation and
  only doubles when the transcript already supplies the surname, so grep the
  *candidate* for repeated surnames every run. It recurs: this pass found
  `Toblin → Toblen Stonehill` turning "Toblin Stonehill" into
  "Toblen Stonehill **Stonehill**"; fixed by demoting it to `Toblin → Toblen`.
- **Don't silently expand the user's variant lists.** If the user says
  "add X as a misspelling of Y", add exactly X — not your guesses about
  related forms. (See memory: `feedback_scope_discipline`.)
- **Don't replace inside speaker labels or VTT cue metadata.** The
  applier uses word-boundary regex on the full text — generally safe, but
  if a wrong-form is also a real word ("May" the month vs "May" the
  surname), prefer skipping rather than replacing. Flag to the user.
- **The glossary lives in `notes/`, which is excluded from the mempalace.**
  This is intentional — the glossary is a cleanup-pass reference, not
  campaign canon. Don't try to mine it.
- **Glossary and record are different objects; keep them straight.** The
  glossary (`notes/vtt_transcription_corrections.md`) is a *standing rule set*,
  campaign-wide and reusable, so every row must be safe applied blind to any
  future transcript. The record (`<session-dir>/transcript_corrections.yaml`) is
  *what actually happened to this one tape*, cue-scoped and auditable. A fix too
  dangerous to generalise belongs only in the record. Nothing belongs only in a
  file you edited by hand.

## Why this design

The glossary is a hand-curated **boundary** between sloppy transcription
and canon. The user reviews every addition. The skill never invents
canonical forms — it only:

- applies what the user has already approved (Phase 1, Phase 5), and
- surfaces unknowns and asks (Phase 3).

This matches the global rule: *LLMs are renderers, not architects. Good
pattern: LLM extracts → human reviews and imposes structure → LLM renders
inside that structure.* Phase 1 is deterministic extraction; Phase 3 is
the human checkpoint; Phase 5 is deterministic rendering.

Phase 7 exists because that checkpoint used to leave no trace. The pass applied
what the GM approved, wrote the cleaned tape, and kept the *rules* in the
glossary — but not what any individual cue became, and not the one-off edits
that never earned a rule at all. So the tape everything downstream measures
verbatim against was, in the end, unreviewable: on Phandalin ch46, 74
substitutions nobody could enumerate, three of them inventing a surname. The
record closes that gap without moving any decision away from the GM: the
glossary still holds the approved rules, and the record now holds the approved
*results*. That is also why the applier's `--output` has no default — the one
path it used to default to is the one it must never write.
