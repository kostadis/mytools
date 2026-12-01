# Library OCR Recovery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans or superpowers:subagent-driven-development. Work through the checkboxes in order.

**Goal:** Recover searchable Markdown for the library's native-text exceptions with Indra OCR, bounded Mistral fallback, and restartable import into the existing batch.

**Architecture:** A Rust command reads the frozen batch database and tracks per-page recovery in separate local SQLite state. A narrow Python adapter reuses the existing Mistral OCR transport. Only the normal coordinator publishes into the library.

**Tech stack:** Rust, clap, rusqlite, Poppler, Indra OCR CLI, Python Mistral SDK.

**Spec:** [Library OCR recovery design](../specs/2026-11-30-library-ocr-recovery-design.md).

## Global constraints

- Read only documents with the recorded `PDF needs OCR: no native text` Markdown error. Keep PDFs byte-for-byte.
- Indra first. Pay only for confirmed fallback pages. Keep ambiguous empty pages local until their text status is resolved.
- Recovery may run alongside classification. Adjacent import requires the same lock used by the running batch.
- Carry physical page number, source hash, engine identity, run settings, and completion status into the manifest. Partial Markdown is available locally. Only complete recovery enters classification.

## Review focus

- A replaced PDF or different library database invalidates page checkpoints and blocks stale imports.
- A failure to invoke Indra must never cause a paid sweep.
- A crash after a paid submission must never cause an automatic duplicate request.
- Unreviewed empty output remains unresolved, including for map and form pages.
- A crash after installing Markdown but before updating SQLite must reuse the existing publication instead of overwriting it.

### Task 1. Freeze recovery targets and run Indra

**Files:** Add `source-selector/src/library_batch/ocr/{mod,store,indra}.rs` and `source-selector/tests/library_ocr_indra.rs`. Register commands in `source-selector/src/cli/library_batch.rs`.

- [ ] Add fixtures with a corrupt PDF, an excluded parser failure, multiple documents sharing a filename, and a scanned two-page candidate. Stub extraction and Indra. Assert that the first valid page is reused on resume, the second page is called again if interrupted, and modified PDF bytes cannot reuse prior results.
- [ ] Run `cargo test --test library_ocr_indra` from `source-selector` and confirm the missing behavior.
- [ ] Add `library-batch ocr prepare --state DB --recovery DIR [--workers N]`. Open the existing batch read-only. Snapshot only the exact OCR exceptions. Bind recovery state to the canonical library root, frozen batch identity and document path bytes. Fingerprint selected PDFs once when starting or resuming a document. Serialize writes to recovery SQLite.
- [ ] Extract only the requested physical page with Poppler to a temporary single-page PDF. Invoke `indra-ocr --mode ocr --keep-furniture --cores 2 --format json` with deadlines and bounded output. Require exactly one valid page result and map it back to the original page number. Default to two document workers. Persist each result as text, ambiguous empty, page failure, or retryable local failure.
- [ ] Run the focused suite and commit the Indra recovery milestone.

### Task 2. Report ambiguous pages and recover with Mistral

**Files:** Add `source-selector/src/library_batch/ocr/fallback.rs`, `source-selector/tests/library_ocr_fallback.rs`, and a page adapter in `lib/ocr_mistral_page.py`. Reuse the upload, OCR, and cleanup behavior in `converters/mistral_ocr.py`.

- [ ] Test an empty map page and a missing Indra executable with fake providers. Assert no automatic paid request for either. Test ruling an empty page as blank or missed text, duplicate approvals, interrupted paid requests and an exhausted page cap.
- [ ] Run `cargo test --test library_ocr_fallback` and confirm the missing behavior.
- [ ] Add `ocr status --recovery DIR` showing document and page counts, ambiguous pages and preview paths. Generate bounded local previews only for ambiguous empty pages. Add `ocr resolve --recovery DIR --document RELATIVE_PATH --page NUMBER --as blank|missed-text`. Reject rulings for stale or ineligible pages.
- [ ] Add `ocr fallback --recovery DIR --max-paid-pages N`. Select only confirmed page failures and pages explicitly identified as missed text. Validate local prerequisites before spending. Submit a single physical page per request. Durably record a paid intent before invoking the SDK, with a source fingerprint and original page number. Save the response before marking the attempt successful. A failed or interrupted attempt with an unknown provider outcome requires explicit reconciliation and is excluded from ordinary retries. Preserve raw response details locally.
- [ ] Run the focused suite with stub requests. Verify the cap counts attempts, including interrupted ones. Commit.

### Task 3. Publish verified Markdown and requeue classification

**Files:** Add `source-selector/src/library_batch/ocr/import.rs`, `source-selector/tests/library_ocr_import.rs`, and a narrow adapter around the publication methods in `source-selector/src/library_batch/scheduler.rs`. Reuse the escaping and source-link helpers used by `library_batch/markdown.rs`.

- [ ] Test mixed Indra/Mistral/blank pages, an unresolved page, existing unmanaged Markdown, a live coordinator, changed source bytes, and interruption after the Markdown rename. Assert byte-safe filename handling, correct page boundaries, no import of partial text, and exactly one classification job after recovery.
- [ ] Run `cargo test --test library_ocr_import` and confirm the missing behavior.
- [ ] Assemble local Markdown using the existing escaped page wrappers. Include page-level engine provenance and explicitly marked unresolved pages in partial output. Require full page accounting and at least one nonblank result for canonical publication.
- [ ] Add `ocr import --state DB --recovery DIR`. Acquire the coordinator lock. Match the source hash and expected exception in the current frozen batch. Reuse the adjacent publication transaction and resume journal. Advance to classification only after Markdown and the matching directory record are durable. Make rerunning import idempotent. Keep the state and outputs of other documents intact.
- [ ] Run OCR and existing library batch tests and commit.

### Task 4. Validate the operator workflow

**Files:** Update `docs/resumable-library-batch.md` with the commands and restart sequence.

- [ ] Exercise one full text-bearing PDF and a small set of forms and maps with local Indra in scratch. Interrupt a run and verify accepted pages are reused. Compare a small set of text and labels against the physical pages. Use a fake Mistral request to verify the fallback checkpoint and then test a genuine fallback page within an explicit one-page cap if the pilot finds one.
- [ ] Run the Rust source-selector suite and the focused adapter tests. Smoke-test import and classification with a scratch batch. Record page counts, recognized text, ambiguous empties, paid attempts, and partial/complete documents. Commit the verified guide.

## Implementation notes

The command tests share one fixture module in `source-selector/tests/library_ocr.rs`. The Indra subprocess reports zero-based page IDs for the one-page inputs. Its generic page error requires a retry decision or confirmation of missed text before Mistral. The Mistral adapter commits the raw response before remote upload cleanup. The coordinator replays an interrupted import only when the source hash, destination and Markdown hash match the selected OCR generation.
