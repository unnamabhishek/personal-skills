"""Pinned installations from the committed authoring checkout."""
from __future__ import annotations

import io
import tarfile
from pathlib import Path
import tempfile

from scripts import skill_sync as legacy
from . import catalog
from .common import Problem, git, revision, write_json


def journal(home):
    return legacy.installation_state(Path(home))


def harnesses(home, requested=None):
    return tuple(requested or journal(home).get('harnesses') or ('codex', 'claude'))


def desired(root, selected):
    packages = catalog.public_packages(root)
    roots = dict.fromkeys(r for h in selected for r in legacy.HARNESS_ROOTS[h])
    return {f'{directory}/{name}': path for directory in roots for name, path in packages.items()}


def safe_target(home, relative):
    from .common import relative as validate_relative
    validate_relative(relative)
    target = Path(home) / relative
    if not target.parent.resolve().is_relative_to(Path(home).resolve()):
        raise Problem(f'Installation parent escapes home: {target.parent}')
    # A global skill root resolving into a source checkout must never be modified.
    if target.parent.is_symlink():
        raise Problem(f'Installation parent is a symlink: {target.parent}')
    return target


def link_revisions(state):
    """Read per-link provenance, falling back to the original harness profiles."""
    records = {rel: record for rel, record in state.get('link_revisions', {}).items() if rel in state['links']}
    for harness, profile in state.get('profiles', {}).items():
        for rel, origin in state['links'].items():
            if (any(rel.startswith(root + '/') for root in legacy.HARNESS_ROOTS.get(harness, ()))
                    and Path(origin).is_relative_to(Path(profile['root']))):
                records.setdefault(rel, profile)
    return records


def verify_release(path, commit):
    if (not path.is_dir() or revision(path) != commit
            or git(path, '--no-optional-locks', 'status', '--porcelain', '--untracked-files=all').strip()):
        raise Problem(f'Installed release was modified or removed; reconcile before installing: {path}')


def activate(source, home, selected, commit, dry_run=False, *, skills=None, release=None):
    catalog.require_valid(source)
    if not catalog.entries(source):
        raise Problem('No skill policy in this revision; publish the catalog migration first')
    release = release or source
    previous = journal(home)
    old_links = previous['links']
    records = link_revisions(previous)
    roots = {r for h in selected for r in legacy.HARNESS_ROOTS[h]}

    def in_scope(rel):
        return (any(rel.startswith(root + '/') for root in roots)
                and (skills is None or Path(rel).name in skills))

    wanted = {rel: release / path.relative_to(source) for rel, path in desired(source, selected).items()
              if in_scope(rel)}
    installed = {(item['root'], item['commit']) for rel, item in records.items()
                 if in_scope(rel) and item.get('mode') == 'distribution'}
    for root, installed_commit in sorted(installed):
        verify_release(Path(root), installed_commit)
    for harness in set(previous.get('harnesses', [])) - set(selected):
        overlap = roots.intersection(legacy.HARNESS_ROOTS[harness])
        if any(in_scope(rel) and str(wanted.get(rel, '')) != origin
               for root in overlap for rel, origin in old_links.items() if rel.startswith(root + '/')):
            raise Problem(f'{harness} shares a skill directory with the selected harness; include it in this update')
    retired = {rel: origin for rel, origin in old_links.items() if in_scope(rel) and rel not in wanted}
    for rel, origin in retired.items():
        target = safe_target(home, rel)
        if (target.exists() or target.is_symlink()) and not (target.is_symlink() and target.resolve() == Path(origin).resolve()):
            raise Problem(f'Retired managed path has local changes: {target}; run cleanup')
    actions = []
    for rel, origin in wanted.items():
        target = safe_target(home, rel)
        if not legacy.is_link_to(target, origin):
            actions.append({'action': 'link', 'path': str(target), 'source': str(origin)})
    for rel in retired:
        target = safe_target(home, rel)
        if target.exists() or target.is_symlink():
            actions.append({'action': 'retire', 'path': str(target)})
    report = {'mode': 'distribution', 'commit': commit, 'actions': actions,
              'harnesses': selected, 'packages': len(wanted), 'dry_run': dry_run}
    if dry_run:
        return report
    record = {'root': str(release), 'commit': commit, 'mode': 'distribution'}
    state = {**previous, 'version': 2,
             'harnesses': [h for h in legacy.HARNESSES if h in selected or h in previous.get('harnesses', [])],
             'links': {**{k: v for k, v in old_links.items() if not in_scope(k)},
                       **{k: str(v) for k, v in wanted.items()}},
             'link_revisions': {**{k: v for k, v in records.items() if not in_scope(k)},
                                **dict.fromkeys(wanted, record)}}
    state.pop('profiles', None)
    backup = Path(home) / '.personal-skills-backups' / ('install-' + legacy.stamp())
    moved, created = [], []
    try:
        for action in actions:
            target = Path(action['path'])
            relative = target.relative_to(home)
            if target.exists() or target.is_symlink():
                saved = backup / relative
                saved.parent.mkdir(parents=True, exist_ok=True)
                target.rename(saved)
                moved.append((target, saved))
            if action['action'] == 'link':
                target.parent.mkdir(parents=True, exist_ok=True)
                target.symlink_to(action['source'], target_is_directory=True)
                created.append(target)
        for rel, origin in wanted.items():
            if not legacy.is_link_to(Path(home) / rel, origin):
                raise Problem(f'Activation verification failed: {rel}')
        write_json(Path(home) / '.personal-skills/install-state.json', state)
    except Exception:
        for target in reversed(created):
            target.unlink()
        for target, saved in reversed(moved):
            saved.rename(target)
        raise
    return report


def install(repo, home, selected, dry_run=False, *, skills=None, commit=None):
    commit = commit or revision(repo)
    release = home / '.personal-skills/releases' / commit
    if release.exists():
        verify_release(release, commit)
        return activate(release, home, selected, commit, dry_run, skills=skills)
    if dry_run:
        # An archive preview avoids even temporary worktree registrations in the shared Git metadata.
        with tempfile.TemporaryDirectory(prefix='skills-install-') as tmp:
            stage = Path(tmp)
            data = git(repo, 'archive', commit, 'skills', 'inventory', binary=True)
            with tarfile.open(fileobj=io.BytesIO(data)) as archive:
                archive.extractall(stage, filter='data')
            return activate(stage, home, selected, commit, True, skills=skills, release=release)
    release.parent.mkdir(parents=True, exist_ok=True)
    git(repo, 'worktree', 'add', '--detach', str(release), commit)
    try:
        return activate(release, home, selected, commit, skills=skills)
    except Exception:
        git(repo, 'worktree', 'remove', '--force', str(release))
        raise
