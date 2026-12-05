#!/usr/bin/env python3
"""Serve one exact review bundle and validated saves through private listeners."""

import argparse
import contextlib
import fcntl
import hashlib
import html
import ipaddress
import json
import secrets
import threading
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from common import atomic_put, digest, json_bytes, load_bundle, load_page, normalize_page, put, read, safe_json, sha, verify_receipt

MAX_BODY = 4 * 1024 * 1024
NO_SAVE = '"unsaved"'
NETWORKS = {
    'lan': tuple(map(ipaddress.ip_network, ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'))),
    'tailscale': (ipaddress.ip_network('100.64.0.0/10'),),
}

# Frozen pages predating revision-aware saves use the same relative PUT endpoint.
# Add the revision only to that request, and keep the frozen on-disk HTML intact.
SAVE_BOOTSTRAP = """<meta name="codex-review-save" content="enabled">
<script>
(() => {
  let revision = __REVISION__;
  const endpoint = new URL('decisions', location.href).href;
  const fetchPage = window.fetch.bind(window);
  window.fetch = async (input, options) => {
    if (String(input) !== endpoint || options?.method !== 'PUT') return fetchPage(input, options);
    const headers = new Headers(options.headers);
    headers.set('If-Match', revision);
    const response = await fetchPage(input, {...options, headers});
    if (response.ok) revision = response.headers.get('ETag') || revision;
    return response;
  };
})();
</script>"""


def private_host(route, host):
    if not host:
        raise ValueError('No exact private IPv4 address supplied.')
    address = ipaddress.IPv4Address(host)
    if not address.is_loopback and not any(address in net for net in NETWORKS[route]):
        raise ValueError(f'Bind the {route} route to its exact private IPv4 address.')
    return str(address)


def read_saved(folder, spec):
    path = folder / 'decisions.json'
    receipt = folder / 'saved_receipt.json'
    if receipt.exists():
        # The receipt is the commit point. Its verified raw export can restore
        # normalized bytes if the process stopped before materializing them.
        saved_receipt = read(receipt)
        decisions = verify_receipt(folder, spec, saved_receipt)
        expected = saved_receipt['normalized_sha256']
        if not path.exists() or sha(path) != expected:
            atomic_put(path, decisions)
        return decisions, f'"{expected}"'
    if path.exists():
        return normalize_page(read(path), spec), f'"{sha(path)}"'
    return None, NO_SAVE


def bundle_handler(root, manifest, token):
    pages = {page['name']: page for page in manifest['pages']}
    base = '/r/' + token + '/'
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, body, kind='application/json', **headers):
            data = body.encode() if isinstance(body, str) else body
            self.send_response(status)
            self.send_header('Content-Type', kind + '; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            for name, value in headers.items():
                self.send_header(name.replace('_', '-'), value)
            self.end_headers()
            self.wfile.write(data)

        def error(self, status, message):
            self.send(status, json.dumps({'error': message}))

        def route(self):
            path = unquote(urlsplit(self.path).path)
            return path[len(base):].split('/') if path.startswith(base) else None

        def do_GET(self):
            parts = self.route()
            if parts is None:
                return self.error(404, 'Not found')
            try:
                with lock:
                    if parts in ([''], ['index.html']):
                        rows = []
                        for page in pages.values():
                            folder, spec, _ = load_page(root, page)
                            saved, _ = read_saved(folder, spec)
                            status = f'{saved["decided"]}/{len(page["items"])} saved' if saved else 'Not saved'
                            rows.append(f'<li><a href="{page["name"]}/review.html">{html.escape(page["name"])} · {len(page["items"])} items</a> — {html.escape(status)}</li>')
                        title = html.escape(manifest['title'])
                        index = f'<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><body style="font:18px/1.6 system-ui;max-width:900px;margin:30px auto;padding:16px"><h1>{title}</h1><p>Save each page before navigating.</p><ol>{"".join(rows)}</ol></body>'
                        digest_header = sha(root / 'bundle.json')
                        revision = None
                    elif len(parts) == 2 and parts[0] in pages and parts[1] in ('', 'review.html'):
                        folder, spec, _ = load_page(root, pages[parts[0]])
                        frozen_html = (folder / 'review.html').read_bytes()
                        digest_header = hashlib.sha256(frozen_html).hexdigest()
                        if digest_header != pages[parts[0]]['files']['review.html']:
                            raise ValueError('Frozen review HTML changed during serving.')
                        saved, revision = read_saved(folder, spec)
                        bootstrap = SAVE_BOOTSTRAP.replace('__REVISION__', safe_json(revision))
                        index = frozen_html.decode().replace('</head>', bootstrap + '</head>', 1)
                        if saved is not None:
                            restore = '<script type="application/json" id="review-saved">' + safe_json(saved) + '</script><script>restoreReview(JSON.parse(document.getElementById("review-saved").textContent));</script>'
                            index = index.replace('</body>', restore + '</body>', 1)
                    else:
                        return self.error(404, 'Not found')

                headers = {'X_Review_Frozen_Digest': digest_header}
                if revision is not None:
                    headers['ETag'] = revision
                self.send(200, index, 'text/html', **headers)
            except (ValueError, OSError, KeyError) as exc:
                self.error(409, str(exc))

        def do_PUT(self):
            parts = self.route()
            if not parts or len(parts) != 2 or parts[0] not in pages or parts[1] != 'decisions':
                return self.error(404, 'Not found')
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= MAX_BODY:
                    return self.error(413, 'Invalid decision payload length')
                raw_export = self.rfile.read(length)
                payload = json.loads(raw_export)
                with lock:
                    folder, spec, _ = load_page(root, pages[parts[0]])
                    current = folder / 'decisions.json'
                    out = normalize_page(payload, spec)
                    previous, revision = read_saved(folder, spec)
                    requested = self.headers.get('If-Match')
                    if requested != revision and (previous is not None or requested is not None):
                        return self.error(409, 'The saved revision changed. Reload before editing again.')

                    history = folder / 'saved_exports'
                    history.mkdir(exist_ok=True)
                    if previous is not None:
                        archive = history / (digest(previous) + '.json')
                        if not archive.exists():
                            put(archive, previous)
                    raw_hash = hashlib.sha256(raw_export).hexdigest()
                    raw_path = history / (raw_hash + '.json')
                    if not raw_path.exists():
                        temp_path = raw_path.with_suffix('.tmp')
                        temp_path.write_bytes(raw_export)
                        temp_path.replace(raw_path)
                    normalized_hash = hashlib.sha256(json_bytes(out)).hexdigest()
                    atomic_put(folder / 'saved_receipt.json', {
                        'raw_export_sha256': raw_hash,
                        'raw_export_file': str(raw_path.relative_to(folder)),
                        'normalized_sha256': normalized_hash,
                    })
                    atomic_put(current, out)
                self.send(200, json.dumps({'saved': True, 'decided': out['decided']}), ETag=f'"{normalized_hash}"')
            except (ValueError, UnicodeError, KeyError, OSError) as exc:
                self.error(422, str(exc))

    return Handler


def make_server(bundle, host, port, token):
    """Build a single review listener (also used by existing fixture callers)."""
    root, manifest = load_bundle(bundle)
    return ThreadingHTTPServer((private_host('tailscale', host), port), bundle_handler(root, manifest, token))


def verify_address(host, port, path, expected_digest, *, is_page):
    connection = HTTPConnection(host, port, timeout=5)
    try:
        connection.request('GET', path)
        response = connection.getresponse()
        body = response.read()
        if (
            response.status != 200
            or response.headers.get('X-Review-Frozen-Digest') != expected_digest
            or (is_page and b'<meta name="codex-review-save" content="enabled">' not in body)
        ):
            raise ValueError(f'The exact review page did not verify (HTTP {response.status}).')
    finally:
        connection.close()


@contextlib.contextmanager
def serve_routes(bundle, bindings, port, token, target):
    root, manifest = load_bundle(bundle)
    targets = {
        f'{page["name"]}/review.html': page['files']['review.html']
        for page in manifest['pages']
    }
    targets['index.html'] = sha(root / 'bundle.json')
    if target not in targets:
        raise ValueError('Choose index.html or an exact page from this bundle.')
    handler = bundle_handler(root, manifest, token)
    route_path = f'/r/{token}/{target}'
    urls = {}
    failures = {}
    with contextlib.ExitStack() as cleanup:
        for route, binding in bindings.items():
            try:
                host = private_host(route, binding)
                server = ThreadingHTTPServer((host, port), handler)
            except (ValueError, OSError) as exc:
                failures[route] = str(exc)
                continue

            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()

            def close_server(server=server, worker=worker):
                server.shutdown()
                server.server_close()
                worker.join()

            try:
                verify_address(host, server.server_port, route_path, targets[target], is_page=target != 'index.html')
            except (ValueError, OSError, HTTPException) as exc:
                close_server()
                failures[route] = str(exc)
            else:
                cleanup.callback(close_server)
                urls[route] = f'http://{host}:{server.server_port}{route_path}'
        yield urls, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--host', help='Exact Tailscale IPv4 address')
    parser.add_argument('--lan-host', help='Exact private LAN IPv4 address for the dual profile')
    parser.add_argument('--profile', choices=('tailscale', 'dual'), default='tailscale')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--page', help='Exact page path in the bundle, or index.html')
    parser.add_argument('--state', type=Path)
    args = parser.parse_args()
    if args.lan_host and args.profile != 'dual':
        parser.error('--lan-host requires --profile dual.')
    root, manifest = load_bundle(args.bundle)
    state = args.state or Path.home() / '.local/state/review-pages' / (digest(str(root))[:16] + '.json')
    state = state.expanduser().resolve()
    git_markers = [parent / '.git' for parent in state.parents]
    if state == root or root in state.parents or any(
        marker.is_file() or (marker / 'HEAD').is_file() for marker in git_markers
    ):
        parser.error('Keep capability state outside the review bundle and Git worktrees.')

    bindings = {'tailscale': args.host}
    if args.profile == 'dual':
        bindings['lan'] = args.lan_host
    target = args.page or f'{manifest["pages"][0]["name"]}/review.html'
    state.parent.mkdir(parents=True, exist_ok=True)
    try:
        with state.with_suffix(state.suffix + '.lock').open('a') as runtime_lock:
            try:
                fcntl.flock(runtime_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                parser.error('A review service already owns this capability state.')
            if state.exists():
                config = read(state)
                if config['bundle'] != str(root):
                    parser.error('Capability state belongs to another bundle.')
                token = config['token']
            else:
                token = secrets.token_urlsafe(24)
                atomic_put(state, {'bundle': str(root), 'token': token})
                state.chmod(0o600)
            with serve_routes(root, bindings, args.port, token, target) as (urls, failures):
                print(json.dumps({'verified_urls': urls, 'unavailable': failures}), flush=True)
                if not urls:
                    return 1
                threading.Event().wait()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
