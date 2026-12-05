#!/usr/bin/env bash
# Append a summary when batch status changes, or return one raw JSON snapshot.
set -euo pipefail
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
runner="$script_dir/../source-selector/target/release/rpg-source-select"
state=${RPG_BATCH_STATE:-"$HOME/.local/state/rpg-library/drivethru.sqlite"}
case "$#:${1:-}" in
    0:) ;;
    1:--once) exec "$runner" library-batch status --state "$state" ;;
    1:--help) echo "Usage: $0 [--once]" ;;
    *) echo "Usage: $0 [--once]" >&2; exit 2 ;;
esac

exec python3 - "$runner" "$state" <<'MONITOR'
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

runner, state = sys.argv[1:]
previous = None
last_error = None


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def count(label, current, prior, denominator=None):
    delta = f" ({current - prior:+d})" if prior is not None and current != prior else ""
    value = str(current) if denominator is None else f"{current}/{denominator}"
    return f"{label} {value}{delta}"


def markdown_finished(status):
    return (
        status["phase"] != "inventory"
        and status["markdown_published"] + status["counts"].get("markdown_failed", 0)
        == status["total"]
    )


def short_error(reason):
    first, _, rest = reason.strip().partition("\n")
    if rest or len(first) > 180:
        return first[:180] + "… (full details in --once)"
    return first


def show(status, prior):
    before = prior or {}
    total = status["total"] if status["phase"] != "inventory" else "?"
    fields = [status["phase"].replace("_", " ")]
    for label, key, denominator in (
        ("Markdown", "markdown_published", total),
        ("5etools", "5etools_published", status["eligible_5e"]),
        ("awaiting classification", "classification_pending", None),
        ("undetermined", "undetermined", None),
    ):
        fields.append(count(label, status[key], before.get(key), denominator))
    fields.append(count("exceptions", len(status["exceptions"]),
                        len(prior["exceptions"]) if prior else None))
    queues = status["counts"]
    if queues != before.get("counts", {}) and (queues or prior):
        changes = []
        for key in sorted(queues.keys() | before.get("counts", {}).keys()):
            old = before.get("counts", {}).get(key, 0)
            new = queues.get(key, 0)
            if new != old:
                changes.append(count(key.replace("_", " "), new, old if prior else None))
        if changes:
            fields.append("queues " + ", ".join(changes))
    log(" | ".join(fields))
    if markdown_finished(status) and (prior is None or not markdown_finished(prior)):
        log(f"Markdown pass finished | {status['markdown_published']}/{status['total']} "
            f"searchable | {queues.get('markdown_failed', 0)} extraction exceptions")
    services = status["services"]
    for name, service in sorted(services.items()):
        if service != before.get("services", {}).get(name):
            retry = datetime.fromtimestamp(service["next_probe_unix"]).strftime("%H:%M:%S")
            log(f"  {name} waiting ({service['documents']} documents, retry {retry}) "
                f"{short_error(service['last_error'])!r}")
    for name in sorted(before.get("services", {}).keys() - services.keys()):
        log(f"  {name} recovered")
    if prior is None:
        return
    old_exceptions = {
        (item["stage"], json.dumps(item["path"], sort_keys=True)): item["reason"]
        for item in prior["exceptions"]
    }
    for item in status["exceptions"]:
        key = (item["stage"], json.dumps(item["path"], sort_keys=True))
        if old_exceptions.get(key) != item["reason"]:
            log(f"  {item['stage']} failed for {item['path']!r} ({short_error(item['reason'])!r})")


try:
    while True:
        if not Path(state).exists():
            status = None
            error = f"Waiting for batch state at {state}"
        else:
            result = subprocess.run(
                [runner, "library-batch", "status", "--state", state],
                capture_output=True, text=True,
            )
            status = json.loads(result.stdout) if result.returncode == 0 else None
            error = " ".join(result.stderr.split()) if status is None else None
        if status is None:
            if error != last_error:
                log(error)
        elif status != previous or last_error is not None:
            show(status, previous)
            previous = status
        last_error = error
        time.sleep(10)
except KeyboardInterrupt:
    sys.exit(0)
except (OSError, ValueError) as exc:
    sys.exit(str(exc))
MONITOR
