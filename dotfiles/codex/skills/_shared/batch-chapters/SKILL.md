---
name: batch-chapters
description: Run one or more campaign chapters through a requested range of the post-recording pipeline, including transcript front end, reviewed summaries, staged consistency, and recap removal. Use for "run BATCH.md", "batch these chapters", or "run every phase through a named stage"; individual stage skills still own their methods.
---

# Batch chapters

For Zoom meeting summaries with no usable recording or transcript, follow the
[Zoom notes and GM memory workflow](ZOOM-NOTES.md). This applies even when the
user asks for an enhanced summary. Record this source cohort in the batch ledger.

Resolve the actual summary writer before generation. Use Astra (gpt-6.2-astra) on Codex or Opus on Claude. Never use Haiku to draft, rewrite, expand, or delegate a session summary, including via a CLI default, batch worker, or fallback. If the selected large model is unavailable, report the blocker before changing models or providers.

This skill owns the *whole requested run*: inventory, stage order, review gates, carry-forward, and a final completeness audit. It works for one chapter or several. Read [BATCH.md](BATCH.md) for the batch mechanics and `~/.codex/skills/_shared/review-artifact/CONTRACT.md` for review pages. Read the campaign's `AGENTS.md` and any campaign guidance in `CLAUDE.md` for its canon chain, glossary rules and commit scope. The authoritative stage order is `~/src/CampaignGenerator/docs/design/SkillPipelineOrder.md`. Read each stage's `SKILL.md` before running it so it governs its method and output checks.

## Define the run

1. Start from a fresh view of `origin/main`, inspect unmerged chapter work, and inventory each chapter's source media, transcript provenance and coverage, speaker labels, Stage 0 source, and existing outputs. Follow BATCH.md's media and cohort checks. Do not infer completion solely from a filename.
2. Resolve the user's endpoint against the pipeline order. “Through X” includes every required preceding stage from the earliest missing one through X, in order. For an already completed stage, inspect its review decisions, applied edits, manifest, and verification before marking it complete. Treat optional stages as specified by the pipeline and the user's scope; record why an optional stage was run or skipped.
3. Keep `LEDGER.md`, cohort `batch.json` configs and standing `RULINGS.md` together in durable scratch storage. Record one ledger row per chapter and stage with status (`NOT STARTED`, `RUNNING`, `AWAITING GM`, `COMPLETE`, `BLOCKED` or `NOT APPLICABLE`), inputs, outputs, decision file, verification and carry-forward. Record blocked chapters and their reasons, update the ledger after every stage and append standing rulings as the GM makes them.
4. Show a table of input gaps and consequences, one row per chapter. Collect unresolved run-wide decisions together using BATCH.md's setup checklist, including single-source acceptance, prep with commit dates and which derivatives go stale if an existing summary is replaced. Keep unanswered decisions pending. Preserve the selected backend, model and prep set across consistency stages.

## Review routing and batch continuity

Use `$review-pages` for any set of more than three questions or approvals. Handle
sets of three or fewer in the current chat with the exact before and after text
for each proposed edit. Count the complete pending set before handoff,
including follow-ups and setup questions. Do not split a larger set into small chat
groups to avoid the threshold. Serve decision pages with the shared review kit and read
saved rulings before applying edits. Reuse explicit review routing and run choices
already established in this conversation; ask only for missing or changed choices. An
explicit user routing choice overrides this default.

Follow `$review-pages` for delivery, which defaults to Tailscale and private LAN
on one service with shared saves. Verify the exact page on both routes and give
both verified URLs at handoff. If a route fails, name it and give the surviving
verified URL. Verify cross-route saves with a disposable review. When a paginated review accompanies a managed
grounding merge, verify its frozen Git artifacts and saved decisions through
the review-pages Git replay gate before merging.

For large review queues, cap each page at 100 decision items and provide numbered pages
with previous/next navigation and per-page saved progress. Keep Clef batches first when
requested. Give each page its own review ID and validated decision file; aggregate
coverage across pages without duplicating or dropping items. Route by the complete
pending set before paginating. Small queues may
keep separate Clef groups and individual cards on one page. Read
`~/.codex/skills/_shared/review-artifact/SERVING.md` for durable hosting, saved-state restoration
and mobile checks; current-phase navigation must not count completed history pages.

Keep a multi-chapter request in one run ledger and current conversation unless the user requests a separate conversation. Different transcript-provenance cohorts may need separate front-end queues or batch configs within that run; reunite them at the common stage boundary without skipping their prerequisites. Do not interpret “one batch” as permission to bypass attribution or review gates.

Record the selected generation backend, model and reasoning effort separately from where the conversation runs. “Use this conversation” preserves the existing model and backend. Resolve ambiguous requests to transfer work to another conversation or provider before transferring it. Continue independent inventory work meanwhile.

## Execute every stage through the endpoint

For each chapter, use the pipeline order. Transcript front-end stages use their own
attribution and spell-pass apply procedures. Document-editing stages use BATCH.md's full
review loop: deterministic run, adjudication, validation, review handoff, saved decision
read-back, re-asks, dry-run, apply, manifest, verification, and stage commit when the
repository workflow calls for it. A later stage cannot consume output that is still
awaiting GM review. Treat content application and post-apply verification as separate
checkpoints: if a manifest or report fails after edits land, verify the recorded output
hashes and resume the unfinished checks rather than applying again.

Keep saved GM decisions separate from agent dispositions. An earlier agent’s `false_positive`, ignore, or benign assessment is a hypothesis to recheck against the primary evidence, not a GM ruling. Disclose an earlier dismissal when correcting its interpretation; reserve a prior-ruling conflict for an actual saved GM choice. If a correction needs an upstream carry-back, prepare the exact file, before/after text and counts before handoff, and make the approval scope explicit for every file.

For review cards about uncertain recorded words, include a short inline original-audio player when the matching recording is available. Use `~/.codex/skills/_shared/review-artifact/AUDIO.md`, keeping the exact edit, transcript/ASR readings, and keep-verbatim option beside it.

For transcript questions, follow Phase 2.7 of `~/.codex/skills/vtt-spell-pass/SKILL.md` for complete-utterance coverage and merged previews. Carry prior approvals forward and expose only genuinely unresolved repairs.

Before moving forward, check the stage's own completion evidence:

- Inputs came from the intended recording and prior reviewed artifact, or from the approved Zoom-notes sources. The applicable source and prep choices are recorded.
- Every review card has a saved ruling or a recorded chat ruling. Unmarked, unsaved, and
  Discuss items remain open until resolved. Preserve the original export when a later
  chat answer resolves it; record the exact question/option mapping, the GM's reply and
  its scoped interpretation separately. A factual concern such as “is this the only
  summary?” needs a primary-source coverage check before re-asking the pending edit.
- Approved edits landed in their origin files with exact counts. Regenerate derived copies with their owning tools. Tape corrections go through the owning transcript skill. For bulk carry-forward fixes, follow BATCH.md's `batch.py apply-edits` procedure and use the exact approved scope.
- The stage manifest records the sources, rulings, false positives, open items, and verification. Run the stage's quote and inline-quote checks where required; an automated flag needs manual VTT adjudication.
- Search the next generated artifact for ruled wording that may have been reintroduced. Resolve conflicts against the earlier ruling before advancing.

For a run ending at recap removal, the ledger must explicitly account for speaker attribution or its applicable alternative, VTT spell pass, Stage 0 consistency, enhancement, Stage 1 consistency, and recap removal. At Stage 1, record that the reviewed Stage 0 draft was supplied as context, and record both blockquote and inline quote results. If an old run omitted either check, complete that check before counting Stage 1 as done. These are evidence gates, not extra stages.

If work pauses at a review gate or context boundary, leave the ledger with the exact next action and unresolved IDs. Resume from that ledger and revalidate current files; do not skip a pending gate or repeat an already applied edit.

## Close the run

Audit the ledger against every stage from the earliest needed stage through the requested endpoint. Mark each `COMPLETE`, `NOT APPLICABLE` with reason, or `BLOCKED` with the missing input or ruling. Verify the final artifact and report the chapters completed, stages not run, open items, and the next pipeline stage. Do not describe the full requested flow as complete while any in-scope ledger row is unresolved.

When the user also requests publication or issue close-out, verify the
merged/default-branch state and each issue's actual completion gate. Use the
repository's publisher for derived summary copies and keep that verification separate
from source-pipeline completion. Close only covered children, including earlier merged
work when verified, and update the parent's remaining inventory. A completed local file
or source-recovery PR alone is insufficient; push, PR and merge still follow the user's
authorized scope.
