# Resumable library publication implementation plan

> **For agentic workers:** Use superpowers:executing-plans or superpowers:subagent-driven-development task by task. Track steps with the checkboxes.

**Goal:** Publish searchable Markdown for every PDF in a frozen library, then publish verified 5etools output for eligible works. Resume with any positive document worker count.

**Architecture:** Add a library-batch subcommand to the Rust source-selector crate. A single coordinator owns durable local state and publishes worker results. Reuse existing source-adjacent Markdown machinery and integrate the separately planned production preservation engine for 5etools.

**Tech stack:** Rust 2024, clap, rusqlite, local SQLite, Poppler, shared Python model bridge.

**Spec:** [Approved batch design](../specs/2026-11-30-resumable-library-batch-design.md). [Production preservation engine dependency](2026-11-24-preserving-markdown-5etools.md).

## Global constraints

- Enumerate once per batch. Preserve relative path identities including non-UTF-8 paths. Assume PDFs stay fixed until completion.
- Default to four document workers. Pool size belongs to the invocation. Use shared Clef concurrency 1 and Inkling concurrency 8 across all documents.
- Checkpoint each stage and accepted response. Keep SQLite on local storage. Only published artifacts and same-filesystem staging need the share.
- Preserve existing good output. Uncertain semantics may reach a terminal fallback. Infrastructure outages must remain pending.
- All paths below are relative to pdf-translators. Run Rust test commands from source-selector unless indicated otherwise.

## Review focus

- Partial inventory from an interrupted walk or inaccessible directory must never dispatch jobs.
- A second coordinator or surviving child must never publish for a reclaimed job.
- Changing worker count must preserve classification, accepted formatting decisions and document identities.
- A share interruption at a rename boundary requires reconciliation before any new publication.
- A cold model service returning errors for every book must consume neither worker slots during backoff nor document retry allowances.

## Task 1. Frozen inventory and exclusive coordinator

**Files:** Add source-selector/src/library_batch/{mod,inventory,store}.rs and tests/library_batch_inventory.rs under source-selector. Expose the module in src/lib.rs.

- [ ] Write tests for two identical basenames in different directories, a non-UTF-8 path, interrupted enumeration, an empty reachable library, and two coordinators targeting one root. Assert an interrupted inventory has zero dispatchable rows and a second batch cannot own the same canonical root.
- [ ] Run cargo test --test library_batch_inventory and confirm the new interface is missing.
- [ ] Implement Store::create and Store::resume with staged inventory rows and a committed frozen marker. Use a common per-user local lock directory keyed by canonical root, independent of batch ID. Preserve existing path serialization conventions. Verify share identity before interpreting an empty mountpoint as an empty library. An unfinished initial inventory restarts enumeration; a frozen one never does.
- [ ] Run the inventory suite. Resume with enumeration disabled in the fixture and assert the frozen denominator survives. Commit this milestone.

## Task 2. Resumable scheduler and operator commands

**Files:** Add src/library_batch/{scheduler,status}.rs, src/cli/library_batch.rs and tests/library_batch_scheduler.rs under source-selector. Register commands in src/cli.rs.

- [ ] Write scheduler tests using barriers to hold four claims, terminate the coordinator, reclaim with one worker, then expand the pool. Assert each job has at most one current claim and completed stages are unchanged. Test zero workers, terminal exceptions, targeted retry and a 100-document log boundary.
- [ ] Run cargo test --test library_batch_scheduler and confirm the failing assertions.
- [ ] Add library-batch start, resume, status and retry-failed commands with explicit batch state path. Start also takes the root. Start/resume accept --workers with positive integer validation and default four. Record stage, claim generation, attempts, timestamps, error and dependency durably. Reject results from stale claims. Keep publication coordinator-owned. Do expensive work outside SQLite transactions.
- [ ] Implement read-only status counts for Markdown, classification, eligible 5e, publication, waits and exceptions. Log every 100 newly terminal documents, plus outage transitions, exceptions and completion. Retry from the failed stage only. Distinguish successful completion, finished with exceptions and a batch waiting on services.
- [ ] Run the scheduler and inventory suites; verify status reads while workers run. Commit.

## Task 3. Searchable Markdown publication

**Files:** Add src/library_batch/markdown.rs and tests/library_batch_markdown.rs under source-selector. Reuse src/markdown/{worker,conversion,render}.rs and src/markdown/adjacent/ publication helpers, exposing narrow adapters where needed.

- [ ] Write fixtures for matching adjacent Markdown, unmanaged existing output, destination collision, corrupt PDF, empty extraction, two PDFs in one directory, and a crash immediately after Markdown rename. Assert published Markdown identifies the correct source. Count neither empty extraction nor an unverified file as published.
- [ ] Run cargo test --test library_batch_markdown to reproduce missing integration.
- [ ] Implement the Markdown stage against the frozen source record. Reuse compatible attested artifacts. Serialize shared directory-record updates in the coordinator. Preserve existing output on conflict. Before rename, persist a recoverable intent identifying verified staged bytes. On resume verify the interrupted target or reinstall the intended artifact. On loss of the share, release claims into a shared wait.
- [ ] Run the new suite plus markdown_current_library and markdown_adjacent. Assert a corrupt PDF fails locally while its sibling publishes. Commit. Tasks 1–3 can be tested before the preservation engine exists.

## Task 4. Eligibility and service waits

**Files:** Add src/library_batch/{classification,services}.rs and tests/library_batch_classification.rs under source-selector. Extend the planned lib/format_bridge.py and lib/format_providers.py protocol for eligibility requests. Implement after the production bridge contract is available.

- [ ] Write fake-provider tests for explicit metadata, evidence of 5e, another system mentioning 5e, conflicting evidence, exhausted ambiguity, overload and an offline service across restart. Count requests. Assert exactly one service probe is active and unrelated work advances.
- [ ] Run cargo test --test library_batch_classification and focused Python bridge tests; confirm missing behaviors.
- [ ] Store a source-bound eligibility outcome, evidence ranges and provider identity. Use explicit trusted metadata first, then bounded Markdown excerpts with Clef, then Inkling on ambiguity. Persist accepted intermediate results so a pending Inkling decision resumes directly. Unknown after valid responses finishes at Markdown. Use explicit book/adventure metadata where present; default to a 5etools book when type is unknown.
- [ ] Represent service unavailability separately from a valid uncertain decision. Persist capped backoff and next probe per dependency. Authentication/configuration failures remain visible and correctable. Limit retries for document-local transient failures; deterministic document errors become exceptions immediately. Share provider capacity across classification and formatting.
- [ ] Run classification and bridge tests with fake endpoints. Assert transport failures cannot produce a terminal classification. Commit.

## Task 5. Verified 5etools publication and reconciliation

**Files:** Add src/library_batch/formatting.rs and tests/library_batch_publication.rs under source-selector. Integrate the production markdown-to-5etools library from the dependency plan, including its generation journal and exact-bound cache.

- [ ] Write integration cases for a stopped model request, valid uncertainty, actual renderer failure, mismatched report generation and a stop between JSON and report installation. Assert accepted responses are reused and journal recovery makes zero model requests.
- [ ] Run cargo test --test library_batch_publication and confirm the missing behavior.
- [ ] Expose a resumable engine outcome for batch callers: published, waiting on a named dependency, or document failure. Use the shared provider budget and defer-on-outage policy without changing standalone converter defaults. Only the active coordinator authorizes final installation. Complete the SQLite stage after both verified outputs exist with matching generation identity. Reconcile in-flight generations before rescheduling their documents.
- [ ] Run publication and preservation-engine tests. Assert an existing verified generation survives a failed replacement, source checks block corrupted output and a valid plain-prose fallback counts as published. Commit.

## Task 6. Process-level acceptance and operator documentation

**Files:** Add source-selector/tests/library_batch_restart.rs and docs/resumable-library-batch.md. Link the instructions in BATCH.md.

- [ ] Build a temporary library and launch the actual CLI with fake services. Kill the coordinator at observable checkpoints using child-process barriers. Resume four workers as one, then increase the pool. Include a provider outage, mount-access failure, corrupt input and retry after repairing a test dependency. Assert SQL counts, output identity, cache hits, call counts and concurrency limits. Keep tests independent of private PDFs and live endpoints.
- [ ] Run cargo test --test library_batch_restart. Address integration failures, then run cargo test for both Rust crates and the affected Python bridge suites.
- [ ] Document start, status, kill/restart with a different worker count, service recovery, exception inspection and targeted retry. Record a small pilot on explicitly selected files in a scratch destination before a separate full-library rollout. Check Markdown provenance, publication/report pairing, exact source preservation and actual renderer results automatically. Commit documentation and regression coverage.
