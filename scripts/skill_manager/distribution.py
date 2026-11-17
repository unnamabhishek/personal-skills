"""Pinned installations and remote-aware status without modifying contributor branches."""
from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import tempfile

from scripts import skill_sync as legacy
from . import catalog
from .common import Problem, digest, git, read_json, snapshot, write_json, relative


def config(repo):
    value = read_json(Path(repo) / 'inventory/distribution.json',
                      {'version': 1, 'remote': 'origin', 'branch': 'main', 'publish_mode': 'topic-branch'})
    if value.get('version') != 1:
        raise Problem('Unsupported distribution policy version')
    for key in ('remote', 'branch'):
        if not isinstance(value.get(key), str) or value[key].startswith('-') or not value[key] or any(c.isspace() for c in value[key]):
            raise Problem(f'Invalid distribution {key}')
    if git(repo, 'check-ref-format', 'refs/heads/' + value['branch'], check=False).returncode:
        raise Problem('Invalid distribution branch')
    return value


def distribution_commit(repo, offline=False):
    settings = config(repo)
    remote, branch = settings['remote'], settings['branch']
    ref = f'refs/remotes/{remote}/{branch}'
    if not offline:
        git(repo, 'fetch', '--no-tags', remote, f'refs/heads/{branch}:{ref}')
    return git(repo, 'rev-parse', ref + '^{commit}').strip()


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


def activate(repo, source, home, selected, commit, mode, dry_run=False):
    catalog.require_valid(source)
    if not catalog.entries(source):
        raise Problem('No skill policy in this revision; publish the catalog migration first')
    wanted = desired(source, selected)
    previous = journal(home)
    for h in selected:
        profile = previous.get('profiles', {}).get(h, {})
        if profile.get('mode') == 'distribution':
            installed = Path(profile['root'])
            if not installed.is_dir() or git(installed, 'rev-parse', 'HEAD').strip() != profile['commit'] or git(installed, 'status', '--porcelain', '--untracked-files=all').strip():
                raise Problem(f'Installed release was modified or removed; reconcile before installing: {installed}')
    old_links = previous['links']
    shared = {r for h in selected for r in legacy.HARNESS_ROOTS[h]}
    for h in previous.get('harnesses', []):
        if h in selected:
            continue
        overlap = shared.intersection(legacy.HARNESS_ROOTS[h])
        if any(rel.startswith(r + '/') and str(wanted.get(rel, '')) != origin
               for r in overlap for rel, origin in old_links.items()):
            raise Problem(f'{h} shares a skill directory with the selected harness; include it in --harnesses for this update')
    in_scope = lambda rel: any(rel.startswith(r + '/') for h in selected for r in legacy.HARNESS_ROOTS[h])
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
    if dry_run:
        return {'mode': mode, 'commit': commit, 'actions': actions, 'dry_run': True}
    state = {**previous, 'version': 2, 'repository': str(repo),
             'harnesses': [h for h in legacy.HARNESSES if h in selected or h in previous.get('harnesses', [])],
             'links': {**{k: v for k, v in old_links.items() if not in_scope(k)},
                       **{k: str(v) for k, v in wanted.items()}},
             'profiles': dict(previous.get('profiles', {}))}
    for h in selected:
        state['profiles'][h] = {'root': str(source), 'commit': commit, 'mode': mode,
                                'policy_digest': digest(catalog.policy(source))}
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
    return {'mode': mode, 'commit': commit, 'actions': actions, 'harnesses': selected,
            'packages': len(catalog.public_packages(source)), 'pending': catalog.audit(source)['pending']}


def install(repo, home, selected, dry_run=False, use_checkout=False):
    repo, home = Path(repo).resolve(), Path(home).resolve()
    if use_checkout:
        return activate(repo, repo, home, selected, git(repo, 'rev-parse', 'HEAD').strip(), 'development', dry_run)
    commit = distribution_commit(repo)
    # Inspect in an isolated temporary worktree; never touch authoring state.
    release = home / '.personal-skills/releases' / commit
    if release.exists():
        if git(release, 'rev-parse', 'HEAD').strip() != commit or git(release, 'status', '--porcelain', '--untracked-files=all').strip():
            raise Problem(f'Installed release was modified; preserve and reconcile it: {release}')
        return activate(repo, release, home, selected, commit, 'distribution', dry_run)
    if dry_run:
        with tempfile.TemporaryDirectory(prefix='skills-install-') as tmp:
            stage = Path(tmp) / 'release'
            git(repo, 'worktree', 'add', '--detach', str(stage), commit)
            try:
                report = activate(repo, stage, home, selected, commit, 'distribution', True)
                # Display eventual targets rather than temporary staging paths.
                for action in report['actions']:
                    if 'source' in action:
                        action['source'] = str(release / Path(action['source']).relative_to(stage))
                return report
            finally:
                git(repo, 'worktree', 'remove', '--force', str(stage))
    release.parent.mkdir(parents=True, exist_ok=True)
    git(repo, 'worktree', 'add', '--detach', str(release), commit)
    try:
        return activate(repo, release, home, selected, commit, 'distribution')
    except Exception:
        # No active links point here after activation rolls back.
        git(repo, 'worktree', 'remove', '--force', str(release))
        raise


def classify_link(target, expected):
    if target.is_symlink():
        if not target.exists():
            return 'broken-link'
        return 'correct' if target.resolve() == expected.resolve() else 'wrong-target'
    return 'copy' if target.exists() else 'missing-link'


def status(repo, home, selected, offline=False):
    state = journal(home)
    report = {'schema_version': 1, 'checked_at': datetime.now(timezone.utc).isoformat(),
              'harnesses': selected, 'freshness': 'unknown' if offline else 'fresh',
              'findings': [], 'errors': [], 'installed_profiles': state.get('profiles', {})}
    try:
        commit = distribution_commit(repo, offline)
    except Problem as error:
        report.update(freshness='unknown', errors=[str(error)], exit_code=2)
        return report
    report['remote_commit'] = commit
    mismatch = False
    with tempfile.TemporaryDirectory(prefix='skills-status-') as tmp:
        root = Path(tmp) / 'remote'
        git(repo, 'worktree', 'add', '--detach', str(root), commit)
        try:
            if (root / 'inventory/skill-policy.json').is_file():
                audit = catalog.audit(root)
                report['errors'].extend(audit['errors'])
                report['pending'] = audit['pending']
                expected = catalog.public_packages(root)
            else:
                # Allow a diagnostic before the migration is published; installation
                # still requires an explicit source policy.
                report['catalog_format'] = 'legacy; migration not yet published'
                report['pending'] = []
                expected = {name: root / 'skills' / name for name in legacy.packages(root)}
                if not expected:
                    raise Problem('Distribution branch has no skill catalog')
            report['catalog_digest'] = digest({name: snapshot(path) for name, path in expected.items()})
            for harness in selected:
                profile = state.get('profiles', {}).get(harness, {})
                installed = Path(profile.get('root', state.get('repository', str(repo))))
                for name, source in expected.items():
                    local_source = installed / source.relative_to(root)
                    content = 'matches' if snapshot(local_source) == snapshot(source) else 'missing' if not local_source.exists() else 'different'
                    for directory in legacy.HARNESS_ROOTS[harness]:
                        link = classify_link(Path(home) / directory / name, local_source)
                        report['findings'].append({'skill': name, 'harness': harness, 'path': str(Path(home) / directory / name),
                                                   'content': content, 'link': link, 'mode': profile.get('mode', 'legacy-development')})
                        mismatch |= content != 'matches' or link != 'correct'
                wanted_roots = {f'{r}/{name}' for r in legacy.HARNESS_ROOTS[harness] for name in expected}
                for rel in state['links']:
                    if any(rel.startswith(r + '/') for r in legacy.HARNESS_ROOTS[harness]) and rel not in wanted_roots:
                        if (Path(home) / rel).exists() or (Path(home) / rel).is_symlink():
                            report['findings'].append({'path': rel, 'link': 'retired-managed-entry', 'harness': harness})
                            mismatch = True
            if 'claude' in selected:
                for rel in state['links']:
                    if rel.startswith('.claude/commands/') and ((Path(home) / rel).exists() or (Path(home) / rel).is_symlink()):
                        report['findings'].append({'path': rel, 'link': 'legacy-command', 'remedy': 'skillsctl cleanup --apply'})
                        mismatch = True
        except (Problem, OSError) as error:
            report['errors'].append(str(error))
            report['freshness'] = 'unknown'
        finally:
            git(repo, 'worktree', 'remove', '--force', str(root))
    report['exit_code'] = 2 if report['freshness'] == 'unknown' else 1 if mismatch or report['errors'] else 0
    return report


def check_local(repo, home, selected):
    """Check installed links against their recorded source; no remote freshness claim."""
    state = journal(home)
    report = {'scope': 'local', 'freshness': 'not-checked', 'findings': [], 'errors': []}
    for h in selected:
        profile = state.get('profiles', {}).get(h)
        if not profile:
            report['errors'].append(f'{h}: no installation profile; run install-from-repo')
            continue
        root = Path(profile['root'])
        try:
            catalog.require_valid(root)
            if profile['mode'] == 'distribution' and (git(root, 'rev-parse', 'HEAD').strip() != profile['commit'] or git(root, 'status', '--porcelain', '--untracked-files=all').strip()):
                report['errors'].append(f'{h}: installed release changed')
            for rel, source in desired(root, (h,)).items():
                link = classify_link(Path(home) / rel, source)
                if link != 'correct':
                    report['findings'].append({'path': rel, 'link': link})
        except (Problem, OSError) as error:
            report['errors'].append(str(error))
    report['exit_code'] = 1 if report['errors'] or report['findings'] else 0
    return report
