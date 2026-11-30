# Resumable DriveThruRPG publication batch

## Outcome

Run one Rust command against the fixed PDF collection on /mnt/winshare. Publish searchable Markdown beside every PDF, identifying its source in the document. Publish adjacent 5etools JSON and its report for confirmed 5e works. Each book advances independently. Ordinary operation needs no individual output review.

## Approaches considered

The user chose a local SQLite queue with adjacent published documents. SQLite gives one consistent backlog across workers and cheap restart on the same machine. The alternative, a progress record in every library directory, would make state travel with the share but require directory walks and coordination over CIFS.

## Inventory and ownership

Create the batch by enumerating the authoritative tree, including already extracted archive directories. Every distinct relative PDF path is a work item. Keep the root and paths locally and freeze the inventory in a transaction before dispatch. An interrupted or incomplete enumeration cannot become the authoritative list. The operator keeps the PDFs fixed through completion. Resume uses this inventory directly. Discovery of later purchases belongs to a new batch.

Use a single local coordinator per batch, with an OS lock released on exit. Prevent two active batches targeting the same library on this machine. Workers claim jobs transactionally and commit each completed stage. Acquire the lock before reclaiming interrupted claims. Keep expensive file and model operations outside database transactions. Keep documents on disk and bound concurrent work and in-memory buffers. Default to four document workers. Accept a positive worker count on start and resume. It applies to that invocation and is independent of batch identity, checkpoints and cache keys. After a forced stop, the new pool reclaims unfinished jobs regardless of the previous pool size. The converter’s separate provider limits apply across the whole batch.

## Per-document processing

1. Run the existing searchable-Markdown extraction and adjacent publication path, reusing an existing output when its recorded provenance and successful extraction match this source. Preserve unrecognized or conflicting existing outputs and report the conflict. Check for output-path collisions before dispatch. Empty or unusable extraction is an exception. A published Markdown file remains usable regardless of later stages.
2. Use explicit, source-bound system metadata where available. For unknowns, classify from bounded excerpts of the published Markdown with stock Clef, escalating ambiguous or conflicting evidence to Inkling. Require evidence that the work supplies 5e material. A passing mention of 5e or the publisher directory alone is insufficient. Save the decision, evidence location and model identity. Confirmed other-system and still-undetermined works finish at Markdown. Ordinary resume reuses a completed classification.
3. For confirmed 5e input use the [preserving converter design](2026-11-24-preserving-markdown-5etools-design.md). Rust owns publication and verification, and Python bridges model requests. Persist accepted source-bound decisions after each response. On restart, repeat only unfinished requests. Ambiguous formatting after valid responses yields complete original prose and a report flag. Source loss, invalid JSON and actual renderer failure are exceptions. The production preservation engine is a dependency. The archived pilot is evidence of feasibility.

## Outages, exceptions and restart

Temporary connection failures, overload and service interruptions put affected jobs into a durable waiting state. Record the dependency, last error and next probe time. Back off with a cap and share one probe across jobs per service. A healthy response reopens dispatch. Waiting consumes no document worker and no document retry allowance. Jobs that need only healthy dependencies continue. A missing mount pauses share operations without turning a missing tree into an empty library. Distinguish bad configuration or credentials in status so the operator can correct them and resume.

Persist deterministic document errors with path, stage, reason and attempt count. Bound retries for transient document errors. One failed book releases its worker. When no runnable or waiting work remains, return finished with exceptions if any failed. A targeted retry reopens only failed jobs at their failed stage and reuses verified prerequisites. Interrupted claims and provider waits are recoverable on normal resume.

SQLite and CIFS cannot commit together. Before publishing, persist the intended generation and its verified artifact identity locally. Stage files on the destination filesystem and replace each final file atomically. Mark a stage successful only after its required outputs are installed. On restart reconcile only interrupted publications against the durable intent. Recognize an already installed file, or finish installing from the saved generation. In particular a crash between JSON and report installation requires no new model calls. Preserve a previous good output on conversion failure. Ordinary resume skips completed documents without rescanning or hashing all PDFs.

## Operator controls and acceptance

Provide start, resume, status and retry-failed operations identified by batch. Report Markdown published against fixed total PDFs, classification pending and undetermined, 5e identified and published, active stage counts, waiting by service, and exceptions with paths. Count plain-prose fallback as published. Log summaries every 100 documents reaching terminal state and log outages, recoveries, exceptions and the final totals immediately. Status reads current committed progress between log entries.

Exercise restart during inventory, extraction, after a saved model response, and between JSON/report installation. Force-stop a four-worker run, resume with one worker, and repeat with a larger pool. Verify the requested concurrency, reuse of committed checkpoints and a single verified publication per document. Verify simultaneous workers cannot claim the same job, a provider outage leaves affected books pending across a restart, a single corrupt PDF leaves its siblings searchable, and targeted retry preserves completed work. Use automated source-preservation and renderer checks for publication. Leave table layout, precise retry intervals and CLI spelling to implementation.
