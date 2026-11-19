"""Discover and compare installed skill packages against a committed catalog."""
from __future__ import annotations

from pathlib import Path
import tomllib

from scripts import skill_sync as legacy
from . import catalog, distribution, upstream
from .common import Problem, committed_json, git, git_files, read_json, revision, snapshot, text_patch


SKILL_DIRS = (*dict.fromkeys(root for roots in legacy.HARNESS_ROOTS.values() for root in roots),
              '.cursor/skills', '.gemini/skills', '.opencode/skills', '.opencode/skill',
              '.github/skills', '.windsurf/skills')


def plugin_dirs(home, project):
    codex = home / '.codex'
    config = codex / 'config.toml'
    if config.is_file():
        configured = tomllib.loads(config.read_text()).get('plugins', {})
        for identifier, settings in configured.items():
            name, separator, marketplace = identifier.partition('@')
            if separator and settings.get('enabled') is True and all(
                    part and part not in {'.', '..'} and Path(part).name == part
                    for part in (marketplace, name)):
                cache = codex / 'plugins/cache' / marketplace / name
                yield from sorted(cache.glob('*/skills'))

    claude = home / '.claude'
    enabled = {}
    for settings in (claude / 'settings.json', project / '.claude/settings.json',
                     project / '.claude/settings.local.json'):
        enabled.update(read_json(settings, {}).get('enabledPlugins', {}))
    installed = read_json(claude / 'plugins/installed_plugins.json', {}).get('plugins', {})
    for identifier, installations in installed.items():
        if enabled.get(identifier) is False:
            continue
        for installation in installations:
            if installation.get('projectPath') and Path(installation['projectPath']).resolve() != project:
                continue
            if installation.get('installPath'):
                yield Path(installation['installPath']) / 'skills'


def package_path(value):
    path = Path(value).expanduser().absolute()
    return path.parent if path.name == 'SKILL.md' else path


def selection(selectors, names, packages):
    """Return selected IDs and exact paths that narrow the local comparison."""
    names = set(names) | packages.keys()
    if not selectors:
        return names, {}
    selected, paths = set(), {}
    for value in selectors:
        if value in names:
            selected.add(value)
            continue
        path = package_path(value)
        if not (path / 'SKILL.md').is_file():
            raise Problem(f'Unknown skill or package path: {value}')
        name = path.name
        if not catalog.NAME.fullmatch(name) or len(name) > 64:
            raise Problem(f'Invalid skill name in package path: {path}')
        paths.setdefault(name, set()).add(path)
        selected.add(name)
    return selected, paths


def discover(repo, home, project, extra_dirs):
    roots = [base / directory for base in (home, project) for directory in SKILL_DIRS
             if base / directory != repo / '.agents/skills']
    roots.extend((home / '.config/opencode/skills', home / '.config/opencode/skill',
                  home / '.codeium/windsurf/skills'))
    roots.extend(plugin_dirs(home, project))
    for directory in extra_dirs:
        directory = directory.expanduser().absolute()
        if not directory.is_dir():
            raise Problem(f'Skill directory does not exist: {directory}')
        roots.append(directory)
    packages, scanned = {}, []
    for root in dict.fromkeys(roots):
        if not root.is_dir():
            continue
        scanned.append(str(root))
        for package in sorted(root.iterdir()):
            name = package.name
            if catalog.NAME.fullmatch(name) and len(name) <= 64 and (package / 'SKILL.md').is_file():
                packages.setdefault(name, set()).add(package)
    return packages, scanned


def locks_at(repo, commit):
    return committed_json(repo, commit, 'inventory/source-lock.json', {'sources': {}})['sources']


def revisions(entry, locks):
    return {source['id']: lock['baseline_commit'] for source in entry.get('upstreams', [])
            if (lock := locks.get(upstream.source_key(entry['id'], source)))}


def file_changes(before, after, prefix, include_patch=True):
    rows = []
    for name in sorted(set(before) | set(after)):
        old, new = before.get(name), after.get(name)
        if old == new:
            continue
        row = {'path': name, 'status': 'added' if old is None else 'removed' if new is None else 'modified',
               'old_mode': old and old['mode'], 'new_mode': new and new['mode']}
        row.update(text_patch(old, new, f'a/{prefix}/{name}', f'b/{prefix}/{name}',
                              include_patch=include_patch))
        rows.append(row)
    return rows


def by_public_name(entries):
    # Active public names take precedence over inactive historical packages.
    return {Path(entry['path']).name: entry for entry in sorted(
        entries, key=lambda entry: entry.get('status', 'active') == 'active')}


def public_selectors(selectors, entries):
    names = {entry['id']: Path(entry['path']).name for entry in entries}
    return [names.get(selector, selector) for selector in selectors]


def compare(repo, home, project, extra_dirs=(), ref='HEAD', selectors=(), *,
            overrides=None, include_files=True, stat=False):
    commit = revision(repo, ref)
    policy = committed_json(repo, commit, 'inventory/skill-policy.json')
    entries = by_public_name(policy['skills'])
    locks = locks_at(repo, commit)
    packages, scanned = discover(repo, home, project, extra_dirs)
    overrides = overrides or {}
    for name, path in overrides.items():
        if path.name != name or not (path / 'SKILL.md').is_file():
            raise Problem(f'{name}: expected a matching skill package at {path}')
        packages.setdefault(name, set()).add(path)
    ids, chosen = selection(public_selectors(selectors, policy['skills']), entries, packages)
    state = distribution.journal(home)
    records = distribution.link_revisions(state)
    old_locks = {commit: locks}
    old_policies = {commit: {entry['path']: entry for entry in policy['skills']}}
    captured = {}
    rows, inputs = [], {}
    for name in sorted(ids):
        if name in overrides:
            if name in chosen and chosen[name] != {overrides[name]}:
                raise Problem(f'{name}: --skills path conflicts with the decisions file')
            chosen[name] = {overrides[name]}
        entry = entries.get(name)
        prefix = entry['path'] if entry else f'skills/{name}'
        paths = chosen.get(name, packages.get(name, ()))
        if not paths and (not entry or entry.get('status', 'active') != 'active'):
            continue
        before = upstream.payload(git_files(repo, commit, prefix)) if entry and paths else {}
        expected = revisions(entry or {}, locks)
        candidates = []
        for path in sorted(paths):
            candidate = {'path': str(path), 'revisions': {}, 'release': None}
            try:
                if path.resolve() not in captured:
                    captured[path.resolve()] = upstream.payload(snapshot(path))
                files = captured[path.resolve()]
                if files != before and entry and entry.get('normalization') == 'agent-skills-v1':
                    # Committed installs are already normalized. Normalize external copies for comparison.
                    files = upstream.portable(files, Path(prefix).name)
                candidate['files'] = files
                if path.is_relative_to(home):
                    rel = path.relative_to(home).as_posix()
                    record = records.get(rel)
                    origin = Path(state['links'].get(rel, ''))
                    if (record and record.get('mode') == 'distribution'
                            and origin.is_relative_to(record['root'])
                            and path.is_symlink() and path.resolve() == origin.resolve()):
                        release = record['commit']
                        old_path = origin.relative_to(record['root']).as_posix()
                        original = (before if (release, old_path) == (commit, prefix)
                                    else upstream.payload(git_files(repo, release, old_path)))
                        candidate['release'] = release
                        candidate['base'] = original
                        if files == original:
                            if release not in old_locks:
                                old_locks[release] = locks_at(repo, release)
                                old_policy = committed_json(repo, release, 'inventory/skill-policy.json')
                                old_policies[release] = {e['path']: e for e in old_policy['skills']}
                            candidate['revisions'] = revisions(old_policies[release].get(old_path, {}),
                                                               old_locks[release])
                if not candidate['revisions']:
                    meta = catalog.frontmatter(path / 'SKILL.md')[0].get('metadata', {})
                    if isinstance(meta, dict) and isinstance(meta.get('version'), str):
                        candidate['declared_version'] = meta['version']
            except (OSError, UnicodeError, ValueError) as error:
                candidate['error'] = str(error)
            candidates.append(candidate)
        candidates.sort(key=lambda candidate: not bool(candidate['revisions'] or candidate['release']))
        versions = {tuple(sorted(c['revisions'].items())) for c in candidates if c['revisions']}
        declared = {c['declared_version'] for c in candidates if 'declared_version' in c}
        divergent = (len(versions) > 1 or len(declared) > 1
                     or any(c.get('files') != candidates[0].get('files') for c in candidates[1:]))
        if any('error' in c for c in candidates):
            status = 'unreadable'
        elif not candidates:
            status = 'missing'
        elif divergent:
            status = 'ambiguous'
        elif not entry:
            status = 'local-only'
        else:
            first = candidates[0]
            different_version = bool(first['revisions'] and first['revisions'] != expected)
            if (first['release'] and first['release'] != commit and first['files'] == first.get('base')
                    and (first['files'] != before or different_version)
                    and git_ancestor(repo, first['release'], commit)):
                status = 'older-install'
            elif first['files'] != before:
                status = 'modified'
            elif different_version:
                status = 'revision-changed'
            elif first.get('declared_version') and expected:
                status = 'unverified-version'
            else:
                status = 'unchanged'
        inputs[name] = (entry, before, candidates, status)
        if status == 'unchanged':
            continue
        changes = []
        for candidate in (candidates if divergent else candidates[:1]) if include_files else ():
            if 'files' in candidate:
                changes.append({'path': candidate['path'],
                                'files': file_changes(before, candidate['files'], prefix, not stat)})
        rows.append({'skill': name, 'status': status, 'repository_path': prefix if entry else None,
                     'repository_revisions': expected,
                     'local': [{k: v for k, v in candidate.items() if k not in ('files', 'base')}
                               for candidate in candidates], 'changes': changes})
    return {'base_ref': ref, 'base_commit': commit, 'scanned_dirs': scanned, 'skills': rows}, inputs, chosen


def git_ancestor(repo, older, newer):
    return git(repo, 'merge-base', '--is-ancestor', older, newer, check=False).returncode == 0
