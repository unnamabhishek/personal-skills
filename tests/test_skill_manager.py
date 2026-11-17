"""Integration tests use local bare remotes and isolated homes; no live account writes."""
from __future__ import annotations

import base64
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import skill_sync as legacy
from scripts.skill_manager import catalog, cleanup, distribution, upstream, publish
from scripts.skill_manager.common import Problem, digest, git, read_json, snapshot, write_json


class ManagerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / 'repo'
        self.home = self.root / 'home'
        self.repo.mkdir(); self.home.mkdir()
        git(self.repo, 'init', '-q', '-b', 'main')
        git(self.repo, 'config', 'user.email', 'test@example.invalid')
        git(self.repo, 'config', 'user.name', 'Test')
        self.make_skill('sample', 'Original\n')
        entry = {'id': 'sample', 'path': 'skills/sample', 'status': 'active', 'origin': 'self-origin',
                 'maintenance': 'self-maintained', 'maintainer': 'test', 'capability': 'sample',
                 'source': {'repository': '.', 'skill_path': 'skills/sample'}}
        write_json(self.repo / 'inventory/skill-policy.json', {'version': 1, 'skills': [entry], 'aliases': {}})
        write_json(self.repo / 'inventory/distribution.json', {'version': 1, 'remote': 'origin', 'branch': 'main', 'publish_mode': 'topic-branch'})
        (self.repo / '.gitignore').write_text('.skillsctl/\n__pycache__/\n')
        (self.repo / 'Makefile').write_text('verify:\n\t@true\n')
        self.commit('initial')
        self.remote = self.root / 'remote.git'
        subprocess.run(['git', 'init', '--bare', '-q', str(self.remote)], check=True)
        git(self.repo, 'remote', 'add', 'origin', str(self.remote))
        git(self.repo, 'push', '-q', '-u', 'origin', 'main')
        self.cache = self.home / 'cache'

    def make_skill(self, name, body='Content\n'):
        p = self.repo / 'skills' / name
        p.mkdir(parents=True, exist_ok=True)
        (p / 'SKILL.md').write_text(f'---\nname: {name}\ndescription: Test workflow.\n---\n{body}')
        return p

    def commit(self, message):
        git(self.repo, 'add', '.')
        git(self.repo, 'commit', '-qm', message)
        return git(self.repo, 'rev-parse', 'HEAD').strip()

    def setup_upstream(self, maintained='self-maintained'):
        source = self.root / 'source'
        source.mkdir()
        git(source, 'init', '-q', '-b', 'main')
        git(source, 'config', 'user.email', 'test@example.invalid')
        git(source, 'config', 'user.name', 'Test')
        package = source / 'skills/sample'
        package.mkdir(parents=True)
        (package / 'SKILL.md').write_bytes((self.repo / 'skills/sample/SKILL.md').read_bytes())
        git(source, 'add', '.')
        git(source, 'commit', '-qm', 'baseline')
        revision = git(source, 'rev-parse', 'HEAD').strip()
        policy = catalog.policy(self.repo)
        entry = policy['skills'][0]
        entry.pop('source')
        entry.update(origin='community-origin', maintenance=maintained,
                     upstreams=[{'id': 'original', 'repository_url': str(source), 'skill_path': 'skills/sample', 'ref': 'main', 'updates': 'enabled'}])
        write_json(self.repo / 'inventory/skill-policy.json', policy)
        upstream.pull(self.repo, ['sample'], self.cache, allow_local=True, baseline_ref=revision)
        return source, package

    def upstream_commit(self, source, package, body):
        (package / 'SKILL.md').write_text('---\nname: sample\ndescription: Test workflow.\n---\n' + body)
        git(source, 'add', '.')
        git(source, 'commit', '-qm', body[:20])

    def test_curated_discovery_excludes_pending_and_retired(self):
        self.make_skill('pending', 'Unresolved historical origin')
        data = catalog.policy(self.repo)
        data['skills'].append({'id': 'pending', 'path': 'skills/pending', 'status': 'pending'})
        write_json(self.repo / 'inventory/skill-policy.json', data)
        (self.repo / '.agents').mkdir()
        (self.repo / '.agents/skills').symlink_to('../skills')
        catalog.refresh_discovery(self.repo)
        self.assertFalse((self.repo / '.agents/skills').is_symlink())
        self.assertEqual(['sample'], [p.name for p in (self.repo / '.agents/skills').iterdir()])
        self.assertEqual([], catalog.discovery_errors(self.repo))
        catalog.refresh_discovery(self.repo)
        self.assertEqual([], catalog.discovery_errors(self.repo))

    def test_local_check_reports_link_and_payload_drift(self):
        distribution.install(self.repo, self.home, ('codex',))
        self.assertEqual(0, distribution.check_local(self.repo, self.home, ('codex',))['exit_code'])
        path = self.home / '.codex/skills/sample/SKILL.md'
        path.write_text(path.read_text() + 'unpublished change')
        self.assertEqual(1, distribution.check_local(self.repo, self.home, ('codex',))['exit_code'])

    def test_new_revision_cannot_replace_modified_previous_release(self):
        distribution.install(self.repo, self.home, ('codex',))
        installed = self.home / '.codex/skills/sample/SKILL.md'
        installed.write_text(installed.read_text() + 'Keep my change')
        source = self.repo / 'skills/sample/SKILL.md'
        source.write_text(source.read_text() + 'New distribution change')
        self.commit('new version'); git(self.repo, 'push', '-q')
        with self.assertRaisesRegex(Problem, 'modified or removed'):
            distribution.install(self.repo, self.home, ('codex',))
        self.assertIn('Keep my change', installed.read_text())

    def test_shared_harness_root_cannot_silently_mix_revisions(self):
        distribution.install(self.repo, self.home, ('codex', 'pi'))
        source = self.repo / 'skills/sample/SKILL.md'
        source.write_text(source.read_text() + 'New revision')
        self.commit('new version'); git(self.repo, 'push', '-q')
        with self.assertRaisesRegex(Problem, 'shares a skill directory'):
            distribution.install(self.repo, self.home, ('codex',))
        distribution.install(self.repo, self.home, ('codex', 'pi'))
        self.assertEqual(0, distribution.status(self.repo, self.home, ('codex', 'pi'))['exit_code'])

    def test_cleanup_preserves_managed_package_without_replacement(self):
        distribution.install(self.repo, self.home, ('codex',))
        data = catalog.policy(self.repo)
        data['skills'][0]['status'] = 'pending'
        write_json(self.repo / 'inventory/skill-policy.json', data)
        result = cleanup.apply(self.repo, self.home, ('codex',))
        self.assertTrue(all(r['action'] == 'preserve' for r in result['findings']))
        self.assertTrue((self.home / '.codex/skills/sample/SKILL.md').is_file())

    def test_source_checkpoint_advancement_requires_receipt(self):
        source, package = self.setup_upstream()
        previous = read_json(self.repo / 'inventory/source-lock.json')['sources']
        self.upstream_commit(source, package, 'Upstream change')
        entry = catalog.entries(self.repo)['sample']
        commit, files = upstream.normalized_source(entry, entry['upstreams'][0], self.cache, True)
        locks = read_json(self.repo / 'inventory/source-lock.json')
        locks['sources']['sample:original'].update(baseline_commit=commit, baseline_digest=digest(files))
        write_json(self.repo / 'inventory/source-lock.json', locks)
        with self.assertRaisesRegex(Problem, 'review receipt'):
            publish.validate_sources(self.repo, self.cache, allow_local=True, previous_locks=previous)


    def test_missing_evals_warn_without_failure(self):
        report = catalog.audit(self.repo)
        self.assertEqual([], report['errors'])
        self.assertIn('no eval cases', report['warnings'][0])

    def test_duplicate_yaml_keys_and_name_mismatch(self):
        p = self.repo / 'skills/sample/SKILL.md'
        p.write_text('---\nname: sample\nname: different\ndescription: hi\n---\nText')
        self.assertTrue(catalog.audit(self.repo)['errors'])
        p.write_text('---\nname: different\ndescription: hi\n---\nText')
        self.assertIn('differs from directory', '\n'.join(catalog.audit(self.repo)['errors']))

    def test_duplicate_capability_and_unknown_source_block(self):
        self.make_skill('second')
        policy = catalog.policy(self.repo)
        e = dict(policy['skills'][0], id='second', path='skills/second', source={'repository': '.', 'skill_path': 'skills/second'})
        policy['skills'].append(e)
        write_json(self.repo / 'inventory/skill-policy.json', policy)
        self.assertIn('Duplicate capability owner', '\n'.join(catalog.audit(self.repo)['errors']))
        e['origin'] = 'unresolved'
        write_json(self.repo / 'inventory/skill-policy.json', policy)
        self.assertIn('unresolved origin', '\n'.join(catalog.audit(self.repo)['errors']))

    def test_snapshot_install_does_not_touch_dirty_authoring(self):
        local = self.repo / 'skills/sample/SKILL.md'
        local.write_text(local.read_text() + 'Unpublished edits\n')
        report = distribution.install(self.repo, self.home, ('codex', 'claude'))
        installed = self.home / '.codex/skills/sample/SKILL.md'
        self.assertNotIn('Unpublished', installed.read_text())
        self.assertIn('Unpublished', local.read_text())
        self.assertEqual('distribution', report['mode'])
        self.assertEqual([], distribution.install(self.repo, self.home, ('codex', 'claude'))['actions'])
        self.assertFalse((self.home / '.claude/commands').exists())

    def test_two_homes_same_commit_same_payload(self):
        other = self.root / 'other-home'; other.mkdir()
        for home in (self.home, other):
            distribution.install(self.repo, home, ('codex',))
        first = distribution.status(self.repo, self.home, ('codex',))
        second = distribution.status(self.repo, other, ('codex',))
        self.assertEqual(0, first['exit_code'])
        self.assertEqual(first['catalog_digest'], second['catalog_digest'])

    def test_status_detects_remote_missing_skill_before_pull(self):
        distribution.install(self.repo, self.home, ('codex',))
        self.make_skill('new-skill', 'Second workflow')
        p = catalog.policy(self.repo)
        p['skills'].append(dict(p['skills'][0], id='new-skill', path='skills/new-skill', capability='second', source={'repository': '.', 'skill_path': 'skills/new-skill'}))
        write_json(self.repo / 'inventory/skill-policy.json', p)
        self.commit('new skill'); git(self.repo, 'push', '-q')
        status = distribution.status(self.repo, self.home, ('codex',))
        self.assertEqual(1, status['exit_code'])
        self.assertTrue(any(r.get('skill') == 'new-skill' and r['content'] == 'missing' for r in status['findings']))

    def test_offline_status_cannot_claim_freshness(self):
        distribution.install(self.repo, self.home, ('codex',))
        status = distribution.status(self.repo, self.home, ('codex',), offline=True)
        self.assertEqual(2, status['exit_code'])

    def test_modified_release_not_overwritten(self):
        distribution.install(self.repo, self.home, ('codex',))
        p = self.home / '.codex/skills/sample/SKILL.md'
        p.write_text(p.read_text() + 'local drift')
        with self.assertRaisesRegex(Problem, 'modified'):
            distribution.install(self.repo, self.home, ('codex',))

    def test_cleanup_managed_alias_preserves_target_and_restores(self):
        distribution.install(self.repo, self.home, ('claude',))
        target = (self.home / '.claude/skills/sample/SKILL.md').resolve()
        command = self.home / '.claude/commands/sample.md'
        command.parent.mkdir(); command.symlink_to(target)
        state = distribution.journal(self.home)
        state['links']['.claude/commands/sample.md'] = str(target)
        write_json(self.home / '.personal-skills/install-state.json', state)
        self.assertEqual('retire', cleanup.plan(self.repo, self.home, ('claude',))['findings'][0]['action'])
        result = cleanup.apply(self.repo, self.home, ('claude',))
        self.assertFalse(command.is_symlink()); self.assertTrue(target.is_file())
        self.assertEqual(0, cleanup.apply(self.repo, self.home, ('claude',))['exit_code'])
        cleanup.restore(self.home, result['run_id'])
        self.assertTrue(command.is_symlink())

    def test_cleanup_preserves_unique_and_modified_commands(self):
        distribution.install(self.repo, self.home, ('claude',))
        command = self.home / '.claude/commands/sample.md'; command.parent.mkdir()
        command.write_text('Unique instructions')
        result = cleanup.apply(self.repo, self.home, ('claude',))
        self.assertEqual(1, result['exit_code']); self.assertEqual('Unique instructions', command.read_text())

    def test_batch_pull_reports_missing_baselines_and_updates_ready_skill(self):
        source, package = self.setup_upstream('community-maintained')
        self.make_skill('second', 'A distinct workflow')
        data = catalog.policy(self.repo)
        data['skills'].append(dict(data['skills'][0], id='second', path='skills/second', capability='second'))
        write_json(self.repo / 'inventory/skill-policy.json', data)
        self.upstream_commit(source, package, 'Ready update')
        results = upstream.pull(self.repo, None, self.cache, allow_local=True)
        self.assertEqual('refresh', results[0]['mode'])
        self.assertEqual('blocked', results[1]['status'])
        self.assertIn('no verified baseline', results[1]['reason'])
        self.assertIn('Ready update', (self.repo / 'skills/sample/SKILL.md').read_text())


    def test_refresh_updates_unmodified_community(self):
        source, package = self.setup_upstream('community-maintained')
        self.upstream_commit(source, package, 'New upstream\n')
        report = upstream.pull(self.repo, ['sample'], self.cache, allow_local=True)
        self.assertEqual('refresh', report[0]['mode'])
        self.assertIn('New upstream', (self.repo / 'skills/sample/SKILL.md').read_text())

    def test_refresh_refuses_customized_payload(self):
        self.setup_upstream('community-maintained')
        p = self.repo / 'skills/sample/SKILL.md'; p.write_text(p.read_text() + 'local edit')
        with self.assertRaisesRegex(Problem, 'local edits'):
            upstream.pull(self.repo, ['sample'], self.cache, allow_local=True)
        self.assertIn('local edit', p.read_text())

    def test_review_only_preserves_local_and_checkpoint(self):
        source, package = self.setup_upstream()
        p = self.repo / 'skills/sample/SKILL.md'; p.write_text(p.read_text() + 'Our change\n')
        before = p.read_bytes(); lock = read_json(self.repo / 'inventory/source-lock.json')
        self.upstream_commit(source, package, 'Upstream change\n')
        r1 = upstream.pull(self.repo, ['sample'], self.cache, allow_local=True)[0]
        r2 = upstream.pull(self.repo, ['sample'], self.cache, allow_local=True)[0]
        self.assertEqual(r1['review_id'], r2['review_id'])
        self.assertEqual(before, p.read_bytes()); self.assertEqual(lock, read_json(self.repo / 'inventory/source-lock.json'))
        self.assertEqual('overlap', r1['changes'][0]['kind'])

    def test_review_reject_advances_reviewed_not_imported(self):
        source, package = self.setup_upstream()
        self.upstream_commit(source, package, 'New upstream\n')
        report = upstream.pull(self.repo, ['sample'], self.cache, allow_local=True)[0]
        decisions = self.root / 'decisions.json'
        write_json(decisions, {r['id']: {'action': 'reject'} for r in report['changes']})
        receipt = upstream.apply_review(self.repo, report['review_id'], decisions)
        self.assertTrue(receipt['complete'])
        self.assertIn('Original', (self.repo / 'skills/sample/SKILL.md').read_text())
        lock = read_json(self.repo / 'inventory/source-lock.json')['sources']['sample:original']
        self.assertNotEqual(lock['imported_commit'], lock['baseline_commit'])
        next_review = upstream.pull(self.repo, ['sample'], self.cache, allow_local=True)[0]
        self.assertEqual('local-only', next_review['changes'][0]['kind'])

    def test_stale_review_and_missing_baseline_stop(self):
        with self.assertRaisesRegex(Problem, 'self-origin'):
            upstream.pull(self.repo, ['sample'], self.cache, allow_local=True)
        source, package = self.setup_upstream()
        self.upstream_commit(source, package, 'New upstream\n')
        report = upstream.pull(self.repo, ['sample'], self.cache, allow_local=True)[0]
        p = self.repo / 'skills/sample/SKILL.md'; p.write_text(p.read_text() + 'edited after review')
        decisions = self.root / 'decisions.json'; write_json(decisions, {})
        with self.assertRaisesRegex(Problem, 'Stale review'):
            upstream.apply_review(self.repo, report['review_id'], decisions)

    def test_publish_dry_run_and_topic_push(self):
        p = self.repo / 'skills/sample/SKILL.md'; p.write_text(p.read_text() + 'Published change')
        git(self.repo, 'add', str(p))
        head = git(self.repo, 'rev-parse', 'HEAD')
        result = publish.publish(self.repo, self.cache, 'skills/test', 'Update skill', True)
        self.assertEqual('validated', result['status']); self.assertEqual(head, git(self.repo, 'rev-parse', 'HEAD'))
        result = publish.publish(self.repo, self.cache, 'skills/test', 'Update skill')
        self.assertEqual('pushed', result['status'])
        self.assertEqual('skills/test', git(self.repo, 'branch', '--show-current').strip())
        self.assertEqual(head.strip(), git(self.remote, 'rev-parse', 'refs/heads/main').strip())

    def test_publish_refuses_unstaged_and_direct_main(self):
        with self.assertRaisesRegex(Problem, 'direct distribution'):
            publish.publish(self.repo, self.cache, message='test')
        p = self.repo / 'skills/sample/SKILL.md'; p.write_text(p.read_text() + 'Unstaged')
        with self.assertRaisesRegex(Problem, 'differ from the index'):
            publish.publish(self.repo, self.cache, 'skills/test', 'test')


    def test_switching_maintenance_preserves_baseline(self):
        source, package = self.setup_upstream('community-maintained')
        before = read_json(self.repo / 'inventory/source-lock.json')['sources']['sample:original']['baseline_commit']
        result = upstream.set_maintenance(self.repo, 'sample', 'self-maintained', self.cache, allow_local=True)
        self.assertEqual('community-origin', result['origin'])
        p = self.repo / 'skills/sample/SKILL.md'; p.write_text(p.read_text() + 'Our edit')
        self.upstream_commit(source, package, 'Their edit')
        self.assertEqual('review', upstream.pull(self.repo, ['sample'], self.cache, allow_local=True)[0]['mode'])
        after = read_json(self.repo / 'inventory/source-lock.json')['sources']['sample:original']['baseline_commit']
        self.assertEqual(before, after)
        with self.assertRaisesRegex(Problem, 'customizations'):
            upstream.set_maintenance(self.repo, 'sample', 'community-maintained', self.cache, allow_local=True)

    def test_partial_review_preserves_accepted_and_pending_changes(self):
        source, package = self.setup_upstream()
        (package / 'one.txt').write_text('one'); (package / 'two.txt').write_text('two')
        git(source, 'add', '.'); git(source, 'commit', '-qm', 'two new references')
        report = upstream.pull(self.repo, ['sample'], self.cache, allow_local=True)[0]
        changes = {r['path']: r['id'] for r in report['changes']}
        decisions = self.root / 'decisions.json'
        write_json(decisions, {changes['one.txt']: {'action': 'accept'}})
        receipt = upstream.apply_review(self.repo, report['review_id'], decisions)
        self.assertFalse(receipt['complete'])
        report2 = upstream.pull(self.repo, ['sample'], self.cache, allow_local=True)[0]
        write_json(decisions, {changes['two.txt']: {'action': 'reject'}})
        receipt2 = upstream.apply_review(self.repo, report2['review_id'], decisions)
        self.assertTrue(receipt2['complete'])
        self.assertTrue((self.repo / 'skills/sample/one.txt').exists())
        self.assertFalse((self.repo / 'skills/sample/two.txt').exists())

    def test_install_rolls_back_on_link_failure(self):
        source = self.repo
        before = snapshot(self.home)
        actual = Path.symlink_to
        calls = []
        def fail(path, target, **kwargs):
            calls.append(path)
            if len(calls) == 2:
                raise OSError('simulated link failure')
            return actual(path, target, **kwargs)
        with patch.object(Path, 'symlink_to', fail), self.assertRaisesRegex(OSError, 'simulated'):
            distribution.activate(self.repo, source, self.home, ('codex',), 'test', 'development')
        self.assertEqual(before, snapshot(self.home))

    def test_cleanup_restore_refuses_newer_content(self):
        distribution.install(self.repo, self.home, ('claude',))
        target = (self.home / '.claude/skills/sample/SKILL.md').resolve()
        command = self.home / '.claude/commands/sample.md'; command.parent.mkdir(); command.symlink_to(target)
        state = distribution.journal(self.home); state['links']['.claude/commands/sample.md'] = str(target)
        write_json(self.home / '.personal-skills/install-state.json', state)
        report = cleanup.apply(self.repo, self.home, ('claude',))
        command.write_text('new command')
        with self.assertRaisesRegex(Problem, 'overwrite newer'):
            cleanup.restore(self.home, report['run_id'])
        self.assertEqual('new command', command.read_text())

    def test_publish_verification_failure_preserves_index_and_branch(self):
        (self.repo / 'Makefile').write_text('verify:\n\t@false\n')
        git(self.repo, 'add', '.')
        tree = git(self.repo, 'write-tree'); head = git(self.repo, 'rev-parse', 'HEAD')
        with self.assertRaisesRegex(Problem, 'verification failed'):
            publish.publish(self.repo, self.cache, 'skills/test', 'bad')
        self.assertEqual(tree, git(self.repo, 'write-tree')); self.assertEqual(head, git(self.repo, 'rev-parse', 'HEAD'))


if __name__ == '__main__':
    unittest.main()
