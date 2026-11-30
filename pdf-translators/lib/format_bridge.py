"""Persistent JSON-lines bridge. stdout is reserved for protocol records."""
import json
import sys
from urllib.error import HTTPError, URLError
from format_providers import evaluate


def main():
    for line in sys.stdin.buffer:
        try:
            request = json.loads(line)
            reply = evaluate(request)
        except HTTPError as exc:
            if exc.code in (401, 403, 404):
                reply = {"unavailable": f"check {request['provider']} credentials and endpoint: {exc}", "configuration": True}
            elif exc.code in (408, 425, 429) or exc.code >= 500:
                reply = {"unavailable": str(exc)}
            else:
                reply = {"error": str(exc)}
        except (URLError, TimeoutError, ConnectionError, OSError) as exc:
            reply = {"unavailable":str(exc)}
        except (ValueError, TypeError, KeyError) as exc:
            reply = {"error":str(exc)}
        print(json.dumps(reply, ensure_ascii=False, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
