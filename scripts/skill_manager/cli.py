"""Command line for synchronizing, comparing, and contributing skills."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from . import catalog, cleanup, distribution, local_skills, sources, upstream, workflows
from .common import Problem, committed_json, locked, revision


def parser():
    root = argparse.ArgumentParser(description='Synchronize, compare, and contribute skills.')
    root.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[2])
    root.add_argument('--home', type=Path, default=Path.home())
    root.add_argument('--json', action='store_true', help='Machine-readable output')
    commands = root.add_subparsers(dest='command', required=True, metavar='COMMAND')
    public = {
        'pull-upstream': 'Install skills from the current Git commit.',
        'diff-upstream': 'Compare installed skills with a local Git revision.',
        'push-upstream': 'Prepare verified local changes in the repository working tree.',
    }
    maintenance = ('audit-catalog', 'verify-sources', 'cleanup', 'review-community', 'set-maintenance')
    for name in (*public, *maintenance):
        command = commands.add_parser(name, **({'help': public[name]} if name in public else {}))
        command.add_argument('--json', action='store_true', default=argparse.SUPPRESS)
        if name in public:
            command.add_argument('--skills', nargs='+', action='extend', default=[], metavar='NAME_OR_PATH',
                                 help='Select skills by name, package directory, or SKILL.md path')
            command.add_argument('--dry-run', action='store_true', help='Report without applying changes')
        if name == 'pull-upstream':
            command.add_argument('--harnesses', nargs='+', choices=('codex', 'claude', 'pi'),
                                 help='Select harnesses (default: recorded selection, or Codex and Claude)')
        elif name == 'diff-upstream':
            command.add_argument('--branch', default='HEAD', help='Local Git revision to compare (default: HEAD)')
            command.add_argument('--stat', action='store_true', help='Show changed paths without text hunks')
            command.add_argument('--project', type=Path, default=Path.cwd())
            command.add_argument('--source-dir', type=Path, action='append', default=[])
        elif name == 'push-upstream':
            command.add_argument('--decisions', type=Path, help='JSON file with selection and source details')
        elif name == 'verify-sources':
            command.add_argument('--base-ref', help='Compare source checkpoints with this Git revision')
        elif name == 'set-maintenance':
            command.add_argument('--skill', required=True)
            command.add_argument('--maintenance', choices=('self-maintained', 'community-maintained'), required=True)
        elif name == 'review-community':
            command.add_argument('--apply-review', required=True)
            command.add_argument('--decisions', type=Path, required=True)
        elif name == 'cleanup':
            command.add_argument('--harnesses', nargs='+', choices=('codex', 'claude', 'pi'))
            command.add_argument('--apply', action='store_true')
            command.add_argument('--restore')
            command.add_argument('--project', type=Path)
            command.add_argument('--migrate-command', type=Path)
            command.add_argument('--skill')
    return root


def run(args):
    repo, home = args.repo.resolve(), args.home.expanduser().resolve()
    command = args.command
    cache = home / '.cache/personal-skills'
    if command == 'audit-catalog':
        result = catalog.audit(repo)
        return {**result, 'exit_code': int(bool(result['errors']))}
    if command == 'verify-sources':
        previous = {}
        if args.base_ref:
            previous = committed_json(repo, revision(repo, args.base_ref), 'inventory/source-lock.json', {}).get('sources', {})
        catalog.require_valid(repo)
        sources.validate_sources(repo, cache, previous_locks=previous)
        return {'status': 'verified', 'scope': 'community payloads and recorded source checkpoints'}
    if command == 'diff-upstream':
        result, _, _ = local_skills.compare(repo, home, args.project.expanduser().resolve(),
                                             args.source_dir, args.branch, args.skills, stat=args.stat)
        return {**result, 'stat': args.stat}
    if command == 'pull-upstream':
        if args.dry_run:
            return workflows.pull(repo, home, args.skills, True, args.harnesses)
        with locked(home / '.personal-skills'):
            return workflows.pull(repo, home, args.skills, False, args.harnesses)
    if command == 'push-upstream':
        if args.dry_run:
            return workflows.push(repo, home, args.skills, args.decisions, True)
        with locked(repo / '.skillsctl'):
            return workflows.push(repo, home, args.skills, args.decisions, False)
    if command == 'cleanup':
        scope = args.project.resolve() if args.project else home
        if args.restore:
            if args.apply or args.migrate_command:
                raise Problem('--restore runs separately from --apply/--migrate-command')
            with locked(scope / '.personal-skills'):
                return cleanup.restore(scope, args.restore)
        if args.migrate_command:
            if not args.skill:
                raise Problem('--skill is required with --migrate-command')
            return cleanup.migrate(repo, args.migrate_command, args.skill, args.apply)
        selected = distribution.harnesses(scope, args.harnesses)
        if args.apply:
            with locked(scope / '.personal-skills'):
                return cleanup.apply(repo, scope, selected)
        return cleanup.plan(repo, scope, selected)
    with locked(repo / '.skillsctl'):
        if command == 'set-maintenance':
            return upstream.set_maintenance(repo, args.skill, args.maintenance, cache)
        if command == 'review-community':
            return upstream.apply_review(repo, args.apply_review, args.decisions)
    raise Problem('Unknown command')


def render(result, json_output):
    if json_output:
        print(json.dumps(result, indent=2, default=str))
    elif 'base_ref' in result:
        print(f"Compared with {result['base_ref']} ({result['base_commit'][:12]}). {len(result['skills'])} skills with differences.")
        for row in result['skills']:
            print(f"\n{row['skill']}  [{row['status']}]")
            if row['repository_path']:
                print(f"  Repository  {row['repository_path']}  {format_revisions(row['repository_revisions'])}")
            for local in row['local']:
                detail = format_revisions(local['revisions'])
                if local.get('declared_version'):
                    detail = f"declared {local['declared_version']} (unverified)"
                print(f"  Installed   {local['path']}  {detail}")
                if local.get('error'):
                    print(f"    {local['error']}")
            for change in row['changes']:
                if len(row['changes']) > 1:
                    print(f"  Compared    {change['path']}")
                for file in change['files']:
                    mode = f" ({file['old_mode']} → {file['new_mode']})" if file['old_mode'] != file['new_mode'] else ''
                    print(f"    {file['status']}  {file['path']}{mode}")
                    if file.get('detail'):
                        print(f"      {file['detail']}")
        if not result.get('stat'):
            for row in result['skills']:
                for change in row['changes']:
                    patches = [file['patch'] for file in change['files'] if file.get('patch')]
                    if patches:
                        print(f"\n{row['skill']}  {change['path']}")
                        for patch in patches:
                            print(patch, end='' if patch.endswith('\n') else '\n')
    elif 'preview' in result:
        label = 'Would update' if result['preview'] else 'Updated'
        for row in result['changes']:
            version = f"  ({row['revision'][:12]})" if row['revision'] else ''
            print(f"{label}  {row['skill']}  {row['path']}{version}")
        for row in result['blocked']:
            print(f"Blocked  {row['skill']}  {row['reason']}")
        for review in result['reviews']:
            location = f"  {review['overview']}" if not result['preview'] else ''
            print(f"Review required  {review['skill']}{location}")
        print(f"{len(result['changes'])} changes, {len(result['blocked'])} blocked, {len(result['reviews'])} need review.")
    elif 'actions' in result and 'commit' in result:
        print(f"Installation {result['commit'][:12]}")
        for action in result['actions']:
            print(f"{action['action'].upper()}  {action['path']}")
        status = 'planned' if result['dry_run'] else 'applied'
        print(f"{len(result['actions'])} actions {status}.")
    elif 'skills' in result and 'errors' in result:
        print(f"Catalog  {len(result['skills'])} skills, {len(result['pending'])} pending, "
              f"{len(result['warnings'])} without evals.")
        for error in result['errors']:
            print(f'ERROR  {error}')
    else:
        print(json.dumps(result, indent=2, default=str))


def format_revisions(revisions):
    return ', '.join(f'{source} {commit[:12]}' for source, commit in sorted(revisions.items()))


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result = run(args)
        render(result, args.json)
        return result.get('exit_code', 0)
    except (Problem, OSError, ValueError, KeyError) as error:
        if args.json:
            print(json.dumps({'errors': [str(error)], 'exit_code': 2}))
        else:
            print(f'ERROR  {error}', file=sys.stderr)
        return 2
