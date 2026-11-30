# Preserving Markdown in 5etools Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish complete, source-preserving 5etools adventures/books from selected Markdown, using Clef followed automatically by Inkling for uncertain formatting.

**Architecture:** A new Rust CLI owns source bytes, decisions, assembly, conservation checks and publication. One persistent Python bridge supplies bounded model requests. Existing PDF extraction and legacy converter paths remain unchanged; the new engine never asks models to regenerate prose.

**Tech Stack:** Rust (repository toolchain), serde/serde_json, sha2, focused parsing helpers; Python standard-library HTTP/concurrency and pytest; local Node/5etools renderer. Prefer existing dependency versions where applicable; no PDF/ML dependencies.

**Spec:** `pdf-translators/docs/superpowers/specs/2026-11-24-preserving-markdown-5etools-design.md` (approved).

## Global Constraints

- Rust engine plus Python bridge; automatic Clef → Inkling → visible ordinary-GM fallback.
- No uncertain formatting blocks publication. Source loss, invalid output or an executed failing renderer prevents replacement.
- UTF-8 byte coordinates, exact decoded-page reconstruction including separators; preserve raw Markdown and explicit reversible marker records.
- Models return decisions over supplied IDs/ranges, never replacement prose. No JSON salvage accepted as a formatting plan.
- Initial inputs are explicitly selected 5e Markdown. No mechanical adaptation, PDF extraction, deduplication, server changes or campaign registration.
- New adjacent `<stem>.5etools.json` and `<stem>.5etools-report.json`; versioned `.rpg-5etools/` generation bundles. Historical outputs are untouched.
- Clef defaults to one concurrent request; Inkling to eight. Native Inkling always uses effort `none`, thinking-template false and `bad_words:["<|content_thinking|>"]`.
- One bounded Inkling attempt per unresolved group. Cache successes and fallback states; a failed improvement preserves the prior good generation.
- Renderer unavailable means publish with `renderer_not_run` after built-in checks. Executed renderer failure means correctness failure.
- Only generated/non-private text is committed. Live acceptance artifacts stay ignored; no full-library rollout is implied.

## Review Focus

- Identical repeated prose and multibyte/entity text: preserve occurrence identity and valid byte boundaries; tests in Task 1 and Task 5.
- Interleaved columns and hidden GM information: preserve extracted order and keep ambiguous audience outside scene boxes; tests in Task 3 and Task 4.
- Bridge crashes, stderr flooding and late/duplicate results: bound memory/work, reap children and resolve pending units to fallback; tests in Task 2.
- Renderer syntax/control-looking source and unknown layouts: preserve visible source via explicit reversible encoding or literal fallback, without accepting unowned output fields; tests in Task 4/5.
- Crash after JSON replacement but before sidecar publication: reconcile by generation/hash without discarding a valid output or adopting stale cache; tests in Task 6.

## Files and shared interfaces

Create `pdf-translators/markdown-to-5etools/` with a library and `rpg-markdown-5etools` binary. Keep source, planning, assembly and publication in separate modules. Use `src/{source,boundaries,decisions,protocol,bridge,router,assemble,verify,validation,cache,publish,run,cli}.rs`; split larger modules only along these responsibilities.

Create Python `lib/format_bridge.py` (JSONL host), `lib/format_providers.py` (Clef/Inkling HTTP envelopes) and corresponding `tests/test_format_bridge.py`, `tests/test_format_providers.py`. Reuse the existing validators; do not route through `claude_api.call_claude`.

Shared Rust types, established by the owning tasks:

- Task 1: `ByteRange { start: usize, end: usize }` (half-open); `SpanId(String)`; `SourceSlice { span_id: SpanId, range: ByteRange }`; `SourceDocument { identity: SourceIdentity, raw: Vec<u8>, pages: Vec<SourcePage>, spans: Vec<SourceSpan>, layout: InputLayout }`. Page IDs include empty physical pages. `SourceSpan` records `page_index: usize`, external page ID, byte range and content/separator/recognized-marker role. `inventory(raw: Vec<u8>, logical_id: &str) -> Result<SourceDocument>`; `refine(doc: &SourceDocument) -> CandidateInventory`.
- Task 2: protocol version 1 `BridgeRequest/BridgeResponse`, `Provider::{Clef,Inkling}`, `ProviderOptions`, `JobId`, `ModelOutcome`; transport payload is JSON, never trusted as an accepted plan. `Bridge::submit(BridgeRequest)` and `Bridge::poll()` yield correlated outcomes/events; `Bridge::close()` reaps the child. Types use strict deserialization for protocol envelopes.
- Task 3: `Form::{Body,Heading,Quote,ListItem,TableCandidate,Uncertain}`, `Audience::{Player,Gm,Mixed,NotApplicable}`, `Edge::{Same,New,Uncertain}`. `DecisionSet` contains decisions keyed by owned candidate IDs and eligible adjacent edges; heading level is optional and bounded. `ReliableTable` holds caption/header/row cell `SourceSlice` values, explicit delimiter slices and a provenance enum limited to explicit structural input; empty cells are explicit `None`. `AcceptedPlan` contains accepted unit/group decisions, validated reliable tables and explicit fallback reasons. `resolve(doc, candidates, bridge, store, limits) -> AcceptedPlan` is bounded and source-complete.
- Task 4: `assemble(doc, candidates, plan) -> Result<GenerationCandidate>`; contains typed adventure/book body, ownership records and diagnostics. `OwnershipRecord` maps decoded page bytes to an output path plus substring, or a recognized structural separator with reversible display policy. Generated navigation is explicitly metadata.
- Task 5: `verify(doc, candidate) -> Result<VerificationReport>`; `validate_output(candidate, ValidationConfig) -> Result<ValidationReport>` distinguishes renderer pass/unavailable/fail.
- Task 6: `ArtifactStore` addresses exact versioned inputs/jobs/accepted decisions/generations; `publish(candidate, verified, store, destination) -> Result<PublishReceipt>`; `recover(store, destination)` reconciles interrupted publication.
- Task 7: `convert(RunRequest, RunConfig) -> RunSummary` integrates these interfaces; batch mode processes explicit manifest records. CLI statuses: exit 0 for complete or complete_with_fallbacks; exit 1 for correctness/publication failures; exit 2 for invalid arguments/manifest syntax. Batch attempts all valid records and exits 1 if any document failed; invalid manifest syntax is detected before writes.

Paths below are relative to `pdf-translators/` unless explicitly repository-relative. Cache/schema/protocol versions start at 1 and appear in manifests. Bounds/configuration are implementation choices pinned here for reproducibility: 8 MiB maximum JSONL record, 64 KiB retained stderr, 32 queued provider jobs, Clef 120 s and Inkling 180 s request deadlines, one bridge restart per run. A bounded initial context builder uses at most 32 KiB source context with at most 12 owned candidates per job; keep owned text first, then containing section and nearest context. If a single owned region exceeds budget, refine at valid source boundaries or publish it plain; never truncate owned text and claim completion. These are recorded defaults, not model-capability or accuracy claims.

### Task 1: Source inventory and exact boundaries

**Files:** Create `markdown-to-5etools/{Cargo.toml,Cargo.lock,src/lib.rs,src/source.rs,src/boundaries.rs,tests/source.rs,tests/fixtures/}`; add its `/target/` ignore rule. No production CLI yet.

**Interfaces:** Produce Task 1 types above, `CandidateInventory` with candidate IDs, ordered slices, permissible cuts and context relationships. Decode only the known exporter wrapper once; preserve raw bytes. Unknown UTF-8 layouts become one literal source page with a diagnostic. Invalid UTF-8 is an input failure.

- [ ] Add generated fixtures/tests `export_inventory_round_trips_every_byte`, `empty_pages_survive`, `entities_and_repeated_multibyte_occurrences_are_distinct`, `fine_cuts_keep_all_separators`, `unknown_layout_is_literal_fallback`. Assertions include decoded reconstruction equality, raw digest identity and valid UTF-8 range boundaries. The heading/quote fixture splits `Cross the Bridge\nCold is the road!\n—Nim` without losing either newline. Representative assertions, using generated fixture helpers local to `tests/source.rs`:

```rust
assert_eq!(doc.pages.len(), 2); // generated fixture includes one empty page
assert_eq!(doc.raw, original_bytes);
assert!(doc.spans.iter().all(|s| doc.pages[s.page_index].text.is_char_boundary(s.range.start)));
```
`SourceSpan.page_index: usize` is the internal page-vector index; retain the external physical page ID separately.
- [ ] Run `cargo test --manifest-path markdown-to-5etools/Cargo.toml --test source`; expected RED before implementation (missing crate/types/functions).
- [ ] Implement inventory/refinement, stable occurrence IDs tied to raw identity/inventory version, and explicit gapless content/layout partitions. Keep coordinates in decoded page UTF-8 bytes; do not reuse Python character offsets. Recognize exporter provenance conservatively; preserve source before a title and all empty pages.
- [ ] Run the source tests; expected PASS. Run `cargo fmt --check --manifest-path markdown-to-5etools/Cargo.toml`; expected clean. Commit `feat: inventory Markdown with exact source ownership`.

### Task 2: Persistent Python bridge and bounded Rust transport

**Files:** Create `lib/format_bridge.py`, `lib/format_providers.py`, `tests/test_format_bridge.py`, `tests/test_format_providers.py`, Rust `src/protocol.rs`, `src/bridge.rs`, `tests/bridge.rs`.

**Interfaces:** Implement Task 2 contracts. Request fields: protocol, job ID, provider/options, schema version, source identity, owned candidate IDs, allowed operations, and context. Response fields: protocol/job/provider/model, outcome, native finish reason (or unknown), parsed payload, usage, elapsed time and raw artifact reference. Python handles HTTP only; Rust accepts decisions later. Store raw attempts in an explicitly supplied run-artifact directory.

- [ ] Add fake local HTTP and fake-child tests. Assert Clef choice scores survive; Inkling sends all three no-thinking controls, explicit budget and structured schema; `stop`, `length`, malformed-at-stop and missing payload remain distinct. No provider error becomes `[]` success. Assert the captured native payload in Python:

```python
assert payload["reasoning_effort"] == "none"
assert payload["chat_template_kwargs"]["enable_thinking"] is False
assert payload["bad_words"] == ["<|content_thinking|>"]
assert response["native_finish_reason"] == "length"
```
These assertions belong to the Inkling request-options and length-stop tests respectively. Assert version/ID mismatch and oversize lines reject, stderr flood stays bounded, late duplicate results cannot overwrite outcomes, child failure resolves pending jobs, and close/timeout reaps the process.
- [ ] Run `(cd . && pytest -q tests/test_format_bridge.py tests/test_format_providers.py)` and `cargo test --manifest-path markdown-to-5etools/Cargo.toml --test bridge`; expected RED for missing modules/transport.
- [ ] Implement Python stdlib HTTP adapters and a bounded executor with one Clef/eight Inkling slots, no hidden retries. Reuse the inspected request envelopes, not permissive legacy completion helpers. Rust owns bounded job queues, correlation, deadlines, stdout/stderr drains and one-restart policy. A complete provider envelope with missing decisions is evidence for Task 3, not repaired text. Incomplete JSON has no accepted payload.
- [ ] Run both suites; expected PASS with fake endpoints only and no inference. Confirm bridge import does not load fitz/torch/marker. Commit `feat: add bounded Clef and Inkling decision bridge`.

### Task 3: Formatting plans and automatic escalation

**Files:** Create `src/decisions.rs`, `src/router.rs`, `tests/routing.rs`; extend boundary candidates only where required. Define `DecisionStore` with `load_accepted(job_digest)`, `record_attempt(job_digest, outcome)` and `save_resolution(job_digest, resolution)` methods, with an in-memory fake until Task 6. `resolve` consumes `&mut dyn DecisionStore`; Task 6 supplies the persistent implementation.

**Interfaces:** Implement Task 3 enums, `AcceptedPlan`, reason codes and `resolve`. Models choose only supplied IDs/cuts. Preserve immutable context versus owned IDs. Unknown fields/prose, invalid cuts, duplicate/missing owned occurrences and impossible group edges cannot become accepted plans.

- [ ] Write tests named `mixed_clef_result_escalates_once`, `invalid_inkling_plan_falls_back_without_losing_ids`, `missing_results_preserve_accepted_siblings`, `conflicting_gm_and_player_evidence_remains_gm`, `context_ids_are_never_owned`, `no_recursive_retry`, `long_owned_text_is_refined_or_literal`. Assert each candidate ends accepted or fallback exactly once; only unresolved groups call Inkling; no confidence threshold is inferred from scores. Use fake bridge sequences and a call counter. In the generated mixed-choice scenario, assert:

```rust
assert_eq!(calls.iter().filter(|j| j.provider == Provider::Inkling).count(), 1);
assert!(!calls.iter().any(|j| j.provider == Provider::Inkling && j.owned_ids.contains(&accepted_sibling)));
```
The in-memory fake records the exact `BridgeRequest`s submitted by `resolve`.
- [ ] Run `cargo test --manifest-path markdown-to-5etools/Cargo.toml --test routing`; expected RED before router exists.
- [ ] Implement independent form/audience/edge questions, deterministic constraint checks, full-versus-neighbor context selection within recorded bounds, automatic Clef→Inkling routing and plain-GM fallbacks. Reviewed rules override models. Distinguish provider failures, explicit uncertainty and invalid structure in diagnostics. Inkling receives one bounded attempt for each unresolved group; process restart must not grant a second inference attempt to a completed/unknown-outcome request silently.
- [ ] Run routing/source/bridge tests; expected PASS. Commit `feat: resolve formatting with automatic Inkling escalation`.

### Task 4: Source-copy assembler and semantic navigation

**Files:** Create `src/assemble.rs`, `tests/assembly.rs`, generated quote/scene/list/interleaving/navigation fixtures. Add typed output structures locally rather than translating through the permissive Python entry parser.

**Interfaces:** Implement `GenerationCandidate`/`OwnershipRecord` and `assemble`. Output paths support multiple ordered substrings per leaf and structural separator ownership. Tables consume the `ReliableTable` records in `AcceptedPlan`, carrying exact ordered cell/header/caption source slices; unknown table candidates remain literal. The initial exporter inventory produces no reliable table from visual alignment alone. Exercise a generated explicit-table record through the assembly API; generic Markdown table parsing stays outside this release.

- [ ] Add tests `quote_keeps_one_literal_dash`, `adjacent_scene_is_one_box_with_gm_outside`, `four_items_from_three_spans`, `interleaved_bullets_never_reorder_prose`, `preface_and_duplicate_headings_keep_owners`, `reliable_table_cells_are_owned_and_ambiguous_table_is_plain`, `literal_renderer_control_text_remains_visible`. Assert quote `skipMarks:true`, one inset with the intended ranges, exact item count/order, preserved preface, TOC/body correspondence and explicit marker records. Include both adventure and book envelopes. For the quote-only generated fixture, serialize the candidate and assert:

```rust
assert_eq!(value["adventureData"][0]["data"][0]["entries"][0]["type"], "quote");
assert_eq!(value["adventureData"][0]["data"][0]["entries"][0]["skipMarks"], true);
```
The list and scene fixtures assert exactly four items and one inset respectively.
- [ ] Run `cargo test --manifest-path markdown-to-5etools/Cargo.toml --test assembly`; expected RED before assembly.
- [ ] Implement source copying, conservative adjacent grouping, literal quote attribution, reversible standard-bullet display and heading hierarchy. If literal renderer-control syntax needs escaping, represent it as a documented reversible display encoding in ownership records, with an exact inverse tested by Task 5; never silently alter source words. This is a representation detail, not model-generated markup or an editorial rewrite. Preserve every uncertain span as ordinary GM text. Keep unresolved/interleaved regions in physical-page fallback containers; do not promote a heading through unrelated source flow.
- [ ] Run assembly and upstream tests; expected PASS. Commit `feat: assemble preserved 5etools text and grouped formatting`.

### Task 5: Conservation and real-render validation gates

**Files:** Create `src/verify.rs`, `src/validation.rs`, `tests/verification.rs`, `tests/rendering.rs`; reuse existing Python validator/probe entry points without changing their legacy behavior. Add a small report adapter only if needed to distinguish Node probe unavailable from pass.

**Interfaces:** Implement `VerificationReport`, `ValidationReport`, configs and Task 5 functions. Audit all allowed text-bearing fields (names/entries/items/quote attribution/table cells/captions), exact decoded reconstruction (including the inverse of any explicit literal-display encoding), valid ranges, source occurrence order and output coverage. Navigation metadata must be explicitly derived from owned headings. Renderer configuration recognizes `~/src/5e-tools-kostadis`, `~/src/5etools-src` and existing legacy candidate paths, with explicit override first.

- [ ] Add mutation tests for a removed separator, changed digit, duplicated identical passage, overlap, swapped ranges, omitted quote attribution, unmapped output field and a string slice inside a multibyte character. Each must fail; unchanged output must reconstruct all source pages byte-for-byte:

```rust
assert!(verify(&source, &unchanged).is_ok());
assert!(verify(&source, &removed_separator).is_err());
assert!(verify(&source, &changed_digit).is_err());
assert!(verify(&source, &duplicate_occurrence).is_err());
``` Add validator exit/parse-failure tests and distinct renderer pass/unavailable/fail cases.
- [ ] Add real-fork fixture tests that retain rendered HTML. Assert one quote with one original dash/no added quotes, one scene box, GM material outside, four list items, heading links and correct duplicate occurrences. Skip only these integration tests if the fork is absent; ordinary correctness tests must always run. Render a marker preview for visual acceptance.
- [ ] Run `cargo test --manifest-path markdown-to-5etools/Cargo.toml --test verification --test rendering`; expected RED for missing verification implementation, not an accidental all-skipped pass.
- [ ] Implement the gates and record fork root/revision. Built-in validation is mandatory; unknown output fields and executed renderer failures are errors. Renderer unavailability is an explicit report state compatible with publication. Capture HTML, not only absence of exceptions.
- [ ] Run all Rust tests and existing validator tests; expected PASS with integration skip reasons reported when applicable. Commit `feat: verify source conservation and rendered structure`.

### Task 6: Exact cache, improvement and recoverable publication

**Files:** Create `src/cache.rs`, `src/publish.rs`, `tests/cache_publish.rs`. Extend the router's store implementation from Task 3, retaining its interface.

**Interfaces:** Implement `ArtifactStore`, publication/recovery contracts and generation IDs/hashes. Keep raw attempts, accepted decisions and unresolved status separate. Reuse only an exact digest of source, prompt/context, schema/acceptance versions, effective model identity/endpoint/settings. Logical output ID can remain stable across source versions; cache input identity cannot.

- [ ] Add tests `changed_context_or_model_cannot_reuse_decision`, `unbound_legacy_result_is_not_success`, `improve_retries_only_fallbacks`, `failed_generation_preserves_good_output`, `recover_after_output_before_report`, `stale_report_hash_is_rejected`, `interrupted_stage_is_never_published`. Inject crashes at each publication boundary and assert journal-driven reconciliation. Use temp directories and a fake bridge, never mounted/private inputs. On the injected failing publication path:

```rust
assert!(publish(&candidate, &verified, &store, &destination).is_err());
assert_eq!(std::fs::read(&destination)?, known_good_bytes);
```
The failure injection belongs to the temp filesystem/store test fixture, not a production CLI flag.
- [ ] Run `cargo test --manifest-path markdown-to-5etools/Cargo.toml --test cache_publish`; expected RED before persistence exists.
- [ ] Implement immutable generation bundles and ready journal, verified same-filesystem staged JSON replacement, matching-generation report/map publication and recovery. Never claim multi-file rename atomicity. Preserve old outputs on failure; retain fallback states and artifacts for later improvement. A bridge crash or unknown request outcome is recorded, not silently treated as an unsubmitted request.
- [ ] Run persistence plus routing/verification suites; expected PASS. Commit `feat: cache decisions and publish verified generations safely`.

### Task 7: Explicit-input CLI and batch integration

**Files:** Create `src/run.rs`, `src/cli.rs`, `src/main.rs`, `tests/cli.rs`; integrate the crate interfaces. Create `markdown-to-5etools/README.md` and update relevant new-path sections of `pdf-translators/README.md` and `CLAUDE.md`.

**Interfaces:** `convert(RunRequest, RunConfig) -> RunSummary`; CLI `rpg-markdown-5etools convert FILE --type adventure|book [--title ... --id ... --output-dir ... --improve]` and `batch --manifest FILE [--output-dir ... --improve]`. Manifest is JSONL with `markdown`, `type`, optional `title` and `id`; paths relative to manifest location. `--no-models` supplies explicit complete plain-text fallback for offline conversion. Default project bridge/validator paths resolve from the checkout crate root, with overrides documented; no global install is required.

- [ ] Add subprocess tests for no-model publication, complete versus complete_with_fallbacks exit 0, source/validation failure exit 1, argument/manifest syntax exit 2, manifest-relative paths, preservation of legacy `<stem>.json`, unavailable-model fallback, recovery and improvement. Assert batch continues after one document failure, records every selected input, and does not discover or convert unlisted files. Representative subprocess assertions:

```rust
assert_eq!(fallback_run.status.code(), Some(0));
assert_eq!(failed_batch.status.code(), Some(1));
assert_eq!(invalid_manifest.status.code(), Some(2));
assert!(!unlisted_output.exists());
```
- [ ] Run `cargo test --manifest-path markdown-to-5etools/Cargo.toml --test cli`; expected RED before CLI integration.
- [ ] Integrate one persistent bridge per run, bounded document/job work, report/progress counts and per-input results. Keep orchestration in Rust; avoid retaining copied whole documents per job. Add the approved adjacent names and explicit source/type overrides. Document local runtime configuration, no-thinking controls, outcome meanings and the fact that old `--from-markdown` is not yet redirected.
- [ ] Run all Rust and focused bridge/validator tests; expected PASS. Commit `feat: expose preserving Markdown conversion CLI`.

### Task 8: Bounded acceptance and delivery

**Files:** Add a sanitized `docs/preserving-markdown-5etools-acceptance.md` and any minimal reproducible fixture runner needed; private live inputs/results stay in `source-selection-data/`. Update build/run docs with measured limitations, not a global accuracy claim.

**Interfaces:** Consumes the completed CLI, reports and real-render fixtures. No new runtime features.

- [ ] Run the full new Rust suite, release build, format check and clippy. Run `pytest -q tests` from `pdf-translators/`; current worktree baseline is 466 passed/28 skipped without optional built binaries. Investigate new failures; distinguish expected optional integration skips from executed gates.
- [ ] Replay generated analogues of all known failures offline: valid empty model output over substantive input; short natural stop with missing content; malformed JSON plus extra brace; mixed quote/heading; GM continuation; interleaving; repeated text and private-use bullets. Expect complete source-preserving fallback or the intended checked formatting, never a dropped passage.
- [ ] Run the approved local Clef→Inkling route on the original short pilot and one different, short, clearly 5e Markdown document. Use an explicit output directory in ignored worktree scratch; no original library writes or server changes. Record exact settings, native stop reasons/usage, escalation/fallback counts, source conservation, rendered HTML and a small reviewed formatting sample. Demonstrate a forced provider failure still publishes complete text. This measures a bounded sample, not all-library accuracy or throughput.
- [ ] Complete one fresh whole-branch review under the selected execution skill, address important findings with reproductions and verify relevant suites. Ensure only intended production code/generated fixtures/docs are tracked. Commit acceptance evidence and docs; no push, merge, rollout or legacy migration without the corresponding user request.

## Plan self-review

Source/identity/whitespace and unknown layout map to Task 1; bridge/provider memory bounds to Task 2; escalation, uncertainty and bounded recovery to Task 3; quote/list/read-aloud/table/navigation to Task 4; exact ownership and actual render checks to Task 5; cache/improvement/generation recovery to Task 6; explicit selection and usable batch publication to Task 7; reviewed live evidence to Task 8. The five Review Focus conditions have explicit tests above. Interfaces keep `SourceDocument`, `CandidateInventory`, `AcceptedPlan`, `GenerationCandidate` and `ArtifactStore` consistent across tasks. No requirement relies on copying private prototype code/text into tracked fixtures or on silently fixing legacy paths.

## Post-rebase revalidation

Rebased the two design/plan commits onto `origin/main` at `2b8fe91` without conflicts. The nine upstream commits since `721c885` affect campaign skills and the separate Markdown editor. `git diff 721c885..2b8fe91 -- pdf-translators` is empty; the converter, source exporter, validators and planned integration points have not changed. The new production crate/bridge do not yet exist, so there is no competing implementation to reconcile.

Verification performed after rebase:

- From `pdf-translators`, `PYTHONDONTWRITEBYTECODE=1 pytest -q -p no:cacheprovider tests`: **466 passed, 28 skipped**, matching the prior worktree baseline.
- Replayed the saved deterministic pilot's ownership checker without modifying its artifacts: all **21,532 decoded source characters**, including structural whitespace/marker records, reconstruct exactly. This is a Python character-coordinate prototype; Task 1 still must implement the specified UTF-8 byte-coordinate production contract.
- Ran the actual local `5e-tools-kostadis` renderer on the saved pilot JSON: empty error list (executed pass). Fork HEAD remains `77153df`.
- Live Clef model discovery exposes `clef` and the separate `clef-card-tuned` model. A tiny synthetic stock-`clef` fixed-choice request returned the expected score envelope; no trained-head substitution is required.
- Live Inkling model discovery exposes `inkling-2-mini`, context 411,520. One tiny synthetic structured-schema request using all three specified no-thinking controls returned the expected JSON, native `stop`, and **zero reasoning tokens**.
- The latest local DGX setup notes still specify Inkling eight concurrent requests and the stock Clef decision interface. This revalidation is a compatibility smoke check, not a fresh eight-request throughput/load benchmark.
- Installed toolchains are Rust 1.98.1, Python 3.14.4 and Node 24.18.0; existing Python tests and real renderer pass under them.

**Assessment: plan remains a go without scope or architecture changes.** Endpoint capabilities and concurrency should still be discovered/recorded again during bounded live acceptance, as already required by Task 8. No implementation, service restart, library conversion or rollout was performed. Existing untracked `.superpowers/` scratch was preserved.
