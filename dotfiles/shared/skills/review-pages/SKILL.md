---
name: review-pages
description: >
  Build paginated exact-text review pages with Clef score groups, inline decisions, explicit original/baseline choices, audio evidence, and saved progress. Use directly or as another skill's review presentation and decision-readback layer.
---

# Review pages

Use this for the review step of another workflow. The calling skill owns the findings, evidence, exact edit map, and eventual apply procedure. This skill builds and serves the pages and returns validated rulings; it never edits target documents or turns predictions into approvals.

## Calling contract

Accept the caller's `review_items.json`, `review_map.json`, and optional proposal-bound scores. Read [references/inputs.md](references/inputs.md) when preparing those files or adapting another skill. Reuse the shared [review contract](../_shared/review-artifact/CONTRACT.md), especially its verdict semantics. Keep every finding, note, and dismissed/unrecoverable span in the caller's ledger and a readable footer; presentation must not silently discard them.

Prepare meaningful complete-passage questions, not isolated word pairs. Where wording is uncertain, read the surrounding exchange and show a concrete tentative guess when defensible, why it fits, and the remaining uncertainty. If no wording can be recovered, explain the likely contextual meaning without inventing a quote. Keep actual GM notes/rulings separate from agent guesses. Do not re-ask a clear instruction merely because it arrived as a Discuss note.

Give raw source, reviewed baseline, and proposed text distinct, permanent meanings. **Keep original source passage exactly** must match `sourcePassage` byte-for-byte as a string. If the reviewed baseline differs, give it a separate named choice. Never let selecting an option change the text or meaning of a source box. Each named option has an exact `pickTexts` preview and a matching application entry in the caller's map. A deletion uses an explicit deletion preview, never replacement prose that says “delete this”. For a decision with no text edit, show its exact outcome and scope instead.

Set `reviewKind: interpretation` for checking what a passage asserts, or `reviewKind: decision` for other non-edit decisions; the default is `text-edit`. Explain the practical question in plain language. Interpretation approval records a reading of the passage, not replacement prose or an assertion that the passage is true canon. Keep registry-link status separate from uncertainty about the story: an unassigned thread link does not make the described plan uncertain. Put native identifiers and indexing fields in evidence details rather than presenting them as proposed narrative text.

When matching original audio exists, use short inline clips and the shared [audio evidence helper](../_shared/review-artifact/AUDIO.md). The builder supports that helper's embedded clips, `audioData`, and `extraAudio`. Describe transcript-only/contextual guesses honestly when audio is absent; never synthesize evidence.

## Build the bundle

Resolve `SKILL_DIR` to this skill's installed directory (`$SKILL_ROOT/review-pages`, using `SKILL_ROOT` from your harness's global Harness Runtime Mapping). Run:

```bash
python "$SKILL_DIR/scripts/build_pages.py" \
  --items /absolute/path/review_items.json \
  --map /absolute/path/review_map.json \
  --out /absolute/path/review-bundle \
  --scores /absolute/path/scores.json
```

Omit `--scores` for an unscored review; it is labelled **Not scored**, not 0%. When scores are supplied, they must bind the exact question and scope. The builder validates their hashes and never calls a model or invents probabilities. Use the caller's authorized decision model to obtain scores. Defaults match the requested page: over 90%, 80–90%, then individual cards. Only binary approval recommendations enter bulk groups. Named-choice, conditional, and Discuss/reject-recommended items stay individual.

Pages hold at most 100 decisions (`--page-size` may reduce that). The builder emits an offline index, numbered pages, distinct page review IDs, separate item/map/score files, and a `bundle.json` membership/hash receipt. It rejects changed inputs at an existing output directory, preserving saved decisions. For a changed question or scope, make a new bundle version; retain prior exports and explicit cross-version mappings. Rebuilding identical inputs is a no-op, not a reset.

**Click the option, not a button.** Every option a reviewer can choose renders as its exact text in a box that is itself the click target (mouse, tap, Enter or Space); clicking the chosen box again clears it. This covers named picks (`pickTexts`), Approve (the proposed text) and Reject (the baseline). The recommended option (`guessPick`, otherwise `guess`, default approve) is **orange** with a "★ Recommended" tag, and the reviewer's choice is **green** with "✓ Your choice". Display-only boxes such as the original source passage stay grey. The buttons under each card remain as a fallback. Do not build pages where the reviewer must read the options and then press a separate button (GM rulings 2026-12-06 and 2026-12-16).

Inline Approve/Reject/Discuss and named picks record decisions on the same page. Bulk approval affects only that page's undecided binary items in its score group; it leaves individual choices and items with notes alone.

## Serve and verify

Reuse an appropriate healthy server when it can serve this frozen bundle and preserve its saves. Otherwise follow the `tailscale-publish` skill and [the durable serving guidance](../_shared/review-artifact/SERVING.md), defaulting to the **dual private transport profile** (`--profile dual`) with both the exact Tailscale IPv4 and exact private LAN IPv4 addresses on the same service. Select the exact page with `--page`, or omit it to verify the first page. Use `--page index.html` for the index.

```bash
python "$SKILL_DIR/scripts/serve_bundle.py" \
  --bundle /absolute/path/review-bundle --profile dual \
  --host THE_EXACT_TAILSCALE_IPV4 --lan-host THE_EXACT_LAN_IPV4 \
  --page index.html --port 8765
```

Fall back to Tailscale-only (`--host THE_EXACT_TAILSCALE_IPV4`, omitting `--profile dual` / `--lan-host`) only when no private LAN IPv4 address is available or the user explicitly requests Tailscale-only delivery:

```bash
python "$SKILL_DIR/scripts/serve_bundle.py" \
  --bundle /absolute/path/review-bundle \
  --host THE_EXACT_TAILSCALE_IPV4 --port 8765
```

The startup report supplies `verified_urls` and names any unavailable route.
Always provide both verified Tailscale and LAN URLs in the initial private handoff. When one route fails,
include the remaining verified URL and name the failed route. Both routes use
the same save handler, revision, lock, decisions, and receipts. Verify
cross-route saves and a restart with a disposable review before handoff.

Use loopback only for local tests. Keep the capability file in the default
`~/.local/state/review-pages/` location or an explicit runtime `--state` path
outside Git worktrees. Keep startup URLs and capability files out of repository
artifacts. Run long reviews under a durable process manager and record the unit
and decisions paths. Restart only that service and reuse its state and bundle.
A stale tab receives a save conflict and should reload before continuing.

The default is dual private delivery (Tailscale + LAN) when the complete pending set exceeds three; the user's explicit routing choice takes precedence, including chat for Discuss follow-ups. Count the whole set before routing; pagination does not reset that count.

Before handoff, check the exact URL, current-page navigation, **Save to VM**, and narrow-screen layout. Test a temporary fixture for individual selection, note preservation under bulk, exact keep-original mapping, reload restoration, and stale/foreign-save rejection. Never write synthetic approvals to a live review. Fresh queues start unmarked. Hosted saved queues restore validated real choices, notes, and picks; the index shows per-page saved counts.

Give the verified route URLs and the item/page counts, then hand control to the reviewer. Tell them to save each page before navigating. Leave the managed server available. Do not infer decisions from page visits, “done”, or modification times; “done” triggers read-back.

## Read back and return to the owner

```bash
python "$SKILL_DIR/scripts/read_results.py" \
  --bundle /absolute/path/review-bundle \
  --out /absolute/path/review-results.json
```

This verifies frozen artifacts, normalizes each page against its own exact items/ID, and returns original item IDs, scopes, notes, missing/unmarked/Discuss items, and page provenance. The server archives raw exports before replacing the current normalized save. A choice-only item cannot be resolved by generic approval. **All marked** does not mean approved: Discuss and relevant notes still require interpretation.

Return these results to the calling skill. Preserve saved notes verbatim; interpret clear instructions at their exact layer, and bring unresolved meanings back with your best reading and explicit alternatives using the user's chosen routing. Apply only through the owner's existing deterministic procedure, then verify it. Do not create a second apply path inside this presentation skill.

Other skills can delegate with: “Use the `review-pages` skill for this review's presentation, hosting, and read-back; retain this skill's findings, scope, and apply procedure.”

## Verify evidence before merging

Capture the live readback to a private temporary path outside the repository.
Stage the bundle manifest and every declared page artifact. For each saved
page stage its `decisions.json` and, when present, its `saved_receipt.json` and
the exact raw export named in the receipt. The offline index and original input
files generated by the builder may also be staged. Leave previous rotating
exports, temporary saves, locks, service state, and capability URLs out of this
evidence directory.

Run from the evidence repository root. `BUNDLE_PATH` is repo-relative and
`REVIEW_SNAPSHOT` is the captured live readback.

```bash
python "$SKILL_DIR/scripts/read_results.py" --bundle "$BUNDLE_PATH" --out "$REVIEW_SNAPSHOT"
# Stage the explicit evidence paths here.
CANDIDATE_TREE=$(git write-tree)
python "$SKILL_DIR/scripts/read_results.py" --bundle "$BUNDLE_PATH" \
  --tree "$CANDIDATE_TREE" --expected "$REVIEW_SNAPSHOT"
```

Keep the exact candidate tree and successful verification result in the
publication record. For post-merge replay use the merged commit SHA for
`--tree` and compare with the same snapshot. The verifier reads candidate Git
blobs, verifies manifest and receipt bindings, and refuses a replay that
differs in its decisions or provenance. It performs no application writes.
