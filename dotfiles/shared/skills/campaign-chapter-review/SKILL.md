---
name: campaign-chapter-review
description: Use when reviewing or editing D&D campaign narrative chapter markdown generated from session transcripts, especially when the user provides a campaign root path and a current summary/chapter file. Loads the GM-declared mneme brief, checks continuity against declared campaign sources, and uses character voice files and examples; edits to a new sibling file unless explicitly told otherwise.
---

# Campaign Chapter Review

## Overview

Review campaign narrative chapters as canon-bearing fiction, not generic prose. The goal is a clean edited copy that preserves session truth, character voice, campaign continuity, and the user's established chapter style.

The user normally provides:
- a campaign root path, such as `~/phandalin/Phandalin` or a WSL UNC path to it
- a current summary/chapter markdown file, usually under `summaries/YYYYMMDD/`

## Campaign Inputs

Resolve the supplied campaign root to the workspace mneme owns. For a WSL UNC path such as `\\wsl.localhost\Ubuntu-24.04\home\...`, use the equivalent WSL path in shell commands. Do not copy campaign files into the workspace unless the user asks.

The supplied chapter is the editing input and can be a draft outside the corpus. For campaign reference material outside the corpus, look under `voice/` for narrator guides and `examples/` for prose samples.

Resolve `$SKILL_ROOT` per your harness's global `## Harness Runtime Mapping` before running any bundled helper script below.

## Workflow

1. Resolve and load the campaign brief before reviewing the chapter.

   ```bash
   python3 "$SKILL_ROOT/_shared/corpus/corpus_files.py" --brief --campaign-dir "$CAMPAIGN_ROOT"
   ```

   If the helper prints `REFUSE:` (exit 2), stop the review and show its message to the GM. Use the workspace mneme owns if the message reports a second checkout. Never substitute a hardcoded path, a whole kind, a glob, or `.mneme/corpus.toc.json`.

   Check the `# campaign:` line before opening any paths. Continue only for obelisk, toee, out-of-the-abyss, or Phandalin. For any other campaign, stop and report that the skill does not support it.

   Read the tab-separated `BRIEF` paths in the order returned. Load campaign context up front only from these paths. Keep the `MAP` rows to locate grounding, party, and summaries evidence during review.

2. Inspect the supplied chapter's line count, headings, and opening section, then read the remaining sections as needed. When a continuity question arises:

   - Search the campaign palace with `mempalace_search` (when available), a focused query and a wing from the map (`grounding`, `party`, or `summaries`). If the wing-filtered search misses, retry without the wing filter because a file declared in multiple kinds may be indexed under only one wing.
   - Check that the cited path appears in the relevant kind's file list before reading the passage that confirms the claim. Follow grounding citations into the declared summaries. Session summaries are the authority when they disagree with grounding. Ignore campaign bible splits under `docs/chapters/`.
   - Ask the same helper for the relevant kind's exact file list. If palace search is unavailable or a kind has no searchable files, search within the returned paths. For example, list the declared summary files with:

     ```bash
     python3 "$SKILL_ROOT/_shared/corpus/corpus_files.py" summaries --campaign-dir "$CAMPAIGN_ROOT"
     ```

     Use only the returned paths to locate the evidence. Apply the same refusal rule to any kind lookup.

3. Load only the voice/example files needed for narrators present in the chapter. Prefer headings and filenames to identify narrators.

4. Review in four passes (see [references/review_checklist.md](references/review_checklist.md) when extra structure is helpful):
   - **Canon continuity:** names, locations, timeline, item ownership, resolved/open threads
   - **Narrator voice:** each POV should match its voice file and examples, not generic polished prose
   - **Transcript artifacts:** garbled phrases, accidental player/table wording, malformed quotes, repeated generated motifs
   - **Chapter clarity:** scene transitions, causality, spatial orientation, whether facts/inferences/beliefs are distinguished

5. Write an edited copy as a sibling of the original file unless the user specifies a destination. Use a conservative suffix such as:
   - `*-edited.md`
   - `*-reviewed.md`
   - `*-canon-edit.md`

6. Verify with a diff and a small targeted scan for known risk strings.

## Editing Rules

- Preserve the original file.
- Preserve event order unless a passage is clearly out of order and the session/chapter context proves the correction.
- Prefer small repairs over rewriting whole scenes.
- Do not invent session events, dialogue, or discoveries.
- Treat GM planning details as private unless the chapter text or campaign evidence shows the party knows them.
- Keep character interiority character-specific:
  - factual uncertainty is fine in narration
  - revealed canon should not become stronger than the session supports
  - GM-only causes should remain implications unless already revealed
- Keep Markdown structure intact.

## Review Lens

Use these labels mentally while editing:

- **clarity:** confusing wording, unclear referents, scene geometry, missing setup
- **canon:** contradiction with campaign/world/party state
- **voice:** narrator does not sound like their guide/example
- **timeline:** location/order drift, premature references to later events
- **overclaim:** text asserts something as fact that should remain belief or inference
- **artifact:** transcript cleanup issue, malformed phrase, duplicated model pattern

## Preflight Script

For cheap mechanical checks, run:

```bash
python3 "$SKILL_ROOT/campaign-chapter-review/scripts/preflight_chapter.py" CHAPTER.md
```

The script flags likely transcript artifacts and high-risk continuity words. It is not authoritative; use it as a checklist before and after editing.

## Output

When finished, report:
- edited file path
- original file left untouched
- the highest-signal categories of edits made
- any residual concerns that need GM judgment
