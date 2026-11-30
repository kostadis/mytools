# Recover searchable Markdown from OCR exceptions

The first library pass recorded 135 PDFs with no native text across 1,756 pages. Recover searchable text and labels from these PDFs using local Indra OCR first. Use paid Mistral OCR for failed pages or empty pages with evidence of missed text. Return recovered documents to the existing Markdown-to-5etools batch for ordinary game-system classification.

## Recover and checkpoint each page

Read the frozen batch inventory and select Markdown exceptions recorded as having no native text. Include maps and forms. Their labels can add search value. Password errors, parser failures and misidentified files have different causes and are outside this pass.

Run recovery independently of the library coordinator in a local state database. Bind each checkpoint to the exact source PDF, physical page number, OCR engine version and settings. Extract pages into temporary single-page files so a restart can address an individual page directly. Bound both concurrent documents and Indra's internal thread count. Run Indra with OCR forced and page furniture retained. Keep per-page outcomes and engine provenance. A resumable Indra job can skip a validated prior page without rerunning either OCR engine.

## Decide which pages need Mistral

- Keep usable Indra text, including text on maps and forms. Keep uncertain layout as text in source order.
- Record confirmed blank and art-only pages as checked with no text. Put ambiguous empty pages in a local report with page previews for spot decisions. An operator can mark a page blank or identify missed text and queue it for fallback. File names and image coverage alone are insufficient evidence of visible text. Unreviewed ambiguous pages stay unresolved. Only the ambiguous empty pages appear in this queue.
- Send only the page in question when Indra has genuinely failed or evidence indicates it missed visible text. Indra reports unreadable pages and local runtime errors the same way. Report these pages for a targeted local retry or explicit confirmation before spending. Fix local configuration, timeout, or worker errors first.
- Record the fallback reason and exact page fingerprint before submission. Use the existing Mistral OCR transport and save the response before remote upload cleanup, then resume assembly from that response. Track paid pages and cap submissions per invocation. If interrupted after submission and the response cannot be fetched, record the ambiguous outcome so an ordinary restart cannot pay for that page twice.
- If both engines fail, report the page as unresolved. Preserve other recovered pages, retain original page numbers and label gaps. Save partial Markdown in the local recovery directory with its source path and coverage. Import the adjacent canonical Markdown and requeue classification when all pages are accounted for as usable text or confirmed no text.

## Publish and resume the existing batch

Assemble source-linked Markdown in physical page order. Use the existing escaped page wrapper and preserve page boundaries, including pages that have no text. Keep the original PDF and existing files. If the document contains no searchable text, retain the reason in recovery status.

Prepare verified OCR results while the main batch runs. Import them through the coordinator lock when the main batch is stopped or finished. Reuse the existing adjacent publication journal, directory record and Markdown hash checks. Advance only the corresponding recovered rows to classification after the Markdown and provenance are in place. Keep partial and unresolved coverage visible in the status report. An interrupted import can recover the publication before requeueing. Ordinary resume never reprocesses the completed native extraction queue.

## Pilot and acceptance

The initial local probe recovered text from two pages of The Court & The Conclave and one Blackbirds map page. Before the full recovery pass, exercise one complete text-bearing document and a small mixed set of forms and maps in scratch. Check page coverage, provenance, searchable text and the classification handoff. Test a provider failure and restart using a stub, then exercise the paid path on a genuine fallback candidate if the pilot finds one. Report Indra-only pages, confirmed blanks, Mistral attempts, unresolved pages and fully or partially recovered documents.
