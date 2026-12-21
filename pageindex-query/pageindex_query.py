#!/usr/bin/env python3
"""Query a PageIndex document from the command line.

Retrieval is tree-based (no embeddings); the chat model reasons over the
tree and fetches only the sections it needs.

Examples:
    pageindex-query.py --doc mydoc "Where is the secret door?"
    pageindex-query.py --doc mydoc --tree                          # print the section tree
    pageindex-query.py --doc mydoc --tree "Chapter 3"              # search titles
    pageindex-query.py --doc mydoc --show "K15. Chapel"            # print one section's text
    echo "who is the villain?" | pageindex-query.py --doc mydoc -  # question from stdin

Env overrides:
    PI_STORE   store dir   (default ~/src/PageIndex/results/store)
    PI_DOC     doc id      (default: first doc in store)
    PI_API     API endpoint (default http://192.168.1.147:8001/v1)
    PI_MODEL   model name    (default openai/qwen3.8-flash-next; auto-falls
                               back to whatever the endpoint actually serves.
                               Non-openai provider prefixes such as
                               anthropic/... skip PI_API and go to that
                               provider via LiteLLM, using its *_API_KEY.)
    PI_MAX_TURNS agent turn cap (default 30; large docs can burn
                               through the library default of 10)

    --opus     shortcut for --model anthropic/claude-opus-5-5
"""
import argparse
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.expanduser('~/src/PageIndex'))

DEFAULTS = dict(
    store=os.environ.get('PI_STORE', os.path.expanduser('~/src/PageIndex/results/store')),
    doc=None,  # will be resolved to first available doc
    base_url=os.environ.get('PI_API', 'http://192.168.1.147:8001/v1'),
    model=os.environ.get('PI_MODEL', 'openai/qwen3.8-flash-next'),
)

# inkling-2-mini (custom / vLLM backend) needs thinking off: no
# chat_template_kwargs.enable_thinking and no <|content_thinking|> token.
INKLING_EXTRA_BODY = {
    "chat_template_kwargs": {"enable_thinking": False},
    "bad_words": ["<|content_thinking|>"],
}


def extra_body_for(model):
    if "inkling" in model.lower():
        # fresh containers every call — callers may mutate the result
        return {
            "chat_template_kwargs": {"enable_thinking": False},
            "bad_words": ["<|content_thinking|>"],
        }
    return None


def _served_models(base_url, timeout=5):
    """Return the list of model ids the endpoint currently serves, or []."""
    url = base_url.rstrip('/') + '/models'
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            data = json.loads(resp.read().decode())
        return [m['id'] for m in data.get('data', []) if m.get('id')]
    except Exception:
        return []


OPUS_MODEL = 'anthropic/claude-opus-5-5'


def is_local_model(model):
    """True if the model should go to the local OpenAI-compatible endpoint.

    Bare names and 'openai/...' names target PI_API. Any other provider
    prefix (anthropic/, openrouter/, gemini/, ...) is routed natively by
    LiteLLM, which reads that provider's API key from the environment
    (e.g. ANTHROPIC_API_KEY).
    """
    m = model.removeprefix('litellm/')
    return '/' not in m or m.startswith('openai/')


def resolve_model(args):
    """If the configured model isn't served, fall back to one that is.

    Only applies to local-endpoint models; remote providers are used as-is.
    Memoized per-args so the note is printed once, not once per call site.
    """
    cache = getattr(args, '_resolved_model', None)
    if cache is not None:
        return cache
    if not is_local_model(args.model):
        args._resolved_model = args.model
        return args.model
    wanted = args.model.split('/')[-1]
    served = _served_models(args.base_url)
    if not served or wanted in served:
        resolved = args.model
    else:
        pick = served[0]
        print(f"note: {wanted!r} not served by {args.base_url}; "
              f"using {pick!r} (available: {', '.join(served)})", file=sys.stderr)
        resolved = f"openai/{pick}"
    args._resolved_model = resolved
    return resolved


def client(args, need_model=False):
    from pageindex import PageIndexLocalClient
    model = resolve_model(args) if need_model else args.model
    backend = None
    if is_local_model(model):
        backend = {'base_url': args.base_url, 'api_key': 'none'}
    else:
        provider = model.removeprefix('litellm/').split('/', 1)[0]
        env_key = f"{provider.upper()}_API_KEY"
        if need_model and not os.environ.get(env_key):
            sys.exit(f"{model!r} needs {env_key} in the environment")
    return PageIndexLocalClient(storage_path=args.store, chat_model=model,
                                chat_backend=backend)


def get_tree(c, doc):
    return c.get_tree(doc)['result']


def flatten(nodes, out, depth=0):
    for n in nodes:
        out.append((depth, n))
        flatten(n.get('nodes') or [], out, depth + 1)
    return out


def do_stores():
    import json as _json
    root = os.path.expanduser('~/src/PageIndex')
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        if 'manifest.json' in filenames:
            mpath = os.path.join(dirpath, 'manifest.json')
            try:
                docs = _json.load(open(mpath)).get('docs', {})
            except Exception as e:
                print(f"{dirpath}  (unreadable manifest: {e})")
                continue
            found.append((dirpath, docs))
    if not found:
        print(f"no PageIndex stores found under {root}")
    for path, docs in sorted(found):
        print(f"{path}  ({len(docs)} docs)")
        for d in docs.values():
            print(f"  {d['id']:<20} pages={d.get('pageNum')!s:<6} status={d.get('status')} created={d.get('createdAt','')[:10]}")

def do_docs(args):
    import json as _json
    manifest=os.path.join(args.store,'manifest.json')
    try:
        docs=_json.load(open(manifest)).get('docs',{})
    except Exception as e:
        sys.exit(f'cannot read manifest {manifest}: {e}')
    for d in docs.values():
        print(f"{d['id']:<20} pages={d.get('pageNum')!s:<6} status={d.get('status')} created={d.get('createdAt','')[:10]}")
    print(f"\n{len(docs)} docs in {args.store}")


def resolve_doc(args):
    """Resolve --doc: use explicit value, or PI_DOC env, or first doc in store."""
    if args.doc:
        return args.doc
    env_doc = os.environ.get('PI_DOC')
    if env_doc:
        return env_doc
    # Fall back to first doc in store
    manifest = os.path.join(args.store, 'manifest.json')
    try:
        docs = json.load(open(manifest)).get('docs', {})
        if docs:
            first_id = next(iter(docs.keys()))
            print(f"note: no --doc specified, using first doc '{first_id}'", file=sys.stderr)
            return first_id
    except Exception:
        pass
    sys.exit("no --doc specified and no docs found in store; use --docs to list")


def do_tree(args):
    doc = resolve_doc(args)
    tree = get_tree(client(args), doc)
    rows = flatten(tree, [])
    if args.filter:
        needle = args.filter.lower()
        keep = set()
        for i, (d, n) in enumerate(rows):
            if needle in (n.get('title') or '').lower():
                keep.add(i)                                  # the match
                want = d - 1
                for j in range(i - 1, -1, -1):               # chain of ancestors
                    if want < 0:
                        break
                    if rows[j][0] == want:
                        keep.add(j)
                        want -= 1
                for j in range(i + 1, len(rows)):            # descendants
                    if rows[j][0] <= d:
                        break
                    keep.add(j)
        rows = [r for i, r in enumerate(rows) if i in keep]
    for d, n in rows:
        print(f"{'  ' * d}{n.get('title', '?')}  [{n.get('node_id')}]")
    print(f"\n{len(rows)} sections shown "
          f"(store: {args.store}, doc: {doc})")


def do_show(args):
    doc = resolve_doc(args)
    tree = get_tree(client(args), doc)
    rows = flatten(tree, [])
    hit = args.filter.lower()
    matches = [(d, n) for d, n in rows if hit in (n.get('title') or '').lower()]
    if not matches:
        sys.exit(f"no section matches {args.filter!r}; try: pageindex-query.py --doc {doc} --tree {args.filter!r}")
    for d, n in matches:
        print('=' * 70)
        print(n.get('title'), f"[{n.get('node_id')}]")
        print('=' * 70)
        print(n.get('text', '').strip())
        print()


def do_ask(args):
    doc = resolve_doc(args)
    question = args.question
    if question is None or question == '-':
        question = sys.stdin.read().strip()
    if not question:
        sys.exit('empty question')
    c = client(args, need_model=True)
    ab = extra_body_for(args._resolved_model or args.model)
    try:
        print(c.chat(question, doc_id=doc, max_turns=args.max_turns,
                     extra_body=ab))
    except Exception as e:
        sys.exit(f"query failed: {e.__class__.__name__}: {e}")


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='Discovery: --stores (find stores), --docs (list docs in a store), --tree [filter] (section tree), --show TITLE (print a section).')
    ap.add_argument('question', nargs='?', default=None,
                    help='question to ask, or - to read stdin')
    ap.add_argument('--docs', action='store_true', help='list indexed docs')
    ap.add_argument('--stores', action='store_true', help='list stores found under ~/src/PageIndex')
    ap.add_argument('--tree', action='store_true', help='list section tree')
    ap.add_argument('--show', metavar='TITLE', help='print a section text')
    ap.add_argument('--filter', help='title substring for --tree')
    ap.add_argument('--store', default=DEFAULTS['store'])
    ap.add_argument('--doc', default=None, help='doc id (default: PI_DOC env or first in store)')
    ap.add_argument('--base-url', default=DEFAULTS['base_url'])
    ap.add_argument('--model', default=DEFAULTS['model'],
                    help="model id; 'openai/...' or bare -> local PI_API endpoint, "
                         "other provider prefixes (e.g. anthropic/...) -> that "
                         "provider via LiteLLM using its *_API_KEY env var")
    ap.add_argument('--opus', action='store_true',
                    help=f'shortcut for --model {OPUS_MODEL} (needs ANTHROPIC_API_KEY)')
    ap.add_argument('--max-turns', type=int,
                    default=int(os.environ.get('PI_MAX_TURNS', 30)),
                    help='agent turn cap for the chat (library default 10; '
                         'big docs need more, default %(default)s)')
    args = ap.parse_args()
    if args.opus:
        args.model = OPUS_MODEL

    if args.stores:
        do_stores()
    elif args.docs:
        do_docs(args)
    elif args.tree:
        if args.question and not args.filter:
            args.filter = args.question
        do_tree(args)
    elif args.show:
        args.filter = args.show
        do_show(args)
    else:
        if args.question is None and sys.stdin.isatty():
            ap.error('no question (give one, pipe it in, or use --tree/--show)')
        do_ask(args)


if __name__ == '__main__':
    main()