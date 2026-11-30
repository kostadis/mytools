# Run a resumable DriveThruRPG batch

Run these commands on the Linux machine with the library mounted and writable. The command inventories regular PDFs under the root, including PDFs in previously extracted archive directories. Keep that collection fixed for the run. Use a local directory for the SQLite database, which also holds compressed completed requests and responses, plus verified generations awaiting installation. Keep the checkout with the built binary because it provides the Python bridge and validators.

From the repository root, build and start a new batch:

```bash
cargo build --release --locked --manifest-path pdf-translators/source-selector/Cargo.toml
runner="$PWD/pdf-translators/source-selector/target/release/rpg-source-select"
mkdir -p "$HOME/.local/state/rpg-library"
batch_state="$HOME/.local/state/rpg-library/drivethru.sqlite"
"$runner" library-batch start --root /mnt/winshare --state "$batch_state" --workers 4
```

Start requires a new state file. For each PDF the runner creates or verifies sibling Markdown, records the source in the document and updates the directory’s current-documents.json. Native-text extraction uses pdfinfo and pdftotext. An image-only or unreadable PDF appears in the exception list. Verified 5e works also receive sibling .5etools.json and .5etools-report.json files. The report contains the Markdown hash, the JSON generation hash, source ranges, fallback count and renderer result.

## Stop, resize and resume

Press Ctrl-C in the foreground or stop the coordinator by PID. To continue after either a clean stop or a kill:

```bash
"$runner" library-batch resume --state "$batch_state" --workers 2
```

Choose any positive worker count. You can resume again with four or more. Committed extraction and model decisions survive. A request or extraction interrupted before its checkpoint can repeat. Keep the state file and its SQLite journal files together.

## Monitor and retry

```bash
"$runner" library-batch status --state "$batch_state"
"$runner" library-batch retry-failed --state "$batch_state" --workers 4
"$runner" library-batch retry-failed --state "$batch_state" --path 'Publisher/Title/file.pdf'
```

Status reports the fixed PDF total, published Markdown, classification backlog, undetermined works, identified 5e works, published JSON, provider waits and exceptions. The runner logs exceptions and provider transitions immediately and summarizes progress every 100 terminal documents. A run that finishes with exceptions exits with code 1. Retry reopens the failed stage after you correct the cause. For service configuration errors, status includes the endpoint error. The optional path is relative to the library root.

Clef handles the first pass, with one concurrent request. Uncertain choices go to Inkling, with up to eight concurrent requests across the pool. Outages trigger automatic probes with backoff up to five minutes. The defaults use the local DGX services. To override them, set RPG_CLEF_URL to the full systemone endpoint or RPG_INKLING_URL to the full chat/completions endpoint. Set FIVETOOLS_DIR to the 5etools checkout for renderer validation. Check the adjacent report for passed or renderer_not_run.

## Pilot evidence

Two scratch copies from the mounted library completed extraction, 5e classification and adventure publication with the local Clef and Inkling services. Terror at Triboar retained 145 source passages, including five published as ordinary prose after uncertain formatting. Temple of the Nightbringers retained 97, including 13 fallbacks. The actual local renderer passed both documents. The checks verify source coverage and loadability. Semantic formatting accuracy was not scored.
