#!/usr/bin/env python3
"""Replay saved review pages from disk or a Git tree without applying decisions."""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path, PurePosixPath

from common import load_bundle, load_page, normalize_page, put, read, receipt_path, sha, verify_receipt

RECEIPT = 'saved_receipt.json'
CURRENT = 'decisions.json'
ROOT_FILES = ('index.html', 'source_items.json', 'source_map.json', 'source_scores.json')
CAPABILITY_URL = re.compile(rb'''https?://[^\s"'<>/]+/r/[A-Za-z0-9_-]{24,}/''')


def collect(bundle):
    root, manifest = load_bundle(bundle)
    result = {
        'reviewId': manifest['reviewId'],
        'total': manifest['total'],
        'bundle_manifest_sha256': sha(root / 'bundle.json'),
        'decisions': {},
        'notes': {},
        'picks': {},
        'discuss': [],
        'unmarked': [],
        'missing_pages': [],
        'provenance': [],
        'scope_map': {},
    }
    review_ids = set()
    item_ids = set()
    for page in manifest['pages']:
        folder, spec, mapping = load_page(root, page)
        ids = [item['id'] for item in spec['items']]
        if (
            page['reviewId'] != spec['reviewId']
            or spec['reviewId'] in review_ids
            or page['items'] != ids
            or set(ids) != set(mapping)
            or len(ids) != len(set(ids))
            or item_ids.intersection(ids)
        ):
            raise ValueError(f'{page["name"]}: manifest, items, and scope map disagree.')
        review_ids.add(spec['reviewId'])
        item_ids.update(ids)
        result['scope_map'].update(mapping)

        path = folder / CURRENT
        receipt = folder / RECEIPT
        if not path.exists():
            if receipt.exists():
                raise ValueError(f'{page["name"]}: saved receipt has no decisions file.')
            result['missing_pages'].append(page['name'])
            result['unmarked'] += page['items']
            continue
        decisions = normalize_page(read(path), spec)
        for key in ('decisions', 'notes', 'picks'):
            result[key].update(decisions.get(key, {}))
        result['discuss'] += decisions['discuss']
        result['unmarked'] += decisions['unmarked']
        proof = {
            'page': page['name'],
            'reviewId': decisions['reviewId'],
            'savedAt': decisions['savedAt'],
            'decisions_sha256': sha(path),
            'frozen_files': page['files'],
        }
        if receipt.exists():
            saved = read(receipt)
            if (
                verify_receipt(folder, spec, saved) != decisions
                or proof['decisions_sha256'] != saved['normalized_sha256']
            ):
                raise ValueError(f'{page["name"]}: raw export or decisions do not match the saved receipt.')
            proof['raw_export_sha256'] = saved['raw_export_sha256']
            proof['saved_receipt_sha256'] = sha(receipt)
        result['provenance'].append(proof)

    if len(item_ids) != manifest['total']:
        raise ValueError('The declared review pages do not cover the manifest total.')
    result['needs_discussion'] = bool(result['discuss'])
    result['all_marked'] = not result['missing_pages'] and not result['unmarked']
    result['ready_for_owner_review'] = result['all_marked'] and not result['needs_discussion']
    result['note_item_ids'] = list(result['notes'])
    return result


def tree_path(path):
    candidate = PurePosixPath(path)
    if (
        not candidate.parts
        or candidate.is_absolute()
        or any(part in ('..', '.git') for part in candidate.parts)
        or '\\' in path
    ):
        raise ValueError(f'Choose a repository-relative bundle path: {path}')
    return candidate


def file_name(value):
    if not isinstance(value, str) or not value or '/' in value or value.startswith('.') or '\\' in value:
        raise ValueError(f'Invalid frozen artifact name: {value!r}')
    return value


def collect_tree(repo, tree, bundle, expected=None):
    """Verify and replay bytes from an immutable candidate tree."""
    directory = tree_path(bundle)

    def git(*args):
        try:
            return subprocess.check_output(
                ['git', '-C', str(repo), '--literal-pathspecs', *args],
                stderr=subprocess.PIPE,
            )
        except subprocess.CalledProcessError as exc:
            raise ValueError(f'Git {args[0]} failed: {exc.stderr.decode(errors="replace").strip()}') from exc

    tree_id = git('rev-parse', '--verify', '--end-of-options', f'{tree}^{{tree}}').decode().strip()
    entries = {}
    for record in git('ls-tree', '-r', '-z', '--full-tree', tree_id, '--', str(directory)).split(b'\0'):
        if not record:
            continue
        metadata, full_name = record.split(b'\t', 1)
        mode, kind, oid = metadata.decode().split()
        relative = PurePosixPath(full_name.decode()).relative_to(directory)
        name = relative.as_posix()
        if kind != 'blob' or mode not in ('100644', '100755'):
            raise ValueError(f'Expected regular Git blob for {name} in {tree_id}.')
        entries[name] = oid

    with tempfile.TemporaryDirectory(prefix='review-tree-') as temp:
        root = Path(temp)
        used = set()

        def materialize(name, *, artifact_hash=None):
            if name not in entries:
                raise ValueError(f'Missing {name} in candidate Git tree {tree_id}.')
            data = git('cat-file', 'blob', entries[name])
            if artifact_hash is not None and hashlib.sha256(data).hexdigest() != artifact_hash:
                raise ValueError(f'Frozen review artifact changed: {name}')
            if CAPABILITY_URL.search(data):
                raise ValueError(f'Private capability URL in candidate review evidence: {name}')
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            used.add(name)
            return path

        manifest = read(materialize('bundle.json'))
        for name in ROOT_FILES:
            if name in entries:
                materialize(name)

        for page in manifest['pages']:
            name = file_name(page['name'])
            files = page['files']
            if not {'review_items.json', 'review_map.json'} <= files.keys():
                raise ValueError(f'{name}: manifest must hash the review items and scope map.')
            for filename, expected_hash in files.items():
                materialize(f'{name}/{file_name(filename)}', artifact_hash=expected_hash)
            receipt = f'{name}/{RECEIPT}'
            current = f'{name}/{CURRENT}'
            if current in entries:
                materialize(current)
            if receipt in entries:
                saved = read(materialize(receipt))
                materialize(f'{name}/{receipt_path(saved)}')

        extras = entries.keys() - used
        if extras:
            raise ValueError('Files outside the review evidence allowlist: ' + ', '.join(sorted(extras)))
        result = collect(root)
    if expected is not None and result != expected:
        raise ValueError('Candidate Git tree replay differs from the expected decisions or provenance.')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, required=True, help='Bundle directory (repo-relative with --tree)')
    parser.add_argument('--out', type=Path)
    parser.add_argument('--repo', type=Path, default=Path.cwd(), help='Repository containing the candidate Git tree')
    parser.add_argument('--tree', help='Replay a Git commit/tree instead of working-copy files')
    parser.add_argument('--expected', type=Path, help='Previously collected decisions and provenance to compare')
    args = parser.parse_args()
    try:
        expected = read(args.expected) if args.expected else None
        if args.tree:
            result = collect_tree(args.repo, args.tree, args.bundle.as_posix(), expected)
        else:
            if args.expected:
                parser.error('--expected requires a candidate --tree')
            result = collect(args.bundle)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))

    if args.out:
        put(args.out, result)
    keys = ('total', 'all_marked', 'needs_discussion', 'missing_pages', 'unmarked', 'note_item_ids')
    print(json.dumps(result if not args.out else {key: result[key] for key in keys}, indent=2))


if __name__ == '__main__':
    main()
