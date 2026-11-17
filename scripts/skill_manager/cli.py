"""User-facing commands; all state-changing workflows have explicit scope."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from . import catalog, cleanup, distribution, publish, upstream
from .common import Problem, locked


def parser():
    p = argparse.ArgumentParser(description='Install, verify, maintain, and publish a shared Agent Skills catalog.')
    p.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[2])
    p.add_argument('--home', type=Path, default=Path.home())
    p.add_argument('--json', action='store_true', help='Machine-readable output (also accepted after the command)')
    sub = p.add_subparsers(dest='command', required=True)
    for name in ('audit-catalog', 'verify-sources', 'check-local', 'check-installed', 'install-from-repo', 'cleanup', 'pull-upstream', 'update-community', 'publish-to-repo', 'set-maintenance', 'register'):
        c = sub.add_parser(name)
        c.add_argument('--json', action='store_true', default=argparse.SUPPRESS)
        if name in ('check-local', 'check-installed', 'install-from-repo', 'cleanup'):
            c.add_argument('--harnesses', nargs='+', choices=('codex', 'claude', 'pi'))
        if name in ('install-from-repo', 'cleanup', 'pull-upstream', 'update-community', 'publish-to-repo'):
            c.add_argument('--dry-run', action='store_true')
        if name == 'verify-sources':
            c.add_argument('--base-ref', help='Compare source checkpoints with this Git revision')
        elif name == 'register':
            c.add_argument('--skill', required=True)
            c.add_argument('--origin', choices=('community-origin', 'self-origin'), required=True)
            c.add_argument('--maintenance', choices=('community-maintained', 'self-maintained'), required=True)
            c.add_argument('--maintainer', required=True)
            c.add_argument('--capability', required=True)
            c.add_argument('--source-url')
            c.add_argument('--source-path')
            c.add_argument('--ref', default='HEAD')
            c.add_argument('--pending', action='store_true')
        elif name == 'set-maintenance':
            c.add_argument('--skill', required=True)
            c.add_argument('--maintenance', choices=('self-maintained', 'community-maintained'), required=True)
        elif name == 'check-installed':
            c.add_argument('--offline', action='store_true')
        elif name == 'install-from-repo':
            c.add_argument('--use-checkout', action='store_true', help='Explicit development installation; not distribution state')
        elif name == 'cleanup':
            c.add_argument('--apply', action='store_true')
            c.add_argument('--restore')
            c.add_argument('--project', type=Path)
            c.add_argument('--migrate-command', type=Path)
            c.add_argument('--skill')
        elif name in ('pull-upstream', 'update-community'):
            c.add_argument('--skill', action='append')
            c.add_argument('--upstream')
            c.add_argument('--baseline-ref', help='Establish a verified original upstream baseline; never guesses it')
            c.add_argument('--apply-review')
            c.add_argument('--decisions', type=Path)
        elif name == 'publish-to-repo':
            c.add_argument('--branch')
            c.add_argument('--message')
            c.add_argument('--direct', action='store_true')
    return p


def run(args):
    repo, home = args.repo.resolve(), args.home.expanduser().resolve()
    command = args.command
    cache = home / '.cache/personal-skills'
    if command == 'audit-catalog':
        result = catalog.audit(repo)
        result['exit_code'] = 1 if result['errors'] else 0
        return result
    if command == 'check-local':
        return distribution.check_local(repo, home, distribution.harnesses(home, args.harnesses))
    if command == 'check-installed':
        return distribution.status(repo, home, distribution.harnesses(home, args.harnesses), args.offline)
    with locked(home / '.personal-skills'):
        # Upstream edits also lock the repository, so different homes cannot race on source files.
        with locked(repo / '.skillsctl'):
            if command == 'verify-sources':
                from .common import git
                previous = {}
                if args.base_ref:
                    commit = git(repo, 'rev-parse', '--verify', '--end-of-options', args.base_ref + '^{commit}').strip()
                    raw = git(repo, 'show', commit + ':inventory/source-lock.json', check=False)
                    previous = json.loads(raw.stdout).get('sources', {}) if raw.returncode == 0 else {}
                catalog.require_valid(repo)
                publish.validate_sources(repo, cache, previous_locks=previous)
                return {'status': 'verified', 'scope': 'registered source checkpoints and community-maintained payloads'}
            if command == 'register':
                source = {'id': 'original', 'repository_url': args.source_url, 'skill_path': args.source_path,
                          'ref': args.ref, 'updates': 'enabled'} if args.source_url and args.source_path else None
                return catalog.register(repo, args.skill, args.origin, args.maintenance, args.maintainer,
                                        args.capability, source, args.pending)
            if command == 'set-maintenance':
                return upstream.set_maintenance(repo, args.skill, args.maintenance, cache)
            if command == 'install-from-repo':
                return distribution.install(repo, home, distribution.harnesses(home, args.harnesses), args.dry_run, args.use_checkout)
            if command == 'cleanup':
                if args.apply and args.dry_run:
                    raise Problem('--apply and --dry-run are mutually exclusive')
                scope = args.project.resolve() if args.project else home
                if args.restore:
                    if args.apply or args.dry_run or args.migrate_command:
                        raise Problem('--restore cannot be combined with other actions')
                    return cleanup.restore(scope, args.restore)
                if args.migrate_command:
                    if not args.skill:
                        raise Problem('--skill is required for command migration')
                    return cleanup.migrate(repo, args.migrate_command, args.skill, args.apply)
                selected = distribution.harnesses(scope, args.harnesses)
                return cleanup.apply(repo, scope, selected) if args.apply else cleanup.plan(repo, scope, selected)
            if command in ('pull-upstream', 'update-community'):
                if args.apply_review:
                    if not args.decisions or args.dry_run or args.skill or args.baseline_ref:
                        raise Problem('--apply-review requires --decisions and cannot be combined with pull/dry-run options')
                    return upstream.apply_review(repo, args.apply_review, args.decisions)
                if args.decisions:
                    raise Problem('--decisions requires --apply-review')
                results = upstream.pull(repo, args.skill, cache, args.dry_run, args.upstream, baseline_ref=args.baseline_ref)
                return {'results': results, 'exit_code': 1 if any(r.get('status') == 'blocked' for r in results) else 0}
            if command == 'publish-to-repo':
                return publish.publish(repo, cache, args.branch, args.message, args.dry_run, args.direct)
    raise Problem('Unknown command')


def render(result, json_output):
    if json_output:
        print(json.dumps(result, indent=2, default=str))
        return
    if 'skills' in result and 'errors' in result:
        print(f'Catalog: {len(result["skills"])} entries; {len(result.get("pending", []))} need migration')
        for row in result['skills']:
            if row['source_findings'] or row['status'] != 'active':
                print(f'{row["id"]} [{row["status"]}]: ' + '; '.join(row['source_findings'] + row.get('migration_notes', [])) + (f"; replacement: {row['replacement']}" if row.get('replacement') else ''))
        print(f'Evaluation coverage: {len(result.get("warnings", []))} active skills without eval cases (allowed)')
        for error in result['errors']:
            print('ERROR: ' + error)
    elif 'findings' in result and 'freshness' in result:
        print(f"Scope: {result.get('scope', 'remote distribution')}; freshness: {result['freshness']}")
        if result.get('remote_commit'):
            print('Branch revision: ' + result['remote_commit'])
        for row in result['findings']:
            if row.get('content') == 'matches' and row.get('link') == 'correct':
                continue
            print(f"{row.get('harness', '')} {row.get('skill', row['path'])}: "
                  f"{row.get('content', '')} {row.get('link', '')}".strip())
        for error in result.get('errors', []):
            print('ERROR: ' + error)
        if result.get('catalog_format'):
            print('Catalog: ' + result['catalog_format'])
        print('Result: ' + ('matches' if result['exit_code'] == 0 else 'differences found' if result['exit_code'] == 1 else 'freshness unknown'))
    elif 'results' in result:
        for row in result['results']:
            print(f"{row['skill']}: {row.get('status', row.get('mode', ''))}" +
                  (f" — {row['reason']}" if row.get('reason') else '') +
                  (f" — {row['overview']}" if row.get('overview') else '') +
                  (f"; changed={row['changed']}" if 'changed' in row else ''))
    elif 'actions' in result:
        print(f"Installation: {result['mode']}; revision: {result['commit']}")
        for action in result['actions']:
            print(f"{action['action'].upper()}: {action['path']}" + (f" -> {action['source']}" if 'source' in action else ''))
        print(f"{len(result['actions'])} actions" + (' (preview)' if result.get('dry_run') else ' applied'))
        if result.get('pending'):
            print(f"{len(result['pending'])} catalog entries excluded pending migration; see audit-catalog")
    else:
        print(json.dumps(result, indent=2, default=str))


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
            print('ERROR: ' + str(error), file=sys.stderr)
        return 2
