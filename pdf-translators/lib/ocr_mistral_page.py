"""Run the legacy Mistral transport on a prepared single-page PDF."""
import json
import os
import sqlite3
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from converters.mistral_ocr import request_mistral_ocr


def main():
    key = os.environ.get("MISTRAL_API_KEY")
    if not key:
        raise SystemExit("MISTRAL_API_KEY is required")
    if sys.argv[1] == "--check":
        from mistralai.client.sdk import Mistral
        return
    pdf, checkpoint, document, page = sys.argv[1:]

    def save(response):
        raw = json.dumps(response.model_dump(mode="json"), ensure_ascii=False).encode()
        with sqlite3.connect(Path(checkpoint).resolve().as_uri() + "?mode=rw", uri=True) as db:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("INSERT INTO paid_responses VALUES(?,?,?)",
                       (int(document), int(page), raw))

    request_mistral_ocr(Path(pdf), key, on_response=save)


if __name__ == "__main__":
    main()
