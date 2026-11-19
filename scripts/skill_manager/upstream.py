"""Refresh untouched upstream packages or prepare explicit three-way reviews."""
from __future__ import annotations

import base64
import json
from pathlib import Path
import tempfile

import yaml

from . import catalog
from .common import (Problem, digest, fetch_source, inside, materialize, read_json,
                     replace_package, snapshot, text_patch, write_json)


def portable(files, name):
    """Versioned metadata-only adaptation; preserve instruction bodies and all assets."""
    record = files.get('SKILL.md')
    if not record or record['mode'] not in {'100644', '100755'}:
        raise Problem('Package must contain a regular SKILL.md')
    text = base64.b64decode(record['data'], validate=True).decode().replace('\r\n', '\n').replace('\r', '\n')
    data, body = catalog.parse_frontmatter(text, f'{name}/SKILL.md')
    data['name'] = name
    extra = {}
    for key in list(data):
        if key not in catalog.FIELDS:
            extra[key] = data.pop(key)
    metadata = data.get('metadata', {})
    if not isinstance(metadata, dict):
        raise Problem('Cannot normalize non-mapping metadata')
    for key, value in extra.items():
        metadata['legacy-' + key] = value
    if metadata:
        data['metadata'] = {str(k): v if isinstance(v, str) else json.dumps(v, default=str, ensure_ascii=False)
                            for k, v in metadata.items()}
    if isinstance(data.get('allowed-tools'), list):
        data['allowed-tools'] = ' '.join(str(x) for x in data['allowed-tools'])
    elif isinstance(data.get('allowed-tools'), str):
        data['allowed-tools'] = data['allowed-tools'].replace(', ', ' ')
    text = '---\n' + yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=1000) + '---\n' + body
    return {**files, 'SKILL.md': {**record, 'data': base64.b64encode(text.encode()).decode()}}


def payload(files):
    # Placeholder scaffolds are repository bookkeeping, not upstream behavior.
    return {k: v for k, v in files.items() if not k.endswith('/.gitkeep')}


def source_key(identifier, source):
    return identifier + ':' + source['id']


def policy_fingerprint(entry):
    return digest(entry)


def normalized_source(entry, source, cache, allow_local=False, revision=None):
    commit, raw = fetch_source(source, Path(cache) / 'git', allow_local, revision)
    files = portable(raw, Path(entry['path']).name) if entry.get('normalization') == 'agent-skills-v1' else raw
    files = payload(files)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / Path(entry['path']).name
        materialize(root, files)
        issues = catalog.format_errors(root / 'SKILL.md')
        if issues:
            raise Problem('Upstream format errors: ' + '; '.join(issues))
    write_json(Path(cache) / 'snapshots' / (digest(files) + '.json'), files)
    return commit, files


def baseline(entry, source, lock, cache, allow_local=False):
    saved = Path(cache) / 'snapshots' / (lock['baseline_digest'] + '.json')
    if saved.exists():
        files = read_json(saved)
    else:
        _, files = normalized_source(entry, source, cache, allow_local, lock['baseline_commit'])
    if digest(files) != lock['baseline_digest']:
        raise Problem('Upstream baseline or packaging mapping changed; reconcile before pulling')
    return files


def text_diff(before, after, name):
    patch = text_patch(before, after, 'baseline/' + name, 'new/' + name)
    return patch.get('patch', patch.get('detail', ''))


def changes(base, local, remote):
    result = []
    for name in sorted(set(base) | set(local) | set(remote)):
        b, l, u = base.get(name), local.get(name), remote.get(name)
        if b == u:
            if l != b:
                result.append({'path': name, 'kind': 'local-only', 'id': digest([name, b, u]),
                               'local_diff': text_diff(b, l, name), 'upstream_diff': ''})
            continue
        kind = 'already-applied' if l == u else 'upstream-only' if l == b else 'overlap'
        result.append({'path': name, 'kind': kind, 'id': digest([name, b, u]),
                       'upstream_diff': text_diff(b, u, name), 'local_diff': text_diff(b, l, name)})
    return result


def save_review(repo, entry, source, lock, base, local, remote, commit, review_repo=None):
    previous = {}
    if lock.get('last_review'):
        receipt = read_json(Path(repo) / 'inventory/upstream-reviews' / (lock['last_review'] + '.json'), {})
        for decision in receipt.get('decisions', []):
            if decision['action'] != 'defer' and decision.get('result_digest') == digest(local.get(decision['path'])):
                previous[decision['id']] = decision['action']
    record = {'version': 1, 'skill': entry['id'], 'source': source['id'], 'previous_decisions': previous,
              'policy_digest': policy_fingerprint(entry), 'baseline_lock_digest': digest(lock),
              'base': base, 'local': local, 'upstream': remote, 'upstream_commit': commit,
              'local_digest': digest(local), 'changes': changes(base, local, remote)}
    review_id = digest(record)[:24]
    root = Path(review_repo or repo) / '.skillsctl/reviews' / review_id
    if not (root / 'review.json').exists():
        write_json(root / 'review.json', record)
        candidate = dict(local)
        for item in record['changes']:
            if item['kind'] == 'upstream-only':
                name = item['path']
                if name in remote:
                    candidate[name] = remote[name]
                else:
                    candidate.pop(name, None)
        materialize(root / 'candidate', candidate)
        write_json(root / 'decisions.example.json', {
            item['id']: {'action': previous.get(item['id'], 'defer')} for item in record['changes'] if item['kind'] != 'local-only'})
        report = ['# Upstream review', '', f'Skill: `{entry["id"]}`', f'Upstream: `{commit}`', '',
                  'Candidate contains non-overlapping upstream changes for inspection only.',
                  'Canonical files are unchanged. Choose accept, reject, modify, or defer per file.', '']
        for item in record['changes']:
            report.extend([f'## {item["path"]}: {item["kind"]}', '', f'Decision ID: `{item["id"]}`', '',
                           'Upstream changes:', '```diff', item['upstream_diff'], '```',
                           'Our changes:', '```diff', item['local_diff'], '```', ''])
        (root / 'overview.md').write_text('\n'.join(report))
    return {'skill': entry['id'], 'mode': 'review', 'review_id': review_id,
            'overview': str(root / 'overview.md'), 'changes': [{k: v for k, v in x.items() if not k.endswith('_diff')} for x in record['changes']]}


def publish_package(repo, entry, files, lock_data, receipts=None):
    """Keep the source lock and canonical payload together, restoring both on failure."""
    root = Path(repo)
    target = inside(root, entry['path'])
    old = snapshot(target)
    lock_path = root / 'inventory/source-lock.json'
    old_lock = read_json(lock_path, {'version': 1, 'sources': {}})
    replace_package(target, files)
    try:
        # Validate whole catalog before publishing source state.
        catalog.require_valid(root, allow_local=True)
        write_json(lock_path, lock_data)
        if receipts:
            write_json(root / 'inventory/upstream-reviews' / (receipts['id'] + '.json'), receipts)
    except Exception:
        replace_package(target, old)
        write_json(lock_path, old_lock)
        raise


def apply_review(repo, review_id, decisions_file):
    if not re_id(review_id):
        raise Problem('Invalid review ID')
    root = Path(repo) / '.skillsctl/reviews' / review_id
    review = read_json(root / 'review.json')
    entry = catalog.entries(repo)[review['skill']]
    if entry['maintenance'] != 'self-maintained' or policy_fingerprint(entry) != review['policy_digest']:
        raise Problem('Stale review: maintenance/source policy changed')
    locks = read_json(Path(repo) / 'inventory/source-lock.json')
    key = review['skill'] + ':' + review['source']
    lock = locks['sources'][key]
    if digest(lock) != review['baseline_lock_digest']:
        raise Problem('Stale review: baseline changed')
    current = payload(snapshot(inside(repo, entry['path'])))
    if digest(current) != review['local_digest']:
        raise Problem('Stale review: local content changed; pull again')
    decisions = read_json(decisions_file)
    expected = {x['id'] for x in review['changes'] if x['kind'] != 'local-only'}
    if set(decisions) - expected:
        raise Problem('Decisions contain unknown change IDs')
    result = dict(current)
    recorded = []
    pending = False
    for change in review['changes']:
        if change['kind'] == 'local-only':
            continue
        choice = decisions.get(change['id'], {'action': review.get('previous_decisions', {}).get(change['id'], 'defer')})
        action = choice.get('action')
        name = change['path']
        if action == 'accept':
            if name in review['upstream']:
                result[name] = review['upstream'][name]
            else:
                result.pop(name, None)
        elif action == 'modify' and change['id'] not in decisions:
            pass
        elif action == 'modify':
            candidate_path = inside(root / 'candidate', name)
            if not candidate_path.is_file() or candidate_path.is_symlink():
                raise Problem(f'Modified candidate must be a regular file: {name}')
            result[name] = {'mode': '100755' if candidate_path.stat().st_mode & 0o111 else '100644',
                            'data': base64.b64encode(candidate_path.read_bytes()).decode()}
        elif action == 'defer':
            pending = True
        elif action != 'reject':
            raise Problem(f'Invalid review decision: {action}')
        recorded.append({'id': change['id'], 'path': name, 'action': action, 'result_digest': digest(result.get(name))})
    updated = {**lock, 'last_review': review_id, 'local_digest': digest(result)}
    if not pending:
        updated.update(baseline_commit=review['upstream_commit'], baseline_digest=digest(review['upstream']))
    locks['sources'][key] = updated
    receipt = {'id': review_id, 'skill': review['skill'], 'source': review['source'],
               'upstream_commit': review['upstream_commit'], 'before_digest': digest(current),
               'after_digest': digest(result), 'complete': not pending, 'decisions': recorded}
    publish_package(repo, entry, result, locks, receipt)
    return receipt


def re_id(value):
    return len(value) == 24 and all(c in '0123456789abcdef' for c in value)


def set_maintenance(repo, identifier, maintenance, cache, allow_local=False):
    policy = catalog.policy(repo)
    entry = next((e for e in policy['skills'] if e['id'] == identifier), None)
    if not entry:
        raise Problem(f'Unknown skill: {identifier}')
    if entry.get('origin') != 'community-origin' and maintenance != 'self-maintained':
        raise Problem('Only community-origin skills can be community-maintained')
    if entry.get('maintenance') == maintenance:
        return {'skill': identifier, 'status': 'unchanged'}
    locks_path = Path(repo) / 'inventory/source-lock.json'
    locks = read_json(locks_path, {'version': 1, 'sources': {}})
    original_policy = json.loads(json.dumps(policy))
    original_locks = json.loads(json.dumps(locks))
    previous_fingerprint = policy_fingerprint(entry)
    if maintenance == 'community-maintained':
        if len(entry.get('upstreams', [])) != 1:
            raise Problem('Community-maintained packages need one source')
        source = entry['upstreams'][0]
        lock = locks['sources'].get(source_key(identifier, source))
        if not lock or payload(snapshot(inside(repo, entry['path']))) != baseline(entry, source, lock, cache, allow_local):
            raise Problem('Local customizations remain; cannot label the package community-maintained')
    entry['maintenance'] = maintenance
    for source in entry.get('upstreams', []):
        lock = locks['sources'].get(source_key(identifier, source))
        if lock:
            if lock['policy_digest'] != previous_fingerprint:
                raise Problem('Source policy already changed; reconcile before switching maintenance')
            lock['policy_digest'] = policy_fingerprint(entry)
    try:
        write_json(Path(repo) / 'inventory/skill-policy.json', policy)
        write_json(locks_path, locks)
    except Exception:
        write_json(Path(repo) / 'inventory/skill-policy.json', original_policy)
        write_json(locks_path, original_locks)
        raise
    return {'skill': identifier, 'origin': entry['origin'], 'maintenance': maintenance,
            'upstream_tracking': 'preserved'}
