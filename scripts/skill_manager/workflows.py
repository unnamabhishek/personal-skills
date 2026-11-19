"""Prepare local skill changes as a validated working-tree batch."""
from __future__ import annotations

from pathlib import Path
import shutil
import tempfile
from urllib.parse import urlsplit

from scripts import skill_sync as maintenance
from . import catalog, distribution, local_skills, upstream
from .common import Problem, committed_json, digest, git, inside, materialize, read_json, revision, snapshot, write_json


def pull(repo, home, selectors, dry_run, harnesses=None):
    commit = revision(repo)
    skills = None
    if selectors:
        policy = committed_json(repo, commit, 'inventory/skill-policy.json')
        active = local_skills.by_public_name(
            entry for entry in policy['skills'] if entry.get('status', 'active') == 'active')
        skills, _ = local_skills.selection(local_skills.public_selectors(selectors, policy['skills']),
                                          active, {})
        unknown = skills - active.keys()
        if unknown:
            raise Problem(f'Skills absent from the active committed catalog: {", ".join(sorted(unknown))}')
    return distribution.install(repo, home, distribution.harnesses(home, harnesses), dry_run,
                                skills=skills, commit=commit)


def installer_source(home, name, path, hints):
    local = home / '.agents/skills' / name
    hint = hints.get(name)
    if not isinstance(hint, dict) or path.resolve() != local.resolve():
        return None
    url, skill_path = hint.get('sourceUrl'), hint.get('skillPath')
    if not isinstance(url, str) or not isinstance(skill_path, str):
        return None
    if Path(skill_path).name == 'SKILL.md':
        skill_path = Path(skill_path).parent.as_posix()
    return {'url': url, 'path': skill_path, 'revision': hint.get('revision'), 'ref': 'HEAD'}


def new_entry(name, decision, hint):
    source_info = decision.get('source') or hint
    origin = decision.get('origin') or ('community-origin' if source_info else None)
    if not origin:
        raise Problem('Source unknown; supply provenance in --decisions')
    mode = decision.get('maintenance') or ('community-maintained' if origin == 'community-origin' else None)
    owner = decision.get('maintainer')
    capability = decision.get('capability') or (name if hint else None)
    entry = {'id': name, 'path': f'skills/{name}', 'status': 'active', 'role': 'workflow',
             'origin': origin, 'maintenance': mode, 'capability': capability}
    if origin == 'community-origin' and source_info:
        url = source_info.get('url')
        skill_path = source_info.get('path')
        if not isinstance(url, str) or not isinstance(skill_path, str):
            raise Problem('Community source requires url and path')
        entry.update(upstreams=[{'id': 'original', 'repository_url': url, 'skill_path': skill_path,
                                 'ref': source_info.get('ref') or 'HEAD', 'updates': 'enabled'}],
                     normalization='agent-skills-v1')
        if not owner and hint and url == hint['url']:
            owner = urlsplit(url).path.strip('/').split('/')[0]
    elif origin == 'self-origin' and not decision.get('source'):
        entry['source'] = {'repository': '.', 'skill_path': entry['path']}
    else:
        raise Problem('Specify a source for a community skill or explicit self-origin ownership')
    entry['maintainer'] = owner
    errors = catalog.source_errors(entry)
    if not capability:
        errors.append('capability is required')
    if errors:
        raise Problem('\n'.join(errors))
    return entry


def candidate_changes(repo, stage, name, entry, before, candidate, decision, explicit, hint, cache, locks):
    registered = entry is not None
    files = candidate['files']
    if not registered:
        entry = new_entry(name, decision, hint)
        if entry.get('normalization') == 'agent-skills-v1':
            files = upstream.portable(files, name)
    elif entry.get('status', 'active') != 'active':
        raise Problem('Registry entry is pending or retired; review its status first')
    elif set(decision) - {'path', 'source'}:
        raise Problem('An existing skill retains its recorded origin and ownership')
    if entry['origin'] == 'self-origin':
        if decision.get('source'):
            raise Problem('A repository-authored skill has no community source')
        if registered and files != before and not explicit and candidate.get('base') != before:
            raise Problem('Select its installed path with --skills or --decisions to confirm an unanchored edit')
        if registered and candidate.get('base') not in (None, before) and files != before:
            raise Problem('The installed copy and repository both changed since the installed revision')
        return entry, files, None, None

    source_info = decision.get('source') or (hint if not registered else None) or {}
    sources = [source for source in entry['upstreams'] if source['updates'] == 'enabled'
               and all(source_info.get(field) in (None, source[key])
                       for field, key in (('url', 'repository_url'), ('path', 'skill_path'), ('ref', 'ref')))]
    if len(sources) != 1:
        raise Problem('Identify one enabled community source by URL and path')
    source = sources[0]
    key = upstream.source_key(entry['id'], source)
    prior = locks['sources'].get(key)
    if prior and prior['policy_digest'] != upstream.policy_fingerprint(entry):
        raise Problem('Source policy changed since the recorded baseline')
    requested = source_info.get('revision') or candidate['revisions'].get(source['id'])
    if registered and not prior and not requested:
        raise Problem('Supply the original community revision in --decisions')
    if entry['maintenance'] == 'self-maintained' and not requested:
        raise Problem('Supply the community revision for a customized package in --decisions')
    version, verified = upstream.normalized_source(entry, source, cache, revision=requested)
    if prior and prior['baseline_commit'] != version:
        upstream.normalized_source(entry, source, cache, revision=prior['baseline_commit'])
        mirror = cache / 'git' / digest(source['repository_url'])
        if not local_skills.git_ancestor(mirror, prior['baseline_commit'], version):
            raise Problem('Community revision is older than or diverges from its recorded baseline')
    if entry['maintenance'] == 'community-maintained' and files != verified:
        raise Problem('Installed content does not match the verified community revision')
    if entry['maintenance'] == 'self-maintained' and prior and prior['baseline_commit'] != version:
        base = upstream.baseline(entry, source, prior, cache)
        review = upstream.save_review(repo, entry, source, prior, before, verified, version, review_repo=stage)
        return entry, files, None, review
    lock = prior if prior and prior['baseline_commit'] == version else {
        'baseline_commit': version, 'baseline_digest': digest(verified),
        'policy_digest': upstream.policy_fingerprint(entry), 'imported_commit': version if files == verified else None,
    }
    return entry, files, (key, lock), None


def apply_batch(repo, stage, targets, backup):
    """Move validated paths into place and restore every original if any move fails."""
    moved, installed, created_dirs = [], [], []
    try:
        for relative in targets:
            target, source = repo / relative, stage / relative
            inside(repo, relative)
            parent = target.parent
            missing = []
            while not parent.exists():
                missing.append(parent)
                parent = parent.parent
            for directory in reversed(missing):
                directory.mkdir()
                created_dirs.append(directory)
            if target.exists() or target.is_symlink():
                saved = backup / relative
                saved.parent.mkdir(parents=True, exist_ok=True)
                target.rename(saved)
                moved.append((target, saved))
            if source.exists() or source.is_symlink():
                source.rename(target)
                installed.append((target, source))
    except Exception:
        for target, source in reversed(installed):
            target.rename(source)
        for target, saved in reversed(moved):
            saved.rename(target)
        for directory in reversed(created_dirs):
            if not any(directory.iterdir()):
                directory.rmdir()
        raise


def file_state(path):
    if path.is_symlink():
        return ('link', str(path.readlink()))
    if path.is_file():
        return ('file', path.read_bytes(), bool(path.stat().st_mode & 0o111))
    if path.is_dir():
        return ('directory',)
    return ('missing',)


def read_decisions(path):
    decisions = read_json(path) if path else {}
    fields = {'path', 'origin', 'maintenance', 'maintainer', 'capability', 'source'}
    source_fields = {'url', 'path', 'ref', 'revision'}
    if not isinstance(decisions, dict):
        raise Problem('The decisions file must map skill names to objects')
    for name, decision in decisions.items():
        if (not catalog.NAME.fullmatch(name) or not isinstance(decision, dict)
                or set(decision) - fields or any(not isinstance(v, str) or not v for k, v in decision.items() if k != 'source')):
            raise Problem(f'Invalid decision for {name}')
        if 'source' in decision:
            source = decision['source']
            if (not isinstance(source, dict) or set(source) - source_fields
                    or any(not isinstance(v, str) or not v for v in source.values())):
                raise Problem(f'Invalid community source decision for {name}')
    return decisions


def push(repo, home, selectors, decisions_path, dry_run):
    decisions = read_decisions(decisions_path)
    overrides = {name: local_skills.package_path(decision['path']) for name, decision in decisions.items()
                 if 'path' in decision}
    comparison, inputs, chosen = local_skills.compare(repo, home, Path.cwd(), selectors=selectors,
                                                       overrides=overrides, include_files=False)
    commit = comparison['base_commit']
    lock_path = 'inventory/source-lock.json'
    generated = ('inventory/skill-policy.json', lock_path, 'inventory/agent-skills.json',
                 'skills/interaction-catalog/references/catalog.md')
    original_files = {relative: file_state(repo / relative) for relative in generated}
    original_packages = {}
    for directory in ('skills', 'inventory', '.agents'):
        if (repo / directory).is_symlink():
            raise Problem(f'Unsafe repository directory: {directory}')
    policy = catalog.policy(repo)
    entries = catalog.entries(repo)
    locks = read_json(repo / lock_path, {'version': 1, 'sources': {}})
    original_locks = dict(locks['sources'])
    base_locks = local_skills.locks_at(repo, commit)
    index = git(repo, 'diff', '--cached', '--raw', '-z')
    staged = git(repo, 'diff', '--cached', '--name-only', '-z').split('\0')
    hints = installer_hints(home)
    changed, blocked, reviews = [], [], []
    # The real run stages on the checkout filesystem so renames are atomic, even across mount points.
    with tempfile.TemporaryDirectory(prefix='skills-batch-', dir=None if dry_run else repo / '.skillsctl') as tmp:
        root = Path(tmp)
        stage = root / 'tree'
        stage.mkdir()
        cache = root / 'community'
        for name, (entry, before, candidates, status) in inputs.items():
            decision = decisions.get(name, {})
            if status in {'missing', 'older-install'} or (status in {'unchanged', 'unverified-version'}
                                                          and not decision.get('source')):
                continue
            if status in {'ambiguous', 'unreadable'}:
                blocked.append({'skill': name, 'reason': f'{status} local copies; run diff-upstream --skills {name}'})
                continue
            try:
                relative = entry['path'] if entry else f'skills/{name}'
                target = inside(repo, relative)
                working_entry = entries.get(entry['id'] if entry else name)
                if entry and entry != working_entry:
                    raise Problem('Registry entry has pending working-tree edits')
                if target.is_symlink():
                    raise Problem('Canonical package directory is a symlink')
                current = snapshot(target)
                existing = upstream.payload(current)
                candidate = candidates[0]
                hint = installer_source(home, name, Path(candidate['path']), hints)
                prepared, files, checkpoint, review = candidate_changes(
                    repo, stage, name, entry, before, candidate, decision, name in chosen, hint,
                    cache, locks)
                if existing not in (before, files):
                    raise Problem('Canonical package has conflicting working-tree edits')
                if existing != files and any(path.startswith(relative + '/') or path == relative for path in staged):
                    raise Problem('Canonical package has staged edits')
                if review:
                    if existing != before:
                        raise Problem('Finish the current canonical edits before preparing its community review')
                    reviews.append(review)
                    continue
                if checkpoint:
                    key, new_lock = checkpoint
                    base_lock = base_locks.get(key)
                    existing_lock = locks['sources'].get(key)
                    if existing_lock not in (base_lock, new_lock):
                        raise Problem('Community checkpoint has pending working-tree edits')
                if not entry and working_entry:
                    if working_entry == prepared and existing == files and (
                            not checkpoint or existing_lock == new_lock):
                        continue
                    raise Problem('Registry entry has pending working-tree edits')
                if existing != files:
                    if any(item != 'SKILL.md' and item.endswith('/SKILL.md') for item in files):
                        raise Problem('Select a single package without nested skill entry points')
                    destination = root / 'packages' / relative
                    try:
                        scaffolding = {path: record for path, record in current.items() if path not in existing}
                        materialize(destination, {**files, **scaffolding})
                        problems = catalog.format_errors(destination / 'SKILL.md') + maintenance.find_secrets(destination)
                        if problems:
                            raise Problem('\n'.join(problems))
                    except Exception:
                        shutil.rmtree(destination, ignore_errors=True)
                        raise
                if checkpoint:
                    locks['sources'][key] = new_lock
                if entry is None:
                    policy['skills'].append(prepared)
                if existing != files or entry is None or (checkpoint and existing_lock != new_lock):
                    changed.append({'skill': name, 'path': relative, 'package_changed': existing != files,
                                    'revision': checkpoint[1]['baseline_commit'] if checkpoint else None})
                    original_packages[relative] = (current, file_state(target))
            except (OSError, ValueError) as error:
                blocked.append({'skill': name, 'reason': str(error)})

        targets = [row['path'] for row in changed if row['package_changed']]
        reviews_to_apply = []
        for review in reviews:
            relative = f'.skillsctl/reviews/{review["review_id"]}'
            if not (repo / relative).exists():
                reviews_to_apply.append(relative)
                original_files[relative] = file_state(repo / relative)
            review['overview'] = str(repo / relative / 'overview.md')
        if changed:
            # Assemble the whole catalog away from the checkout. Only affected paths are applied back.
            for directory in ('skills', 'inventory'):
                shutil.copytree(repo / directory, stage / directory, symlinks=True)
            for relative in targets:
                destination = stage / relative
                if destination.exists():
                    shutil.rmtree(destination)
                (root / 'packages' / relative).rename(destination)
            old_links = repo / '.agents/skills'
            original_files['.agents/skills'] = file_state(old_links)
            if old_links.is_symlink():
                if old_links.resolve() != repo / 'skills':
                    raise Problem('Unexpected repository skill discovery symlink')
                (stage / '.agents').mkdir()
                (stage / '.agents/skills').symlink_to('../skills')
            elif old_links.is_dir():
                for link in old_links.iterdir():
                    original_files[link.relative_to(repo).as_posix()] = file_state(link)
                shutil.copytree(old_links, stage / '.agents/skills', symlinks=True)
            policy['skills'].sort(key=lambda entry: entry['id'])
            write_json(stage / 'inventory/skill-policy.json', policy)
            if locks['sources'] != original_locks:
                write_json(stage / lock_path, locks)
            maintenance.refresh_catalog(stage)
            maintenance.require_valid(stage)
            for relative in generated:
                if (not any(relative.startswith(parent + '/') for parent in targets)
                        and original_files[relative] != file_state(stage / relative)):
                    targets.append(relative)
            new_links = stage / '.agents/skills'
            if old_links.is_symlink():
                targets.append('.agents/skills')
            else:
                for link in sorted({p.name for p in old_links.glob('*')} | {p.name for p in new_links.glob('*')}):
                    relative = f'.agents/skills/{link}'
                    if original_files.get(relative, ('missing',)) != file_state(stage / relative):
                        targets.append(relative)
        if not dry_run and (targets or reviews_to_apply):
            if revision(repo) != commit or git(repo, 'diff', '--cached', '--raw', '-z') != index:
                raise Problem('HEAD or the Git index changed during validation; retry')
            for relative, expected in original_packages.items():
                path = repo / relative
                if (snapshot(path), file_state(path)) != expected:
                    raise Problem(f'Canonical package changed during validation: {relative}')
            for relative in [*original_files, *targets]:
                if relative not in original_packages and file_state(repo / relative) != original_files.get(relative, ('missing',)):
                    raise Problem(f'Working-tree path changed during validation: {relative}')
            apply_batch(repo, stage, targets + reviews_to_apply, root / 'backup')
    return {'preview': dry_run, 'changes': changed, 'blocked': blocked, 'reviews': reviews,
            'exit_code': int(bool(blocked))}


def installer_hints(home):
    try:
        hints = read_json(home / '.agents/.skill-lock.json', {}).get('skills', {})
        return hints if isinstance(hints, dict) else {}
    except (AttributeError, OSError, ValueError):
        return {}
