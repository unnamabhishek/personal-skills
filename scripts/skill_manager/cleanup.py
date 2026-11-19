"""Ownership-aware reversible retirement of legacy skill representations."""
from __future__ import annotations

import base64
import os
from pathlib import Path
import re
import shutil

from scripts import skill_sync as legacy
from . import catalog
from .common import Problem, digest, inside, read_json, snapshot, write_json
from .distribution import journal, safe_target


def fingerprint(path):
    if path.is_symlink():
        return {'kind': 'symlink', 'target': os.readlink(path)}
    if path.is_file():
        return {'kind': 'file', 'digest': digest({'bytes': base64.b64encode(path.read_bytes()).decode(), 'mode': path.stat().st_mode})}
    if path.is_dir():
        return {'kind': 'directory', 'digest': digest(snapshot(path))}
    return {'kind': 'missing'}


def plan(repo, home, selected):
    state = journal(home)
    policy = catalog.policy(repo)
    active = catalog.active_entries(repo)
    names = {Path(e['path']).name: identifier for identifier, e in active.items()}
    rows = []
    roots = list(dict.fromkeys(r for h in selected for r in legacy.HARNESS_ROOTS[h]))
    if 'claude' in selected:
        roots.append('.claude/commands')
    for directory in roots:
        root = Path(home) / directory
        if not root.exists():
            continue
        if root.is_symlink() or not root.resolve().is_relative_to(Path(home).resolve()):
            rows.append({'path': directory, 'action': 'preserve', 'reason': 'unsafe-scan-root'})
            continue
        for path in sorted(root.iterdir()):
            if path.name.startswith('.'):
                continue
            rel = path.relative_to(home).as_posix()
            name = path.stem if directory.endswith('/commands') else path.name
            identifier = policy.get('aliases', {}).get(name, names.get(name))
            recorded = state['links'].get(rel)
            command = directory.endswith('/commands')
            if not command and name in names and rel in state['links']:
                continue
            if not command and not identifier and not recorded:
                continue
            replacement = None
            if identifier in active:
                canonical = Path(repo) / active[identifier]['path']
                # Verify a real native installed link, not merely the existence of source files.
                for h in selected:
                    for r in legacy.HARNESS_ROOTS[h]:
                        candidate = Path(home) / r / canonical.name
                        if candidate != path and candidate.is_symlink() and (candidate / 'SKILL.md').is_file():
                            expected = state['links'].get(candidate.relative_to(home).as_posix())
                            if expected and candidate.resolve() == Path(expected).resolve():
                                replacement = str(candidate)
            owned_unchanged = bool(recorded and path.is_symlink() and
                                   path.resolve() == Path(recorded).resolve())
            if owned_unchanged and replacement:
                action, reason = 'retire', 'verified-managed-legacy-entry'
            elif recorded and not owned_unchanged:
                action, reason = 'preserve', 'needs-merge'
            elif not replacement:
                action, reason = 'preserve', 'needs-migration' if command else 'missing-replacement'
            else:
                action, reason = 'preserve', 'unmanaged-duplicate-candidate'
            rows.append({'path': rel, 'action': action, 'reason': reason, 'canonical': identifier,
                         'replacement': replacement, 'recorded_source': recorded, 'fingerprint': fingerprint(path)})
    return {'version': 1, 'home': str(Path(home).resolve()), 'journal_digest': digest(state),
            'findings': rows, 'exit_code': 1 if rows else 0}


def apply(repo, home, selected):
    report = plan(repo, home, selected)
    state = journal(home)
    if digest(state) != report['journal_digest']:
        raise Problem('Installation changed during cleanup planning')
    eligible = [r for r in report['findings'] if r['action'] == 'retire']
    if not eligible:
        return report
    run_id = 'cleanup-' + legacy.stamp()
    backup = Path(home) / '.personal-skills-backups' / run_id
    manifest = {**report, 'id': run_id, 'before_state': state, 'retired': [], 'status': 'in-progress'}
    write_json(backup / 'manifest.json', manifest)
    updated = {**state, 'links': dict(state['links'])}
    if 'link_revisions' in state:
        updated['link_revisions'] = dict(state['link_revisions'])
    moved = []
    try:
        for row in eligible:
            path = safe_target(home, row['path'])
            if fingerprint(path) != row['fingerprint']:
                raise Problem(f'Cleanup target changed: {row["path"]}')
            saved = backup / 'files' / row['path']
            saved.parent.mkdir(parents=True, exist_ok=True)
            path.rename(saved)
            moved.append((path, saved))
            updated['links'].pop(row['path'], None)
            if 'link_revisions' in updated:
                updated['link_revisions'].pop(row['path'], None)
            manifest['retired'].append(row)
            write_json(backup / 'manifest.json', manifest)
        write_json(Path(home) / '.personal-skills/install-state.json', updated)
        manifest.update(status='complete', after_state_digest=digest(updated))
        write_json(backup / 'manifest.json', manifest)
    except Exception:
        for path, saved in reversed(moved):
            saved.rename(path)
        write_json(Path(home) / '.personal-skills/install-state.json', state)
        manifest['status'] = 'rolled-back'
        write_json(backup / 'manifest.json', manifest)
        raise
    return {**report, 'run_id': run_id, 'retired': len(eligible),
            'exit_code': 1 if len(eligible) != len(report['findings']) else 0}


def restore(home, run_id):
    if not re.fullmatch(r'cleanup-[A-Za-z0-9T.]+Z', run_id):
        raise Problem('Invalid cleanup run ID')
    backup = Path(home) / '.personal-skills-backups' / run_id
    record = read_json(backup / 'manifest.json')
    if record['home'] != str(Path(home).resolve()) or record['status'] != 'complete':
        raise Problem('Cleanup is not restorable in this home')
    if digest(journal(home)) != record['after_state_digest']:
        raise Problem('Installation journal changed after cleanup; reconcile before restoring')
    for row in record['retired']:
        target = safe_target(home, row['path'])
        saved = inside(backup / 'files', row['path']) if row['fingerprint']['kind'] != 'symlink' else backup / 'files' / row['path']
        if target.exists() or target.is_symlink():
            raise Problem(f'Restore would overwrite newer content: {target}')
        if fingerprint(saved) != row['fingerprint']:
            raise Problem(f'Backup changed: {saved}')
    moved = []
    try:
        for row in record['retired']:
            target = safe_target(home, row['path'])
            saved = backup / 'files' / row['path']
            target.parent.mkdir(parents=True, exist_ok=True)
            saved.rename(target)
            moved.append((saved, target))
        write_json(Path(home) / '.personal-skills/install-state.json', record['before_state'])
    except Exception:
        for saved, target in reversed(moved):
            target.rename(saved)
        raise
    record['status'] = 'restored'
    write_json(backup / 'manifest.json', record)
    return {'restored': run_id, 'paths': [r['path'] for r in record['retired']], 'exit_code': 0}


def migrate(repo, path, identifier, apply_changes=False):
    if not catalog.NAME.fullmatch(identifier):
        raise Problem('Migration skill ID must be lowercase kebab-case')
    path = Path(path).resolve()
    if not path.is_file():
        raise Problem('Command must be a regular Markdown file')
    text = path.read_text()
    migration_id = digest([identifier, text])[:24]
    root = Path(repo) / '.skillsctl/migrations' / migration_id
    result = {'migration_id': migration_id, 'skill': identifier, 'source_digest': digest(text),
              'status': 'needs-review-and-source-registration', 'candidate': str(root / identifier)}
    if apply_changes:
        import yaml
        try:
            data, body = catalog.frontmatter(path)
        except Problem:
            data, body = {}, text
        description = data.get('description', f'Migrated {identifier} workflow; review scope before publishing.')
        candidate = root / identifier
        candidate.mkdir(parents=True, exist_ok=True)
        metadata = {'migration-status': 'needs-review', 'command-source-digest': digest(text)}
        output = {'name': identifier, 'description': str(description), 'metadata': metadata}
        (candidate / 'SKILL.md').write_text('---\n' + yaml.safe_dump(output, sort_keys=False) + '---\n\n' +
                                           body.replace('$ARGUMENTS', 'the task input supplied by the user'))
        write_json(root / 'migration.json', result)
    return result
