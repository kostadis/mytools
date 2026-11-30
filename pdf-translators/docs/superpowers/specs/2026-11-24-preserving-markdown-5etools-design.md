# Preserving Markdown in 5etools adventures and books

Status: approved by the user after the fresh builder check (nothing important left). Implementation plan is prepared separately for review before execution.

## Intent and settled decisions

Markdown remains the authoritative searchable library representation. Produce useful 5etools adventure/book JSON from selected 5e Markdown without requiring a model to reproduce its prose. Preserve content first; improve formatting incrementally.

The user chose a Rust engine with a Python model bridge, automatic escalation from Clef to Inkling, and publication despite uncertain formatting. Unresolved formatting becomes ordinary GM prose with a report entry. Missing source content or invalid output remains a correctness failure, not formatting uncertainty.

Initial rollout covers explicitly selected 5e documents, consistent with the original library goal. Non-5e material retains its existing Markdown. This tool does not adapt rules between editions or systems.

## Evidence and approaches

Earlier model-rewriting pilots omitted substantive text despite passing 5etools rendering. The source-copying prototype retained all 97 initial passages; refinement produced 114 spans with better role separation. Deterministic replay demonstrated a literal attributed quote, one grouped scene box, separate GM instructions and a four-item list. The refined prototype initially left 17 whitespace separators unowned. The subsequent ownership ledger reconstructed all 21,532 decoded page-body characters, including whitespace, and explicitly recorded four private-use bullet display substitutions.

Considered approaches:

1. Extend the existing Python rewriting converter with stricter parsing and content audits. Smaller migration, but model transcription remains an omission/substitution risk and source auditing becomes complex.
2. **Rust owns text and assembly; Python supplies model decisions. Selected.** Reuses existing transports and keeps the preservation invariant in one engine. Requires a versioned bridge protocol.
3. Standalone Rust implementation of engine and model transports. Simpler eventual runtime, but duplicates transport work before the new behavior has production evidence.

Pilot artifacts are private, ignored data under `pdf-translators/source-selection-data/`. The implementation must use generated/public-safe regression fixtures rather than commit purchased source text.

## Scope and boundaries

Deliver an explicit-input CLI and manifest batch mode, versioned source/decision artifacts, Clef→Inkling routing, source-copy assembly, semantic navigation where supported, fallback reporting, local 5etools validation and resumability. Keep original PDFs, Markdown and legacy conversion artifacts intact.

Do not redesign library duplicate/version selection, extract PDFs again, repair PDF column order, automatically register campaign sources, change serving configurations, introduce OCR/editorial rewrites, or generate new mechanics. Do not activate a background library rollout as part of implementation.

The known library export is required input: provenance frontmatter, source PDF pointer, physical page headings and HTML-escaped text within preformatted blocks. Retain raw Markdown bytes. If an input is not this export, preserve the whole UTF-8 document as plain text with an `unrecognized-input-layout` report rather than guessing which content can be removed. Rich generic Markdown parsing is a later extension; initial reliable table tests may use an explicitly supplied structural table fixture.

## Components

Proposed locations (builder may refine module names):

- `pdf-translators/markdown-to-5etools/`: Rust crate and `rpg-markdown-5etools` CLI. Owns input identity, ranges, boundaries, jobs, caches, assembly, checks and publication.
- `pdf-translators/lib/format_bridge.py`: persistent Python JSONL process with Clef and Inkling adapters. Owns HTTP transport only; no PDF/ML engine imports, source rewriting or publication.
- Existing `lib/validate_adventure.py` and `lib/check_5etools_load.py`: compatibility validation invoked against staged output. No dependency on permissive `_parse_claude_response`/`_recover_partial_json`.
- Current PDF/v2 and historical cache paths continue working. The new path is initially a separate CLI; wiring the existing `--from-markdown` command to it is a later explicit migration after acceptance.

The engine and bridge both record protocol/schema versions. One bridge serves a run/batch; avoid a Python interpreter per span. Rust limits simultaneous documents, request sizes and queued jobs. The bridge limits in-flight work by provider. Start with Clef 1 and Inkling 8, configurable and recorded; these reflect the inspected local services, not a permanent capability assumption. The bridge uses standard-library HTTP/concurrency where practical rather than importing the whole converter.

## Source identity and exact ownership

Hash raw Markdown once per input version. Build a stable logical source ID from an explicit `--id`, otherwise existing work ID, otherwise a deterministic logical-path digest. Cache identity additionally includes the raw content hash and engine/normalization/schema versions. Never hash original PDFs in this pipeline.

Rust uses validated UTF-8 byte offsets consistently. Keep raw Markdown bytes and known-wrapper provenance. For decoded page text, record its full byte interval and a gapless partition into content and layout separators. Preserve raw wrapper/escape information so the original Markdown remains recoverable; the copied body is the decoded native text, not a claim about original PDF fidelity.

Candidate spans and source occurrences have distinct stable IDs, even for identical repeated strings. Fine spans retain parent and page coordinates. Boundary refinement may split existing ranges; it cannot discard source characters. Sentence boundaries are candidate cuts, not mandatory display paragraphs. Initial grouping stops at page boundaries; cross-page continuation remains plain unless a later explicitly validated continuation feature is added.

The output map records source range, JSON path and output substring range. When literal renderer-control text requires display escaping, record a reversible encoding operation and verify its exact inverse; this is not permission to rewrite source words. Several ordered source ranges may share one output string; a source span may be partitioned across valid fields. Every emitted body text field must be audited. TOC labels are derived references to heading owners and do not count as second body occurrences. Unknown body fields fail validation.

Every decoded page must reconstruct exactly from output substrings plus explicit structural records. Structural records may own whitespace and recognized layout markers only, never arbitrary prose. Record the role and display policy for each such character. The default bullet policy converts recognized line-leading bullet markers into renderer list structure, retains original characters/spaces in the ledger, and uses standard visible renderer bullets. No silent punctuation, spelling, dehyphenation or numeric changes. Renderer-added quote punctuation is disabled for literal quotes.

These byte/range invariants prove retention and order relative to the Markdown. They do not prove classification accuracy or repair defects in upstream extraction.

## Boundaries, classifications and routing

Rust proposes boundaries using known export structure, explicit bullet/attribution lines, short title candidates and sentence/paragraph transitions. Preserve mixed or uncertain spans as candidates; do not promote a whole multi-role block simply because its first line resembles a heading.

Use separate judgments:

- **Form:** body, heading, quotation/epigraph, list item, reliable-table candidate, mixed/uncertain.
- **Audience:** player-facing, GM-only, mixed/uncertain, not applicable.
- **Relationship:** eligible adjacent spans belong to the same scene/list/quote, start a new group, or are uncertain. Heading rank is asked only where needed.

Clef receives fixed choices and sufficient neighboring context with immutable IDs. Request only the decisions needed for a candidate. Small documents can share full-document context; large ones use bounded containing-section and neighboring-span context. Owned IDs are explicit, context is read-only, and Rust owns output order.

Escalate automatically to **Inkling** for missing/failed Clef responses, explicit mixed/uncertain choices, incompatible form/audience/edge decisions, mixed-role boundary candidates needing refinement, or decisions that violate deterministic structural constraints. Record a reason code. Do not invent confidence percentages: scores are uncalibrated. Store score distributions for evaluation; score-based thresholds require later calibration and are not a first-release prerequisite.

Inkling may choose among supplied candidate ranges, forms, audiences, adjacent groups and heading levels. It may request further cuts only at supplied valid boundaries; it returns IDs/decisions, not replacement prose or arbitrary new headings. Validate its output schema and all ranges/ownership independently. Do not use salvaged JSON as an accepted plan. A valid empty plan for a substantive job is an unresolved result.

Use native Inkling controls on every request: `reasoning_effort: none`, `chat_template_kwargs.enable_thinking: false`, and `bad_words: ["<|content_thinking|>"]`. Use structured output where supported, explicit output budgets sized for the requested decisions, and capture exact effective request options, native finish reasons and usage. A length stop is distinct from malformed-at-natural-stop or transport failure.

Permit one bounded Inkling attempt per unresolved decision group; no recursive split/retry loop. Exhausted/invalid attempts and unavailable models yield a complete plain-text fallback. Adjacent unresolved regions can share one bounded review job. Reviewed rules take precedence over models. Ambiguous audience or contradictory GM/player evidence remains GM prose; it must not be promoted to read-aloud just to avoid a fallback. Model formatting mistakes can remain possible; the report and reviewed fixtures measure them separately from conservation.

## Python bridge contract

JSONL request: protocol, request ID, provider, exact model/settings, job/schema version, source identity, owned candidate IDs/ranges, allowed operations and context. Both processes enforce bounded record sizes and reject unsolicited/duplicate IDs. Treat context text as data, not instructions.

JSONL response: matching request ID, provider/model identity, outcome (`complete`, `incomplete`, `error`), raw provider finish reason or explicit unknown, parsed decision payload, usage, elapsed time and raw-response artifact reference. Diagnostics go to stderr; stdout contains only protocol records. Responses may arrive out of order.

The bridge translates provider envelopes without repairing model decisions or inventing completion status. A successful HTTP response does not imply a complete plan. Rust makes acceptance decisions. HTTP retries, if any, must fit the same bounded attempt budget and be visible; no hidden unbounded transport retry loop. Process failure or timeout resolves pending work to fallback and can restart a bridge once for remaining queued work. Expose per-provider timeouts/concurrency in config and record their values; choose ordinary bounded defaults during implementation.

## Assembly rules

**Plain fallback:** publish original text as visible ordinary GM prose, retain page/range references in the sidecar, and report why formatting was unresolved. Preserve ambiguous extraction order. Do not move text to repair columns.

**Quotes:** use `quote` with `skipMarks: true`. Copy the quote body and literal attribution into separate entries, owning the intervening separator explicitly. Do not pass an existing leading dash to `by` when the renderer would prepend another. Attribution can have a semantic role in the sidecar without changing its display text.

**Read-aloud:** merge only accepted adjacent player-facing ranges in the same established scene and page. Copy a full contiguous source interval, including original internal separators, rather than joining trimmed strings with invented spaces. Preserve established paragraph breaks as multiple entries within one inset. Stop before a GM procedure, hidden information, conflicting decision, unrelated material or unverified boundary. Speaker changes inside a continuous scene need not create new boxes.

**Lists:** group adjacent accepted items under one list. Detect multiple explicit bullet-led items inside a span; retain wrapped lines with their owner. Never group across intervening narrative. Render known native bullet glyphs via the recorded marker policy; ambiguous markers stay plain and are reported.

**Tables:** reconstruct only when explicit structural input or separately verified layout establishes ordered rows/cells and headers. Account for every cell, caption, delimiter and empty position. Preformatted columns are insufficient evidence. Otherwise publish complete plain text; never infer missing values.

**Navigation:** build the body tree and `contents` together from confirmed source heading occurrences. Promote major headings to sections, nest lesser headings, and preserve any preface before them. Keep starting physical page metadata and full per-page ownership. Duplicate titles retain occurrence identity. Ambiguous/interleaved runs keep a named fallback container based on physical pages. Never drop a title wrapper's prose. Heading text comes from source ranges; generated navigation wrappers are explicitly metadata. Initial page-2 Melton boundary remains conservative because unrelated extraction columns interleave there; the reviewed Temple heading is a semantic-section acceptance case.

## Output, cache and publication

CLI accepts a Markdown path or a manifest of explicitly selected Markdown paths, `--type adventure|book`, optional title/source overrides and output directory. It does not decide RPG edition by guessing. Initial title default is the input basename unless explicitly overridden; this avoids treating an anthology folder title as each contained adventure title.

My proposed adjacent naming is `<stem>.5etools.json` and `<stem>.5etools-report.json`, plus a versioned generation/source-map bundle under a local `.rpg-5etools/` cache. These are new names; never silently overwrite `<stem>.json` legacy outputs. Source discovery can consume existing selected-current-PDF/Markdown records through explicit manifests rather than rerun deduplication. First delivery does not automatically scan/convert the entire mounted library.

Persist immutable input/range inventories, exact request digests and raw attempts independently from accepted decisions. Bind provider endpoint/model identity, available revision, settings, prompt/context, schema, source and acceptance versions. Known matching accepted siblings are reused; legacy unbound or positional responses are not successes. Cache unresolved decisions too with a resumable status. `--improve` retries only fallback/review regions, with their context, and never treats a stale source map as current. Changed input gets a new version and conservative cache invalidation; no cross-version reuse is required initially.

Stage a generation bundle containing output, ownership map and report. Verify before replacing the public JSON atomically on the same filesystem. Keep the existing valid output on any source/assembly/serialization/required-validation failure. Persist a ready-generation journal before replacement. Report/map pointers include generation ID and output hash; readers must reject stale mismatched sidecars. A crash between JSON replacement and report publication is reconciled from the immutable ready bundle, not by claiming a multi-file rename is atomic.

Statuses distinguish `complete`, `complete_with_fallbacks` and correctness/publish failure. Both complete statuses are successful usable output; expose fallback counts and reasons, not a blocking manual-review queue. A stale older destination is explicitly reported when a new run fails. An improvement run that fails cannot destroy the previous valid generation.

## Validation and reference tools

Before publication: reconstruct decoded source pages exactly; verify range order/coverage and every output body field; validate adventure/book envelope, types, tags, IDs and TOC correspondence; render with the actual local fork when available; and require no renderer error. Treat an unavailable renderer distinctly: perform built-in checks, publish with `renderer_not_run` in the report, never label it a renderer pass. A renderer that executes and fails is a correctness failure. This availability default is my design choice, since formatting/model uncertainty must not become an installation dependency that blocks useful conversion.

Resolve a configured fork root and correctly recognize this machine's `/home/kostadis/src/5e-tools-kostadis`. Keep renderer root/revision in results. Integration fixtures must exercise the real renderer and HTML assertions; absence of exceptions alone does not establish formatting or content fidelity.

The existing campaign MCP supports reference lookup, including content that may be flattened/truncated, and a note writer. It has no candidate validation operation. Do not launch it or mutate campaign notes/refs in conversion. Use local authoritative format/schema examples and direct validation. Entity-tag enrichment via a read-only MCP allowlist is deferred; natural names remain intact in this release. No model-generated references are necessary for valid adventure/book text.

## Acceptance

- Known exporter, empty pages, duplicate identical passages, UTF-8 byte boundaries, HTML entities, raw wrappers and exact whitespace/marker reconstruction. Unknown layout publishes a clearly reported literal fallback.
- Preserve all Temple pilot content and known numbers, including page-4 continuation, page-6 treasure and page-9 unmasking. Purchased text stays local; commit generated analogues with the same failure shapes.
- Literal attributed quote with one dash and no added quote marks; one scene inset with surprise/stat-block/backstory outside it; one four-item list; no grouping across interleaved page-2 narrative. Verify rendered HTML plus a marker visual check.
- Semantic section/preface preservation, duplicate header targets and correct adventure/book TOC links. Reliable explicit table cells versus ambiguous table-like fallback.
- Clef mixed/failed/conflicting results escalate to Inkling; invalid, incomplete and timed-out Inkling yields usable complete fallback. Verify zero configured thinking, no source prose in decision results, bounded attempts and recorded options/stop reasons.
- Remove a separator or word, repeat an identical occurrence, change a number, swap ranges, add an unmapped field and duplicate an owned ID: the relevant ownership/plan checks must reject the mutation.
- Bridge version mismatch, stderr saturation, interleaved result IDs, malformed-at-stop, real length stop, provider error, process termination and queued-request limits.
- Exact cache reuse and invalidation; interruption/recovery during a generation publish; report hash mismatch; improvement failure preserving a known-good generation. Model unavailability must not omit source or turn ordinary fallbacks into failures.
- Offline suites and real-renderer fixtures, followed by a bounded second-document live pilot with reviewed formatting decisions before any full-library rollout.

## Remaining builder choices and approval

Rust module decomposition, concrete JSON schema representation, ordinary bounded HTTP/record/time defaults and logging layout are implementation choices within these contracts. Avoid bulk memory copies and unbounded work queues. Provider scores are diagnostics, not a calibrated accuracy claim.

My calls for review: separate CLI first; explicit 5e input selection; adjacent output names and versioned cache; recorded standard-bullet display policy; no automatic entity-tag enrichment; and publish-with-report when the real renderer is unavailable but built-in correctness checks pass. No uncertain formatting blocks publication.

After design approval, write an implementation plan with regression-first correctness gates. Do not start production implementation from this draft.
