# Zoom notes and GM memory

Use this route when a chapter has Zoom meeting summaries but no usable recording
or transcript. Write `session-summary.md` in the normal session directory using
its summary format. Preserve an existing draft before replacement. The
chapter-prose spec, output layout and compression target apply to prose inputs.

Set `SKILLS_ROOT` to the active harness's installed skills directory and
`CAMPAIGN` to the campaign root. Supply the Zoom exports, glossary and stat
blocks as named inputs. Resolve continuity with the declared campaign corpus.

```bash
python3 "$SKILLS_ROOT/_shared/corpus/corpus_files.py" prep summaries --campaign-dir "$CAMPAIGN"
```

Pick relevant prep and the previous played chapter only from the respective
results. If the helper refuses or the required paths are absent, stop this
cohort and report the problem.

1. Inventory every named Zoom export, identify the primary account and compare the others for unique details and speaker-labelled Q&A. Preserve the originals. Apply the campaign spell glossary to cleaned copies of **each** export, review uncertain names with the GM, and use confirmed GM/character labels in the deliverable.
2. Read the relevant session prep, stat blocks and previous played chapter. Use them for identities, allegiances, action names and continuity. Establish events and outcomes from the Zoom accounts and explicit GM memory. Flag consequential conflicts. Treat duplicated Zoom text as one account and proposed prep dialogue as unplayed unless independently confirmed.
3. Agree on topic boundaries, order and attribution with the GM before rendering. Reuse existing decisions and apply later corrections in order. Give the writer the approved sources, rulings and relevant prep directly. An earlier generated draft is never independent evidence.
4. Draft with the calling skill's large-model rule (Astra on Codex or Opus on Claude). Preserve substantive details, causal order, who did what, casualties, rewards and recipients, faction decisions, obligations and unresolved leads. Keep the source’s reported Q&A in its corresponding scenes, once per exchange. Label it as Zoom-reported, preserve wording and order, and visibly mark direct-address substitutions. Use only GM and character names in the summary.
5. Audit each source topic for omissions and each claim for support. Compare every dialogue line with the cleaned exports after the approved speaker mapping. Verify scene structure, applied rulings and absence of player names. Record coverage and any unresolved conflicts in the review record and batch ledger when present. VTT timing, speaker and tape-quote checks are inapplicable. Present the result for GM review before downstream use.
