"""Agent Skills metadata and explicit origin/maintenance policy validation."""
from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
import re

import yaml

from .common import Problem, digest, inside, read_json, relative, source_url

NAME = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
TAGS = {('community-origin', 'community-maintained'),
        ('community-origin', 'self-maintained'), ('self-origin', 'self-maintained')}
FIELDS = {'name', 'description', 'license', 'compatibility', 'metadata', 'allowed-tools'}


class UniqueLoader(yaml.SafeLoader):
    pass


def mapping(loader, node, deep=False):
    result = {}
    for key, value in node.value:
        name = loader.construct_object(key, deep=deep)
        if not isinstance(name, str) or name in result:
            raise Problem('Frontmatter keys must be unique strings')
        result[name] = loader.construct_object(value, deep=deep)
    return result


UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)


def frontmatter(path):
    text = Path(path).read_text()
    match = re.match(r'\A---\r?\n(.*?)\r?\n---(?:\r?\n|$)', text, re.S)
    if not match:
        raise Problem(f'Missing YAML frontmatter: {path}')
    try:
        data = yaml.load(match.group(1), Loader=UniqueLoader)
    except yaml.YAMLError as error:
        raise Problem(f'Invalid YAML frontmatter: {path}: {error}') from error
    if not isinstance(data, dict):
        raise Problem(f'Frontmatter must be a mapping: {path}')
    return data, text[match.end():]


def format_errors(path):
    try:
        data, _ = frontmatter(path)
    except (Problem, UnicodeError) as error:
        return [str(error)]
    errors = []
    name = data.get('name')
    if not isinstance(name, str) or not NAME.fullmatch(name) or len(name) > 64:
        errors.append('name must be lowercase kebab-case, at most 64 characters')
    elif name != Path(path).parent.name:
        errors.append(f'name {name!r} differs from directory {Path(path).parent.name!r}')
    for field, limit, required in [('description', 1024, True), ('compatibility', 500, False)]:
        value = data.get(field)
        if required or field in data:
            if not isinstance(value, str) or not value.strip() or len(value) > limit:
                errors.append(f'{field} must be a nonempty string of at most {limit} characters')
    if 'metadata' in data and (not isinstance(data['metadata'], dict) or
                              any(not isinstance(k, str) or not isinstance(v, str) for k, v in data['metadata'].items())):
        errors.append('metadata must map strings to strings')
    for field in ('license', 'allowed-tools'):
        if field in data and not isinstance(data[field], str):
            errors.append(f'{field} must be a string')
    unknown = sorted(set(data) - FIELDS)
    if unknown:
        errors.append('Move extension fields to metadata or adapter configuration: ' + ', '.join(unknown))
    return errors


def policy(repo):
    value = read_json(Path(repo) / 'inventory/skill-policy.json', {'version': 1, 'skills': [], 'aliases': {}})
    if value.get('version') != 1 or not isinstance(value.get('skills'), list) or not isinstance(value.get('aliases', {}), dict):
        raise Problem('Unsupported skill-policy schema')
    return value


def entries(repo):
    result = {}
    for entry in policy(repo)['skills']:
        identifier = entry.get('id', '')
        relative(identifier)
        if identifier in result:
            raise Problem(f'Duplicate policy ID: {identifier}')
        if entry.get('path') != 'skills/' + identifier:
            raise Problem(f'Canonical path must equal skills/{identifier}')
        result[identifier] = entry
    return result


def active_entries(repo):
    return {key: entry for key, entry in entries(repo).items() if entry.get('status', 'active') == 'active'}


def source_errors(entry, allow_local=False):
    errors = []
    tags = (entry.get('origin'), entry.get('maintenance'))
    if tags not in TAGS:
        errors.append('invalid or unresolved origin/maintenance tags')
    if not entry.get('maintainer'):
        errors.append('maintainer is required')
    if tags[0] == 'self-origin':
        if entry.get('source') != {'repository': '.', 'skill_path': entry['path']}:
            errors.append('self-origin source must identify this repository and its canonical path')
    elif tags[0] == 'community-origin':
        sources = entry.get('upstreams', [])
        if not sources:
            errors.append('community origin requires an upstream repository and skill path')
        ids = set()
        for source in sources:
            try:
                source_url(source.get('repository_url', ''), allow_local)
                relative(source.get('skill_path', ''))
                if not source.get('id') or source['id'] in ids:
                    raise Problem('upstream IDs must be nonempty and unique')
                ids.add(source['id'])
                if source.get('updates') not in {'enabled', 'disabled'} or not source.get('ref'):
                    raise Problem('upstream ref and explicit updates policy are required')
            except (Problem, TypeError) as error:
                errors.append(str(error))
    return errors


def audit(repo, allow_local=False):
    repo = Path(repo)
    selected = entries(repo)
    rows, errors = [], []
    names, capabilities, hashes = defaultdict(list), defaultdict(list), defaultdict(list)
    discovered = {p.parent.relative_to(repo / 'skills').as_posix(): p for p in (repo / 'skills').rglob('SKILL.md')}
    for identifier in sorted(set(discovered) | set(selected)):
        entry = selected.get(identifier)
        path = discovered.get(identifier)
        problems = []
        if not entry:
            problems.append('missing source/ownership policy')
        if not path:
            problems.append('missing SKILL.md')
        if entry:
            problems.extend(source_errors(entry, allow_local))
            if entry.get('status', 'active') not in {'active', 'pending', 'retired'}:
                problems.append('invalid policy status')
        if path:
            problems.extend(format_errors(path))
        active = bool(entry and entry.get('status', 'active') == 'active')
        if active and path:
            try:
                data, body = frontmatter(path)
                if isinstance(data.get('name'), str):
                    names[data['name']].append(identifier)
                normalized = re.sub(r'\s+', ' ', body.translate(str.maketrans({'“': '"', '”': '"', '‘': "'", '’': "'"}))).strip()
                hashes[digest(normalized)].append(identifier)
            except Problem:
                pass
            if not entry.get('capability'):
                problems.append('capability is required')
            elif entry.get('role', 'workflow') == 'workflow':
                capabilities[entry['capability']].append(identifier)
            for dep in entry.get('dependencies', []):
                if dep not in selected or selected[dep].get('status', 'active') != 'active':
                    problems.append(f'inactive or missing dependency: {dep}')
        if active or not entry:
            errors.extend(f'{identifier}: {problem}' for problem in problems)
        evals = path.parent / 'evals' if path else None
        cases = bool(evals and evals.exists() and any(p.is_file() and p.name != '.gitkeep' for p in evals.rglob('*')))
        rows.append({'id': identifier, 'status': entry.get('status', 'active') if entry else 'unregistered',
                     'origin': entry.get('origin') if entry else None, 'maintenance': entry.get('maintenance') if entry else None,
                     'source_findings': problems, 'migration_notes': entry.get('migration_notes', []) if entry else [],
                     'replacement': entry.get('replacement') if entry else None, 'evals': 'present-unverified' if cases else 'missing'})
    for label, groups in [('public name', names), ('capability owner', capabilities), ('equivalent instructions', hashes)]:
        for ids in groups.values():
            if len(ids) > 1:
                errors.append(f'Duplicate {label}: {", ".join(ids)}')
    for alias, target in policy(repo).get('aliases', {}).items():
        if target not in selected or selected[target].get('status', 'active') != 'active':
            errors.append(f'Alias {alias}: target is not a canonical active skill: {target}')
        if alias in selected and selected[alias].get('status', 'active') == 'active':
            errors.append(f'Alias conflicts with an active skill: {alias}')
    return {'schema_version': 1, 'skills': rows, 'errors': errors,
            'pending': [r['id'] for r in rows if r['status'] == 'pending'],
            'warnings': [f'{r["id"]}: no eval cases; publication is allowed' for r in rows if r['status'] == 'active' and r['evals'] == 'missing']}


def require_valid(repo, allow_local=False):
    report = audit(repo, allow_local)
    if report['errors']:
        raise Problem('\n'.join(report['errors']))
    return report


def public_packages(repo):
    """Return explicit active package roots; never install a hidden nested competitor."""
    active = active_entries(repo)
    result = {}
    for identifier, entry in active.items():
        path = inside(repo, entry['path'])
        name = frontmatter(path / 'SKILL.md')[0]['name']
        nested = list(path.glob('**/SKILL.md'))
        if any(p != path / 'SKILL.md' for p in nested):
            raise Problem(f'{identifier}: contains nested skill entry points; curate before installation')
        result[name] = path
    return result


def register(repo, identifier, origin, maintenance, maintainer, capability, source=None, pending=False):
    """Admit an existing canonical package; never infer its source from the name."""
    from .common import write_json
    relative(identifier)
    path = inside(repo, 'skills/' + identifier)
    if not (path / 'SKILL.md').is_file():
        raise Problem('Create/import the canonical package before registering it')
    data = policy(repo)
    previous = json.loads(json.dumps(data))
    existing = next((e for e in data['skills'] if e['id'] == identifier), None)
    if existing and existing.get('status', 'active') == 'active':
        raise Problem('Skill is already active; edit source policy deliberately or use set-maintenance')
    entry = {'id': identifier, 'path': 'skills/' + identifier, 'origin': origin, 'maintenance': maintenance,
             'maintainer': maintainer, 'capability': capability, 'role': 'workflow',
             'status': 'pending' if pending else 'active'}
    if origin == 'community-origin':
        if not source:
            raise Problem('Community-origin registration requires source URL and skill path')
        entry['upstreams'] = [source]
        entry['normalization'] = 'agent-skills-v1'
    else:
        entry['source'] = {'repository': '.', 'skill_path': entry['path']}
    errors = source_errors(entry)
    if errors:
        raise Problem('; '.join(errors))
    data['skills'] = sorted([e for e in data['skills'] if e['id'] != identifier] + [entry], key=lambda e: e['id'])
    target = Path(repo) / 'inventory/skill-policy.json'
    write_json(target, data)
    try:
        require_valid(repo)
    except Exception:
        write_json(target, previous)
        raise
    return entry


def discovery_links(repo):
    root = Path(repo) / '.agents/skills'
    return {root / name: path for name, path in public_packages(repo).items()}


def refresh_discovery(repo):
    """Generate only selected entry points, using relative links to canonical files."""
    import os
    root = Path(repo) / '.agents/skills'
    wanted = discovery_links(repo)
    if root.is_symlink():
        if root.resolve() != (Path(repo) / 'skills').resolve():
            raise Problem('Unexpected repo-local discovery symlink; reconcile it first')
        root.unlink()
    elif root.exists():
        for path in root.iterdir():
            if not path.is_symlink() or not path.resolve().is_relative_to((Path(repo) / 'skills').resolve()):
                raise Problem(f'Unmanaged repo-local discovery entry: {path}')
    root.mkdir(parents=True, exist_ok=True)
    for path in root.iterdir():
        if path not in wanted or path.resolve() != wanted[path].resolve():
            path.unlink()
    for path, target in wanted.items():
        if not path.is_symlink():
            path.symlink_to(os.path.relpath(target, root), target_is_directory=True)


def discovery_errors(repo):
    root = Path(repo) / '.agents/skills'
    wanted = discovery_links(repo)
    if root.is_symlink() or not root.is_dir():
        return ['Repo-local discovery is stale; run make catalog']
    if set(root.iterdir()) != set(wanted) or any(not p.is_symlink() or p.resolve() != t.resolve() for p, t in wanted.items()):
        return ['Repo-local discovery differs from the active catalog; run make catalog']
    return []
