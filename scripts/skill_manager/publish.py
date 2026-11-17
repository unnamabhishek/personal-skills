"""Validate the exact Git index candidate before a normal topic-branch push."""
from __future__ import annotations

import os
import json
from pathlib import Path
import subprocess
import tempfile

from scripts import skill_sync as legacy
from . import catalog, upstream
from .common import Problem, digest, git, read_json, snapshot
from .distribution import config, distribution_commit


def validate_sources(repo, cache, allow_local=False, previous_locks=None):
    locks = read_json(Path(repo) / 'inventory/source-lock.json', {'version': 1, 'sources': {}})
    for entry in catalog.active_entries(repo).values():
        if entry['origin'] != 'community-origin':
            continue
        for source in entry['upstreams']:
            key = upstream.source_key(entry['id'], source)
            lock = locks['sources'].get(key)
            if not lock:
                continue
            if lock.get('policy_digest') != upstream.policy_fingerprint(entry):
                raise Problem(f'{entry["id"]}: source policy changed without baseline reconciliation')
            # A content-addressed cache alone does not prove the claimed Git revision.
            _, verified = upstream.normalized_source(entry, source, cache, allow_local, lock['baseline_commit'])
            if digest(verified) != lock['baseline_digest']:
                raise Problem(f'{entry["id"]}: claimed source revision does not match its payload digest')
            if entry['maintenance'] == 'self-maintained':
                upstream.baseline(entry, source, lock, cache, allow_local)
                previous = (previous_locks or {}).get(key)
                advanced = previous and (previous.get('baseline_commit'), previous.get('baseline_digest')) != (lock.get('baseline_commit'), lock.get('baseline_digest'))
                receipt_id = lock.get('last_review')
                if advanced and not receipt_id:
                    raise Problem(f'{entry["id"]}: advanced baseline requires a committed review receipt')
                if receipt_id:
                    if not upstream.re_id(receipt_id):
                        raise Problem('Invalid review receipt ID')
                    receipt = read_json(Path(repo) / 'inventory/upstream-reviews' / (receipt_id + '.json'))
                    if receipt.get('skill') != entry['id'] or receipt.get('source') != source['id'] or receipt.get('after_digest') != lock.get('local_digest'):
                        raise Problem(f'{entry["id"]}: review receipt does not match source lock')
                    if advanced and (not receipt.get('complete') or receipt.get('upstream_commit') != lock['baseline_commit']):
                        raise Problem(f'{entry["id"]}: baseline advancement requires a complete matching review')
        if entry['maintenance'] != 'community-maintained':
            continue
        if len(entry['upstreams']) != 1:
            raise Problem('Community-maintained packages require one canonical source')
        source = entry['upstreams'][0]
        lock = locks['sources'].get(upstream.source_key(entry['id'], source))
        if not lock:
            raise Problem(f'{entry["id"]}: establish its verified source baseline before publishing')
        if lock.get('policy_digest') != upstream.policy_fingerprint(entry):
            raise Problem(f'{entry["id"]}: source policy changed without baseline reconciliation')
        baseline = upstream.baseline(entry, source, lock, cache, allow_local)
        if upstream.payload(snapshot(Path(repo) / entry['path'])) != baseline:
            raise Problem(f'{entry["id"]}: unexplained edits to community-maintained content')


def publish(repo, cache, branch=None, message=None, dry_run=False, direct=False):
    repo = Path(repo)
    settings = config(repo)
    current = git(repo, 'symbolic-ref', '--quiet', '--short', 'HEAD', check=False)
    if current.returncode:
        raise Problem('Publishing requires a contributor branch, not detached HEAD')
    current = current.stdout.strip()
    destination = branch or current
    if destination.startswith('-') or git(repo, 'check-ref-format', 'refs/heads/' + destination, check=False).returncode:
        raise Problem('Invalid publication branch')
    if destination == settings['branch'] and not (direct and settings.get('publish_mode') == 'direct-allowed'):
        raise Problem('Use --branch skills/<topic>; direct distribution pushes are disabled')
    if destination != current and git(repo, 'show-ref', '--verify', '--quiet', 'refs/heads/' + destination, check=False).returncode == 0:
        raise Problem('Destination branch already exists; switch to it explicitly')
    if git(repo, 'diff', '--name-only').strip():
        raise Problem('Tracked worktree changes differ from the index; review and stage the intended candidate first')
    before_head = git(repo, 'rev-parse', 'HEAD').strip()
    remote_commit = distribution_commit(repo)
    if git(repo, 'merge-base', '--is-ancestor', remote_commit, before_head, check=False).returncode:
        raise Problem('Contributor branch is behind/diverged from distribution; reconcile explicitly before publishing')
    tree = git(repo, 'write-tree').strip()
    staged = git(repo, 'diff', '--cached', '--name-only').strip().splitlines()
    if staged and not message:
        raise Problem('--message is required when creating a commit')
    outgoing = git(repo, 'log', '--format=%h %s', f'{remote_commit}..HEAD').strip().splitlines()
    untracked = git(repo, 'ls-files', '--others', '--exclude-standard').strip().splitlines()
    changed = git(repo, 'diff', '--name-only', remote_commit, tree).strip().splitlines()
    report = {'destination': f'{settings["remote"]}/{destination}', 'base': remote_commit,
              'staged_paths': staged, 'outgoing_commits': outgoing, 'untracked_excluded': untracked,
              'dry_run': dry_run, 'warnings': []}
    if not staged and not outgoing:
        return {**report, 'status': 'nothing-to-publish'}
    # A dangling candidate commit isolates the index tree without altering branches/index.
    candidate = git(repo, 'commit-tree', tree, '-p', before_head, input='Validate skills candidate\n').strip()
    with tempfile.TemporaryDirectory(prefix='skills-publish-') as tmp:
        root = Path(tmp) / 'candidate'
        git(repo, 'worktree', 'add', '--detach', str(root), candidate)
        try:
            audit = catalog.require_valid(root)
            report['warnings'] = audit['warnings']
            previous = git(repo, 'show', remote_commit + ':inventory/source-lock.json', check=False)
            previous_locks = json.loads(previous.stdout).get('sources', {}) if previous.returncode == 0 else {}
            validate_sources(root, cache, previous_locks=previous_locks)
            for name in changed:
                path = root / name
                if not path.is_file() or path.is_symlink():
                    continue
                for label, pattern in legacy.SECRET_PATTERNS.items():
                    if pattern.search(path.read_bytes()):
                        raise Problem(f'Possible {label} in outgoing file: {name}')
            check = subprocess.run(['make', 'verify'], cwd=root, capture_output=True, text=True,
                                   env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
            if check.returncode:
                raise Problem('Candidate verification failed:\n' + check.stdout[-8000:] + check.stderr[-8000:])
            if git(root, 'status', '--porcelain', '--untracked-files=all').strip():
                raise Problem('Candidate checks changed files; refusing unvalidated publication')
            git(repo, 'diff', '--check', remote_commit, tree)
        finally:
            git(repo, 'worktree', 'remove', '--force', str(root))
    # Warnings must be visible before a commit/push, including noninteractive use.
    import sys
    for warning in report['warnings']:
        print('WARNING: ' + warning, file=sys.stderr)
    print(f'Publishing {len(changed)} changed paths to {report["destination"]}', file=sys.stderr)
    if dry_run:
        return {**report, 'status': 'validated'}
    if git(repo, 'rev-parse', 'HEAD').strip() != before_head or git(repo, 'write-tree').strip() != tree or git(repo, 'diff', '--name-only').strip():
        raise Problem('HEAD/index/worktree changed during verification; retry')
    if destination != current:
        git(repo, 'switch', '-c', destination)
    if staged:
        git(repo, 'commit', '-m', message)
    if git(repo, 'rev-parse', 'HEAD^{tree}').strip() != tree:
        raise Problem('Commit hooks changed the validated tree; commit preserved, push stopped')
    result = git(repo, 'push', '--set-upstream', settings['remote'], f'HEAD:refs/heads/{destination}', check=False)
    if result.returncode:
        raise Problem('Push rejected; local commit preserved. Reconcile and retry.\n' + result.stderr)
    return {**report, 'status': 'pushed', 'commit': git(repo, 'rev-parse', 'HEAD').strip()}
