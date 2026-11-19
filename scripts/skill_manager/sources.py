"""Verify recorded community revisions and review receipts."""
from pathlib import Path

from . import catalog, upstream
from .common import Problem, digest, read_json, snapshot


def validate_sources(repo, cache, allow_local=False, previous_locks=None):
    repo = Path(repo)
    locks = read_json(repo / 'inventory/source-lock.json', {'version': 1, 'sources': {}})['sources']
    for entry in catalog.active_entries(repo).values():
        if entry['origin'] != 'community-origin':
            continue
        maintained_upstream = entry['maintenance'] == 'community-maintained'
        if maintained_upstream and len(entry['upstreams']) != 1:
            raise Problem('Community-maintained packages require one canonical source')
        for source in entry['upstreams']:
            key = upstream.source_key(entry['id'], source)
            lock = locks.get(key)
            if not lock:
                if maintained_upstream:
                    raise Problem(f'{entry["id"]}: establish its verified source baseline before publishing')
                continue
            if lock.get('policy_digest') != upstream.policy_fingerprint(entry):
                raise Problem(f'{entry["id"]}: source policy changed without baseline reconciliation')
            # A cached payload alone cannot prove the claimed Git revision.
            _, verified = upstream.normalized_source(entry, source, cache, allow_local, lock['baseline_commit'])
            if digest(verified) != lock['baseline_digest']:
                raise Problem(f'{entry["id"]}: claimed source revision does not match its payload digest')
            if maintained_upstream:
                if upstream.payload(snapshot(repo / entry['path'])) != verified:
                    raise Problem(f'{entry["id"]}: unexplained edits to community-maintained content')
                continue
            previous = (previous_locks or {}).get(key)
            advanced = previous and any(previous.get(field) != lock.get(field)
                                        for field in ('baseline_commit', 'baseline_digest'))
            receipt_id = lock.get('last_review')
            if advanced and not receipt_id:
                raise Problem(f'{entry["id"]}: advanced baseline requires a committed review receipt')
            if receipt_id:
                if not upstream.re_id(receipt_id):
                    raise Problem('Invalid review receipt ID')
                receipt = read_json(repo / 'inventory/upstream-reviews' / (receipt_id + '.json'))
                if (receipt.get('skill'), receipt.get('source'), receipt.get('after_digest')) != (
                        entry['id'], source['id'], lock.get('local_digest')):
                    raise Problem(f'{entry["id"]}: review receipt does not match source lock')
                if advanced and (not receipt.get('complete') or receipt.get('upstream_commit') != lock['baseline_commit']):
                    raise Problem(f'{entry["id"]}: baseline advancement requires a complete matching review')
