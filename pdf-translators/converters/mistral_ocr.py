"""mistral_ocr.py — Mistral OCR transport for pdf-translators.

Sync path: upload PDF → OCR all pages → delete → return joined markdown.
The returned string is identical in shape to Marker's markdown output and
feeds the same parse_markdown_headings → normalise_numbered_rooms →
build_synthetic_toc pipeline.

Usage::

    from converters.mistral_ocr import run_mistral_ocr
    md_text = run_mistral_ocr(pdf_path, api_key, verbose=True)

Model: ``mistral-ocr-latest`` ($4 / 1000 pages).
SDK: ``mistralai`` 2.5.0 namespace package — import as
     ``from mistralai.client.sdk import Mistral``.
"""
from __future__ import annotations

import sys
from pathlib import Path


def run_mistral_ocr(pdf_path: Path, api_key: str, verbose: bool = False) -> str:
    """Upload *pdf_path* to Mistral, OCR all pages, delete the upload, return
    the page markdowns joined with blank lines.

    Pages are returned in page-index order regardless of API response ordering.
    The file is always deleted in a ``finally`` block even when OCR raises.
    """
    resp = request_mistral_ocr(pdf_path, api_key, verbose)
    pages = sorted(resp.pages, key=lambda p: p.index)
    if verbose:
        print(f"[mistral-ocr] {len(pages)} pages OCR'd")
    return "\n\n".join(p.markdown for p in pages)


def request_mistral_ocr(pdf_path: Path, api_key: str, verbose: bool = False, *, on_response=None):
    """Return the SDK response, disabling automatic paid retries in recovery mode."""
    from mistralai.client.sdk import Mistral

    recovery = on_response is not None

    client = Mistral(api_key=api_key)

    if verbose:
        print(f"[mistral-ocr] uploading {pdf_path.name} ...")
    with open(pdf_path, "rb") as f:
        upload = client.files.upload(
            file={"file_name": pdf_path.name, "content": f},
            purpose="ocr",
        )
    file_id = upload.id
    if verbose:
        print(f"[mistral-ocr] uploaded -> file_id={file_id}")

    try:
        resp = client.ocr.process(
            model="mistral-ocr-latest",
            document={"type": "file", "file_id": file_id},
            table_format="markdown",
            extract_header=recovery,
            extract_footer=recovery,
            **({"retries": None, "timeout_ms": 120_000} if recovery else {}),
        )
        if recovery:
            on_response(resp)
    finally:
        try:
            client.files.delete(file_id=file_id)
        except Exception:
            if not recovery:
                raise
            print(f"Mistral upload cleanup failed for {file_id}", file=sys.stderr)
        else:
            if verbose:
                print(f"[mistral-ocr] deleted upload {file_id}")
    return resp
