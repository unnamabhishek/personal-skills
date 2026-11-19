"""Integration tests use local bare remotes and isolated homes; no live account writes."""
from __future__ import annotations

import base64
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import skill_sync as legacy
from scripts.skill_manager import catalog, cleanup, cli, distribution, local_skills, sources, upstream, workflows
from scripts.skill_manager.common import Problem, digest, git, read_json, snapshot, write_json


class ManagerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / 'repo'
        self.home = self.root / 'home'
        self.repo.mkdir(); self.home.mkdir()
        git(self.repo, 'init', '-q')
        git(self.repo, 'symbolic-ref', 'HEAD', 'refs/heads/main')
        git(self.repo, 'config', 'user.email', 'test@example.invalid')
        git(self.repo, 'config', 'user.name', 'Test')
        self.make_skill('sample', 'Original\n')
        self.make_skill('interaction-catalog', 'Catalog workflow\n')
        entry = {'id': 'sample', 'path': 'skills/sample', 'status': 'active', 'origin': 'self-origin',
                 'maintenance': 'self-maintained', 'maintainer': 'test', 'capability': 'sample',
                 'source': {'repository': '.', 'skill_path': 'skills/sample'}}
        pending = {'id': 'interaction-catalog', 'path': 'skills/interaction-catalog', 'status': 'pending'}
        write_json(self.repo / 'inventory/skill-policy.json', {'version': 1, 'skills': [entry, pending], 'aliases': {}})
        (self.repo / '.gitignore').write_text('.skillsctl/\n__pycache__/\n')
        self.commit('initial')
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
        git(source, 'init', '-q')
        git(source, 'symbolic-ref', 'HEAD', 'refs/heads/main')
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
        commit, files = upstream.normalized_source(entry, entry['upstreams'][0], self.cache, True, revision)
        write_json(self.repo / 'inventory/source-lock.json', {'version': 1, 'sources': {'sample:original': {
            'baseline_commit': commit, 'baseline_digest': digest(files),
            'policy_digest': upstream.policy_fingerprint(entry), 'imported_commit': commit,
        }}})
        return source, package

    def upstream_commit(self, source, package, body):
        (package / 'SKILL.md').write_text('---\nname: sample\ndescription: Test workflow.\n---\n' + body)
        git(source, 'add', '.')
        git(source, 'commit', '-qm', body[:20])


    def prepare_review(self):
        entry = catalog.entries(self.repo)['sample']
        source = entry['upstreams'][0]
        lock = read_json(self.repo / 'inventory/source-lock.json')['sources']['sample:original']
        base = upstream.baseline(entry, source, lock, self.cache, True)
        commit, files = upstream.normalized_source(entry, source, self.cache, True)
        return upstream.save_review(self.repo, entry, source, lock, base,
                                    snapshot(self.repo / entry['path']), files, commit)

    def invoke(self, *args):
        output = io.StringIO()
        with patch.object(Path, 'cwd', return_value=self.repo), redirect_stdout(output):
            project = ['--project', str(self.repo)] if args[0] == 'diff-upstream' else []
            code = cli.main(['--repo', str(self.repo), '--home', str(self.home), '--json', *args, *project])
        return code, json.loads(output.getvalue())

    def local_skill(self, name, body, root='.claude/skills'):
        package = self.home / root / name
        package.mkdir(parents=True)
        (package / 'SKILL.md').write_text(f'---\nname: {name}\ndescription: Local skill.\n---\n{body}\n')
        return package

    def test_diff_lists_paths_patch_stat_and_selectors(self):
        path = self.local_skill('sample', 'Local change', '.cursor/skills')
        other = self.local_skill('sample', 'Competing change')
        (path / 'data.bin').write_bytes(b'\0extra')
        (path / 'no-newline.txt').write_text('Text without newline')
        credential = 'AKIA' + '0' * 16
        (path / 'redacted.txt').write_text(credential)
        git(self.repo, 'branch', 'comparison')
        code, diff = self.invoke('diff-upstream', '--branch', 'comparison', '--skills', 'sample')
        self.assertEqual(code, 0, diff)
        row = diff['skills'][0]
        self.assertEqual(row['status'], 'ambiguous')
        self.assertEqual({str(path), str(other)}, {item['path'] for item in row['local']})
        code, selected = self.invoke('diff-upstream', '--skills', str(path / 'SKILL.md'))
        self.assertEqual(code, 0)
        files = selected['skills'][0]['changes'][0]['files']
        self.assertIn('+Local change', files[0]['patch'])
        self.assertEqual(files[1]['detail'], 'Binary files differ')
        self.assertIn('+Text without newline\n\\ No newline at end of file\n', files[2]['patch'])
        review = upstream.changes({}, {}, snapshot(path))
        self.assertEqual(next(row for row in review if row['path'] == 'redacted.txt')['upstream_diff'],
                         files[3]['detail'])
        self.assertNotIn(credential, json.dumps(selected))
        _, report = self.invoke('diff-upstream', '--stat', '--skills', str(path))
        self.assertNotIn('patch', report['skills'][0]['changes'][0]['files'][0])

    def test_pull_defaults_all_and_preserves_selective_revisions(self):
        second = self.make_skill('other', 'Other original')
        policy = catalog.policy(self.repo)
        policy['skills'].append(dict(policy['skills'][0], id='other', path='skills/other',
                                     capability='other', source={'repository': '.', 'skill_path': 'skills/other'}))
        write_json(self.repo / 'inventory/skill-policy.json', policy)
        first = self.commit('Two skills')
        code, report = self.invoke('pull-upstream', '--dry-run')
        self.assertEqual(code, 0, report)
        self.assertEqual(report['commit'], first)
        self.assertEqual(len(report['actions']), 6)
        self.assertFalse((self.home / '.personal-skills').exists())
        self.assertEqual(self.invoke('pull-upstream')[0], 0)
        for name in ('sample', 'other'):
            path = self.repo / 'skills' / name / 'SKILL.md'
            path.write_text(path.read_text() + 'New revision\n')
        tip = self.commit('Update two skills')
        self.assertEqual(self.invoke('pull-upstream', '--skills', str(second / 'SKILL.md'))[0], 0)
        state = distribution.journal(self.home)
        self.assertEqual(state['link_revisions']['.claude/skills/sample']['commit'], first)
        self.assertEqual(state['link_revisions']['.claude/skills/other']['commit'], tip)
        _, diff = self.invoke('diff-upstream', '--skills', 'sample', 'other')
        self.assertEqual([(r['skill'], r['status']) for r in diff['skills']], [('sample', 'older-install')])
        self.assertEqual(self.invoke('pull-upstream', '--skills', 'sample', 'typo')[0], 2)
        self.assertEqual(self.invoke('pull-upstream')[0], 0)
        self.assertEqual(self.invoke('diff-upstream')[1]['skills'], [])

    def test_push_batch_previews_then_preserves_index_and_reports_blocked(self):
        (self.home / '.personal-skills').mkdir()
        placeholder = self.repo / 'skills/sample/evals/.gitkeep'
        placeholder.parent.mkdir()
        placeholder.touch()
        self.commit('Keep the repository eval placeholder')
        git(self.repo, 'branch', 'before')
        approved = self.local_skill('approved', 'Selected skill', 'a custom skills folder')
        self.local_skill('unregistered', 'Source unknown')
        installed = self.local_skill('sample', 'Edited sample')
        policy = {'approved': {'path': str(approved), 'origin': 'self-origin',
                               'maintenance': 'self-maintained', 'maintainer': 'test', 'capability': 'approved'},
                  'sample': {'path': str(installed)}}
        decisions = self.root / 'decisions.json'
        write_json(decisions, policy)
        git(self.repo, 'config', 'remote.origin.url', str(self.root / 'missing-remote'))
        (self.repo / 'unrelated.txt').write_text('Staged and unrelated')
        git(self.repo, 'add', 'unrelated.txt')
        before = git(self.repo, 'status', '--porcelain')
        refs = git(self.repo, 'show-ref')
        index = (self.repo / '.git/index').read_bytes()
        code, preview = self.invoke('push-upstream', '--decisions', str(decisions), '--dry-run')
        self.assertEqual(code, 1, preview)
        self.assertEqual({item['skill'] for item in preview['changes']}, {'approved', 'sample'})
        self.assertEqual([item['skill'] for item in preview['blocked']], ['unregistered'])
        self.assertEqual(git(self.repo, 'status', '--porcelain'), before)
        self.assertFalse((self.repo / '.skillsctl').exists())
        code, applied = self.invoke('push-upstream', '--decisions', str(decisions))
        self.assertEqual(code, 1, applied)
        self.assertTrue((self.repo / '.agents/skills/approved').is_symlink())
        self.assertIn('Edited sample', (self.repo / 'skills/sample/SKILL.md').read_text())
        self.assertTrue(placeholder.is_file())
        self.assertEqual((self.repo / '.git/index').read_bytes(), index)
        self.assertEqual(git(self.repo, 'show-ref'), refs)
        self.assertEqual(self.invoke('push-upstream', '--decisions', str(decisions))[1]['changes'], [])

    def test_push_rollback_restores_working_files(self):
        local = self.local_skill('sample', 'Changed instructions')
        original = (self.repo / 'skills/sample/SKILL.md').read_bytes()
        rename = Path.rename

        def fail(path, target):
            if path.name == 'agent-skills.json' and 'tree' in path.parts:
                raise OSError('simulated batch failure')
            return rename(path, target)

        with patch.object(Path, 'rename', fail):
            code, report = self.invoke('push-upstream', '--skills', str(local))
        self.assertEqual(code, 2, report)
        self.assertIn('simulated batch failure', report['errors'][0])
        self.assertEqual((self.repo / 'skills/sample/SKILL.md').read_bytes(), original)
        self.assertFalse((self.repo / 'inventory/agent-skills.json').exists())

    def test_community_checkpoint_changes_without_file_changes(self):
        source, _ = self.setup_upstream('community-maintained')
        git(source, 'config', 'uploadpack.allowReachableSHA1InWant', 'true')
        entry = catalog.entries(self.repo)['sample']
        catalog_path = self.repo / 'inventory/skill-policy.json'
        policy = catalog.policy(self.repo)
        entry['upstreams'][0]['repository_url'] = 'https://example.test/skills'
        policy['skills'][0] = entry
        write_json(catalog_path, policy)
        lock_path = self.repo / 'inventory/source-lock.json'
        lock = read_json(lock_path)
        lock['sources']['sample:original']['policy_digest'] = upstream.policy_fingerprint(entry)
        write_json(lock_path, lock)
        self.commit('Register baseline')
        old = lock['sources']['sample:original']['baseline_commit']
        git(source, 'commit', '--allow-empty', '-qm', 'Revision without package changes')
        new = git(source, 'rev-parse', 'HEAD').strip()
        self.assertEqual(self.invoke('pull-upstream')[0], 0)
        decisions = self.root / 'decisions.json'
        write_json(decisions, {'sample': {'source': {'revision': new}}})
        fetch = upstream.fetch_source

        def local_fetch(record, cache, allow_local=False, revision=None):
            result = fetch({**record, 'repository_url': str(source)}, cache, True, revision)
            expected = cache / digest(record['repository_url'])
            if not expected.exists():
                expected.symlink_to(cache / digest(str(source)))
            return result

        with patch.object(upstream, 'fetch_source', side_effect=local_fetch):
            code, preview = self.invoke('push-upstream', '--decisions', str(decisions), '--dry-run')
            self.assertEqual(code, 0, preview)
            self.assertFalse(preview['changes'][0]['package_changed'])
            self.assertEqual(read_json(lock_path)['sources']['sample:original']['baseline_commit'], old)
            code, result = self.invoke('push-upstream', '--decisions', str(decisions))
            self.assertEqual(code, 0, result)
        self.assertEqual(read_json(lock_path)['sources']['sample:original']['baseline_commit'], new)
        self.commit('Review and commit version change')
        self.assertEqual(self.invoke('pull-upstream')[0], 0)
        _, diff = self.invoke('diff-upstream', '--branch', 'HEAD^', '--skills', 'sample')
        row = diff['skills'][0]
        self.assertEqual(row['status'], 'revision-changed')
        self.assertEqual(row['repository_revisions'], {'original': old})
        self.assertEqual(row['local'][0]['revisions'], {'original': new})
        self.assertEqual(row['changes'][0]['files'], [])

    def test_nested_skill_uses_its_public_name_and_canonical_path(self):
        bundle = self.repo / 'skills/bundle'
        bundle.mkdir()
        nested = self.make_skill('bundle/nested', 'Nested instructions')
        skill = nested / 'SKILL.md'
        skill.write_text(skill.read_text().replace('name: bundle/nested', 'name: nested'))
        (bundle / 'SKILL.md').write_text('---\nname: bundle\ndescription: Bundled source.\n---\nBundle.\n')
        policy = catalog.policy(self.repo)
        policy['skills'].extend([
            {'id': 'bundle', 'path': 'skills/bundle', 'status': 'pending'},
            dict(policy['skills'][0], id='bundle/nested', path='skills/bundle/nested',
                 capability='nested', source={'repository': '.', 'skill_path': 'skills/bundle/nested'}),
        ])
        write_json(self.repo / 'inventory/skill-policy.json', policy)
        self.commit('Add nested package')
        self.assertEqual(self.invoke('pull-upstream', '--skills', 'bundle/nested')[0], 0)
        installed = self.home / '.claude/skills/nested'
        (installed / 'SKILL.md').write_text(skill.read_text() + 'Edited on the machine\n')
        _, report = self.invoke('diff-upstream', '--skills', 'nested', '--stat')
        self.assertEqual(report['skills'][0]['repository_path'], 'skills/bundle/nested')
        code, result = self.invoke('push-upstream', '--skills', str(installed))
        self.assertEqual(code, 0, result)
        self.assertIn('Edited on the machine', skill.read_text())
        self.assertTrue((self.repo / '.agents/skills/nested').is_symlink())
        self.assertFalse((self.repo / 'skills/nested').exists())

    def test_push_preserves_an_edit_made_during_validation(self):
        path = self.local_skill('sample', 'Proposed change')
        canonical = self.repo / 'skills/sample/SKILL.md'
        validate = legacy.require_valid

        def edit_after_validation(stage):
            validate(stage)
            canonical.write_text(canonical.read_text() + 'Concurrent working-tree edit\n')

        with patch.object(legacy, 'require_valid', side_effect=edit_after_validation):
            code, report = self.invoke('push-upstream', '--skills', str(path))
        self.assertEqual(code, 2, report)
        self.assertIn('Canonical package changed during validation', report['errors'][0])
        self.assertIn('Concurrent working-tree edit', canonical.read_text())
        self.assertNotIn('Proposed change', canonical.read_text())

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


    def test_new_revision_cannot_replace_modified_previous_release(self):
        distribution.install(self.repo, self.home, ('codex',))
        installed = self.home / '.codex/skills/sample/SKILL.md'
        installed.write_text(installed.read_text() + 'Keep my change')
        source = self.repo / 'skills/sample/SKILL.md'
        source.write_text(source.read_text() + 'New distribution change')
        self.commit('new version')
        with self.assertRaisesRegex(Problem, 'modified or removed'):
            distribution.install(self.repo, self.home, ('codex',))
        self.assertIn('Keep my change', installed.read_text())

    def test_shared_harness_root_cannot_silently_mix_revisions(self):
        distribution.install(self.repo, self.home, ('codex', 'pi'))
        source = self.repo / 'skills/sample/SKILL.md'
        source.write_text(source.read_text() + 'New revision')
        self.commit('new version')
        with self.assertRaisesRegex(Problem, 'shares a skill directory'):
            distribution.install(self.repo, self.home, ('codex',))
        distribution.install(self.repo, self.home, ('codex', 'pi'))
        self.assertIn('New revision', (self.home / '.pi/agent/skills/sample/SKILL.md').read_text())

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
            sources.validate_sources(self.repo, self.cache, allow_local=True, previous_locks=previous)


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


    def test_review_only_preserves_local_and_checkpoint(self):
        source, package = self.setup_upstream()
        p = self.repo / 'skills/sample/SKILL.md'; p.write_text(p.read_text() + 'Our change\n')
        before = p.read_bytes(); lock = read_json(self.repo / 'inventory/source-lock.json')
        self.upstream_commit(source, package, 'Upstream change\n')
        r1 = self.prepare_review()
        r2 = self.prepare_review()
        self.assertEqual(r1['review_id'], r2['review_id'])
        self.assertEqual(before, p.read_bytes()); self.assertEqual(lock, read_json(self.repo / 'inventory/source-lock.json'))
        self.assertEqual('overlap', r1['changes'][0]['kind'])

    def test_review_reject_advances_reviewed_not_imported(self):
        source, package = self.setup_upstream()
        self.upstream_commit(source, package, 'New upstream\n')
        report = self.prepare_review()
        decisions = self.root / 'decisions.json'
        write_json(decisions, {r['id']: {'action': 'reject'} for r in report['changes']})
        receipt = upstream.apply_review(self.repo, report['review_id'], decisions)
        self.assertTrue(receipt['complete'])
        self.assertIn('Original', (self.repo / 'skills/sample/SKILL.md').read_text())
        lock = read_json(self.repo / 'inventory/source-lock.json')['sources']['sample:original']
        self.assertNotEqual(lock['imported_commit'], lock['baseline_commit'])
        next_review = self.prepare_review()
        self.assertEqual('local-only', next_review['changes'][0]['kind'])

    def test_stale_review_and_missing_baseline_stop(self):
        source, package = self.setup_upstream()
        self.upstream_commit(source, package, 'New upstream\n')
        report = self.prepare_review()
        p = self.repo / 'skills/sample/SKILL.md'; p.write_text(p.read_text() + 'edited after review')
        decisions = self.root / 'decisions.json'; write_json(decisions, {})
        with self.assertRaisesRegex(Problem, 'Stale review'):
            upstream.apply_review(self.repo, report['review_id'], decisions)


    def test_switching_maintenance_preserves_baseline(self):
        source, package = self.setup_upstream('community-maintained')
        before = read_json(self.repo / 'inventory/source-lock.json')['sources']['sample:original']['baseline_commit']
        result = upstream.set_maintenance(self.repo, 'sample', 'self-maintained', self.cache, allow_local=True)
        self.assertEqual('community-origin', result['origin'])
        p = self.repo / 'skills/sample/SKILL.md'; p.write_text(p.read_text() + 'Our edit')
        self.upstream_commit(source, package, 'Their edit')
        self.assertEqual('review', self.prepare_review()['mode'])
        after = read_json(self.repo / 'inventory/source-lock.json')['sources']['sample:original']['baseline_commit']
        self.assertEqual(before, after)
        with self.assertRaisesRegex(Problem, 'customizations'):
            upstream.set_maintenance(self.repo, 'sample', 'community-maintained', self.cache, allow_local=True)

    def test_partial_review_preserves_accepted_and_pending_changes(self):
        source, package = self.setup_upstream()
        (package / 'one.txt').write_text('one'); (package / 'two.txt').write_text('two')
        git(source, 'add', '.'); git(source, 'commit', '-qm', 'two new references')
        report = self.prepare_review()
        changes = {r['path']: r['id'] for r in report['changes']}
        decisions = self.root / 'decisions.json'
        write_json(decisions, {changes['one.txt']: {'action': 'accept'}})
        receipt = upstream.apply_review(self.repo, report['review_id'], decisions)
        self.assertFalse(receipt['complete'])
        report2 = self.prepare_review()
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
            distribution.activate(source, self.home, ('codex',), 'test')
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


if __name__ == '__main__':
    unittest.main()
