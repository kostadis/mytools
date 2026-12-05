---
name: batch-chapters
description: Run one or more campaign chapters through a requested range of the post-recording pipeline — transcript front end, Stage 0 consistency, enhancement, Stage 1 consistency, remove-recap — with inventory first, one subagent and one review page per chapter per stage, all-or-nothing apply, and a run ledger that keeps every chapter × stage accounted for. The stage skills still own their methods. Use when the user says "batch these chapters", "run BATCH.md", "run chapters X–Y through <stage>", or "take the new chapter through every phase up to <stage>". Invoke as /batch-chapters [through-stage] [session-dir ...].
---

# Batch chapters

For Zoom meeting summaries with no usable recording or transcript, use the **Zoom notes and GM memory** route in `chapter-summarise`. This applies even when the user asks for an enhanced summary. Record this source cohort in the batch ledger.

Resolve the actual summary writer before generation. Use the user's selected frontier writer model (e.g., Opus on `claude-code`, Astra / `gpt-6.2-astra` on `codex-cli`, or an explicitly authorized frontier model). Never use Haiku or a small/lite model to draft, rewrite, expand, or delegate a session summary, including via a CLI default, batch worker, or fallback. If the selected large model is unavailable, report the blocker before changing models or providers.

This skill owns the *whole requested run*: inventory, stage order, review gates, carry-forward, and a final completeness audit. It works for one chapter or several. Read `~/.gemini/config/skills/_shared/batch-chapters/BATCH.md` for the batch mechanics (shared with Claude and Codex; read `<skills>` there as `~/.gemini/config/skills`) and `~/.gemini/config/skills/_shared/review-artifact/CONTRACT.md` for review pages. Also read the campaign's `AGENTS.md` / `CLAUDE.md`: canon chain, glossary-inversion rule, one campaign per commit. The authoritative stage order is `~/src/CampaignGenerator/docs/design/SkillPipelineOrder.md`. Read each stage's `SKILL.md` before running it; that skill owns its method and output checks. Do not substitute this wrapper for a stage skill.

## Define the run

1. Start from a fresh view of `origin/main`, inspect unmerged chapter work, and inventory each chapter's source media, transcript provenance and coverage, speaker labels, Stage 0 source, and existing outputs. Follow `BATCH.md`'s media and cohort checks. Do not infer completion solely from a filename.
2. Resolve the user's endpoint against the pipeline order. "Through X" includes every required preceding stage from the earliest missing one through X, in order. For an already completed stage, inspect its review decisions, applied edits, manifest, and verification before marking it complete. Treat optional stages as specified by the pipeline and the user's scope; record why an optional stage was run or skipped.
3. Make a durable run ledger, with one row per chapter and stage. Record `NOT STARTED`, `RUNNING`, `AWAITING GM`, `COMPLETE`, `BLOCKED`, or `NOT APPLICABLE`, the input and output paths, the review decision file, verification result, and any carry-forward item. Update it after every stage. A `BLOCKED` chapter is explicit; it is never silently omitted from the batch.
4. Show material input gaps as a table, one row per chapter, then ask (in chat or via `ask_question`) only for decisions the existing session does not already authorize: stages per chapter, backend/model, each blocked chapter, single-source acceptance, replacing older `session-summary.md` files (name the `scene_extractions*/` and `narration/` dirs that go stale), and the prep set. An unanswered or timed-out question is not a decision: re-ask. Preserve the selected backend, model, and prep set across every model-bearing consistency stage.

## Review routing and batch continuity

Use Tailscale (`/tailscale-publish`, with `~/.gemini/config/skills/_shared/review-artifact/serve_review.py` for decision pages) for any set of more than three questions or approvals; handle sets of three or fewer in the current chat with the exact before and after text. Count the complete pending set before handoff, including follow-ups and setup questions. Do not split a larger set into small chat groups to avoid the threshold. Serve decision pages with the shared review kit (`--save local`) and read saved rulings before applying edits. Reuse explicit review routing and run choices already established in this conversation; ask only for missing or changed choices. An explicit user routing choice overrides this default.

When the batch opts into dual private delivery, use the shared `/review-pages` bundle service and verify the exact page on the LAN and Tailscale addresses. Give both verified URLs in the initial review handoff and identify either route that failed. Reuse one service and save state. Verify cross-route save and readback on a disposable review. When a paginated review accompanies a managed grounding merge, verify its frozen Git artifacts and saved decisions through the `/review-pages` Git replay gate before merging.

For large review queues, cap each page at 100 decision items and provide numbered pages with previous/next navigation and per-page saved progress. Keep Clef batches first when requested. Give each page its own review ID and validated decision file; aggregate coverage across pages without duplicating or dropping items. The page cap does not change the Tailscale routing threshold for the complete pending set. Small queues may keep separate Clef groups and individual cards on one page. Read `~/.gemini/config/skills/_shared/review-artifact/SERVING.md` for durable hosting, saved-state restoration, and mobile checks; current-phase navigation must not count completed history pages.

Keep a multi-chapter request in one run ledger and current conversation unless the user requests a separate conversation. Different transcript-provenance cohorts may need separate front-end queues or batch configs within that run; reunite them at the common stage boundary without skipping their prerequisites. Do not interpret "one batch" as permission to bypass attribution or review gates.

Record the selected generation backend, model, and reasoning effort separately from where the conversation runs. "Use this conversation" does not change the model or backend. If a request to hand work to another conversation or provider is ambiguous, resolve the destination before transferring anything; continue independent inventory work meanwhile.

## Execute every stage through the endpoint

For each chapter, use the pipeline order. Transcript front-end stages use their own attribution and spell-pass apply procedures. Document-editing stages use `BATCH.md`'s full review loop: deterministic run, adjudication, validation, review handoff, saved decision read-back, re-asks, dry-run, apply, manifest, verification, and stage commit when the repository workflow calls for it. A later stage cannot consume output that is still awaiting GM review. Treat content application and post-apply verification as separate checkpoints: if a manifest or report fails after edits land, verify the recorded output hashes and resume the unfinished checks rather than applying again.

Keep saved GM decisions separate from agent dispositions. An earlier agent's `false_positive`, ignore, or benign assessment is a hypothesis to recheck against the primary evidence, not a GM ruling. Disclose an earlier dismissal when correcting its interpretation; reserve a prior-ruling conflict for an actual saved GM choice. If a correction needs an upstream carry-back, prepare the exact file, before/after text, and counts before handoff, and make the approval scope explicit for every file.

For review cards about uncertain recorded words, include a short inline original-audio player when the matching recording is available. Reuse the preferred audio-evidence layout (`~/.gemini/config/skills/_shared/review-artifact/AUDIO.md`), keeping the exact edit, transcript/ASR readings, and keep-verbatim option beside it.

For transcript questions, follow the complete-utterance and merged-preview pass (`~/.gemini/config/skills/vtt-spell-pass/SKILL.md`, Phase 2.7). A correct isolated word pair must not hide other garbled words in the same passage; carry prior approvals forward and expose only genuinely unresolved new repairs.

Before moving forward, check the stage's own completion evidence:

- Inputs came from the intended recording and prior reviewed artifact; the transcript and prep choices are recorded.
- Every review card has a saved ruling or a recorded chat ruling. Unmarked, unsaved, and Discuss items remain open until resolved. Preserve the original export when a later chat answer resolves it; record the exact question/option mapping, the GM's reply, and its scoped interpretation separately. A factual concern such as "is this the only summary?" needs a primary-source coverage check before re-asking the pending edit.
- Approved edits landed in the named target files with exact counts. Tape corrections were regenerated and checked through the owning transcript skill. Earlier-stage carry-backs were applied only when the ruling covers those files.
- The stage manifest records the sources, rulings, false positives, open items, and verification. Run the stage's quote and inline-quote checks where required; an automated flag needs manual VTT adjudication.
- Search the next generated artifact for ruled wording that may have been reintroduced. Resolve conflicts against the earlier ruling before advancing.

For a run ending at recap removal, the ledger must explicitly account for speaker attribution or its applicable alternative, VTT spell pass, Stage 0 consistency, enhancement, Stage 1 consistency, and recap removal. At Stage 1, record that the reviewed Stage 0 draft was supplied as context, and record both blockquote and inline quote results. If an old run omitted either check, complete that check before counting Stage 1 as done. These are evidence gates, not extra stages.

If work pauses at a review gate or context boundary, leave the ledger with the exact next action and unresolved IDs. Resume from that ledger and revalidate current files; do not skip a pending gate or repeat an already applied edit.

## Antigravity specifics

- **Plumbing:** `~/.gemini/config/skills/_shared/batch-chapters/batch.py` (`validate | read | apply | apply-edits | manifest`). Archived briefs: `~/.gemini/config/skills/_shared/batch-chapters/briefs/{stage0,enhance,stage1,recap}.md`; substitute `<skills>` with `~/.gemini/config/skills` when copying one.
- **Run ledger:** keep `LEDGER.md`, `batch.json`, and standing `RULINGS.md` in a durable scratch directory outside Git worktrees (e.g., the conversation scratch folder or `/tmp/batch_<name>/`).
- **Agent per chapter:** use `invoke_subagent` (TypeName `self`, or `run_workflow` for larger fan-outs) when running multiple chapters in parallel. Spawn each chapter's subagent as soon as its deterministic run exits. Subagents write only findings, items, and the page builder: no review handoff, no campaign edits.
- **CampaignGenerator CLIs:** pass the campaign's authorized `--backend` (`claude-code`, `codex-cli`, `dgx`, `openrouter`, or `anthropic`) and the GM's chosen model explicitly.
- **Read-back:** `batch.py read` validates each saved `decisions_<stage>.json` against the items that built its page. Re-asks carry ±4 cues of context and speaker labels; a Discuss with no note comes back with your best guess as the first option (`BATCH.md`). Record answers, in the GM's own words, in `chat_rulings.json`.
- **Commits:** one per stage, one campaign per commit; check `git diff --cached` for audio files after any broad `git add`. Follow the branch + PR workflow and commit only when authorized.
- **Origin files only:** every edit lands in its origin file and replicas are regenerated with their own tools (`BATCH.md`, "Edits go to the origin file, never a replica"). `batch.py apply-edits` enforces this for bulk carry-forward fixes.

## Close the run

Audit the ledger against every stage from the earliest needed stage through the requested endpoint. Mark each `COMPLETE`, `NOT APPLICABLE` with reason, or `BLOCKED` with the missing input or ruling. Verify the final artifact and report the chapters completed, stages not run, open items, and the next pipeline stage. Do not describe the full requested flow as complete while any in-scope ledger row is unresolved.

When the user also requests publication or issue close-out, verify the merged/default-branch state and each issue's actual completion gate. Use the repository's publisher for derived summary copies and keep that verification separate from source-pipeline completion. Close only covered children, including earlier merged work when verified, and update the parent's remaining inventory. A completed local file or source-recovery PR alone is insufficient; push, PR, and merge still follow the user's authorized scope.
