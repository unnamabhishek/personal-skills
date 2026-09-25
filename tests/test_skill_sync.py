import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "skill_sync.py"
SPEC = importlib.util.spec_from_file_location("skill_sync", SCRIPT)
skill_sync = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(skill_sync)


class SkillSyncTests(unittest.TestCase):
    def test_repository_layout_is_valid(self):
        self.assertEqual([], skill_sync.validate())

    def test_install_and_check_in_isolated_home(self):
        with tempfile.TemporaryDirectory() as directory:
            agent_home = Path(directory)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(0, skill_sync.install(agent_home, dry_run=False))
                self.assertEqual(0, skill_sync.check(agent_home))

    def test_install_community_copies_pinned_skills_to_all_targets(self):
        with tempfile.TemporaryDirectory() as home_directory, tempfile.TemporaryDirectory() as repo_directory:
            agent_home = Path(home_directory)
            repo = Path(repo_directory)
            package = repo / "skills" / "sample-community"
            package.mkdir(parents=True)
            (package / "SKILL.md").write_text("---\nname: sample-community\ndescription: Test.\n---\n", encoding="utf-8")
            (package / "evals").mkdir()
            inventory = repo / "inventory"
            inventory.mkdir()
            community_manifest = inventory / "community-skills.json"
            community_manifest.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "skills": [
                            {
                                "name": "sample-community",
                                "source": "owner/repo",
                                "agents": ["codex", "claude"],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            community_lock = inventory / "community-lock.json"
            community_lock.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "skills": [
                            {
                                "name": "sample-community",
                                "source": "owner/repo",
                                "agents": ["codex", "claude"],
                                "skill_path": "SKILL.md",
                                "folder_hash": "abc",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            agent_manifest = inventory / "agent-skills.json"
            agent_manifest.write_text(
                json.dumps({"version": 1, "agents": {"codex": ["sample-community"], "claude": ["sample-community"]}}),
                encoding="utf-8",
            )
            commands = repo / "commands" / "claude"
            commands.mkdir(parents=True)

            with mock.patch.multiple(
                skill_sync,
                REPO_ROOT=repo,
                SKILLS_ROOT=repo / "skills",
                CLAUDE_COMMANDS=commands,
                AGENT_MANIFEST=agent_manifest,
                COMMUNITY_MANIFEST=community_manifest,
                COMMUNITY_LOCK=community_lock,
            ):
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(0, skill_sync.install_community(agent_home, dry_run=False))
                    self.assertEqual(0, skill_sync.check_community(agent_home))
                for root in (".agents", ".codex", ".claude"):
                    self.assertTrue((agent_home / root / "skills" / "sample-community" / "SKILL.md").is_file())
                stale = agent_home / ".codex" / "skills" / "sample-community" / "stale.txt"
                stale.write_text("from another version", encoding="utf-8")
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(1, skill_sync.check_community(agent_home))
                    self.assertEqual(0, skill_sync.install_community(agent_home, dry_run=False))
                    self.assertEqual(0, skill_sync.check_community(agent_home))
                self.assertFalse(stale.exists())

    def test_update_community_dry_run_adds_desired_and_removes_retired(self):
        with tempfile.TemporaryDirectory() as home_directory, tempfile.TemporaryDirectory() as repo_directory:
            agent_home = Path(home_directory)
            inventory = Path(repo_directory) / "inventory"
            inventory.mkdir()
            desired = inventory / "community-skills.json"
            desired.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "skills": [
                            {"name": "new-skill", "source": "owner/repo", "agents": ["codex", "claude"]}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            lock = inventory / "community-lock.json"
            lock.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "skills": [
                            {
                                "name": "old-skill",
                                "source": "old/repo",
                                "agents": ["codex", "claude"],
                                "skill_path": "SKILL.md",
                                "folder_hash": "abc",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            with mock.patch.multiple(skill_sync, COMMUNITY_MANIFEST=desired, COMMUNITY_LOCK=lock):
                output = io.StringIO()
                with redirect_stdout(output):
                    self.assertEqual(0, skill_sync.update_community(agent_home, dry_run=True))
            rendered = output.getvalue()
            self.assertIn("npx skills remove old-skill", rendered)
            self.assertIn("npx skills add owner/repo --skill new-skill", rendered)
            self.assertIn("-a codex -a claude-code", rendered)

    def test_update_community_installs_missing_skill_for_both_agents(self):
        with tempfile.TemporaryDirectory() as home_directory, tempfile.TemporaryDirectory() as repo_directory:
            agent_home = Path(home_directory)
            inventory = Path(repo_directory) / "inventory"
            inventory.mkdir()
            desired = inventory / "community-skills.json"
            desired.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "skills": [
                            {"name": "new-skill", "source": "owner/repo", "agents": ["codex", "claude"]}
                        ],
                    }
                ),
                encoding="utf-8",
            )
            lock = inventory / "community-lock.json"
            lock.write_text(json.dumps({"version": 1, "skills": []}), encoding="utf-8")

            def fake_installer(_command, _dry_run):
                package = agent_home / ".agents" / "skills" / "new-skill"
                package.mkdir(parents=True)
                (package / "SKILL.md").write_text(
                    "---\nname: new-skill\ndescription: Test.\n---\n", encoding="utf-8"
                )

            with mock.patch.multiple(skill_sync, COMMUNITY_MANIFEST=desired, COMMUNITY_LOCK=lock):
                with mock.patch.object(skill_sync, "run_skills_command", side_effect=fake_installer):
                    with redirect_stdout(io.StringIO()):
                        self.assertEqual(0, skill_sync.update_community(agent_home, dry_run=False))
            for root in (".agents", ".codex", ".claude"):
                self.assertTrue((agent_home / root / "skills" / "new-skill" / "SKILL.md").is_file())

    def test_update_community_removes_retired_managed_skill(self):
        with tempfile.TemporaryDirectory() as home_directory, tempfile.TemporaryDirectory() as repo_directory:
            agent_home = Path(home_directory)
            inventory = Path(repo_directory) / "inventory"
            inventory.mkdir()
            desired = inventory / "community-skills.json"
            desired.write_text(json.dumps({"version": 1, "skills": []}), encoding="utf-8")
            lock = inventory / "community-lock.json"
            lock.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "skills": [
                            {
                                "name": "old-skill",
                                "source": "old/repo",
                                "agents": ["codex", "claude"],
                                "skill_path": "SKILL.md",
                                "folder_hash": "abc",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            for root in (".agents", ".codex", ".claude"):
                package = agent_home / root / "skills" / "old-skill"
                package.mkdir(parents=True)
                (package / "SKILL.md").write_text("old", encoding="utf-8")

            with mock.patch.multiple(skill_sync, COMMUNITY_MANIFEST=desired, COMMUNITY_LOCK=lock):
                with mock.patch.object(skill_sync, "run_skills_command") as installer:
                    with redirect_stdout(io.StringIO()):
                        self.assertEqual(0, skill_sync.update_community(agent_home, dry_run=False))
            installer.assert_called_once_with(
                [
                    "npx",
                    "skills",
                    "remove",
                    "old-skill",
                    "-g",
                    "-y",
                    "-a",
                    "codex",
                    "-a",
                    "claude-code",
                ],
                False,
            )
            for root in (".agents", ".codex", ".claude"):
                self.assertFalse((agent_home / root / "skills" / "old-skill").exists())

    def test_check_detects_command_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            agent_home = Path(directory)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(0, skill_sync.install(agent_home, dry_run=False))
            command = skill_sync.visible_files(skill_sync.CLAUDE_COMMANDS)[0]
            installed = agent_home / ".claude" / "commands" / command.name
            installed.write_text("changed", encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(1, skill_sync.check(agent_home))

    def test_secret_guard_flags_recognizable_token(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "example.txt").write_text("ghp_" + "a" * 36, encoding="utf-8")
            self.assertEqual(["GitHub token: example.txt"], skill_sync.find_secrets(root))

    def test_prune_runtime_state_only_removes_configured_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outputs = root / "vibe" / "outputs"
            assets = root / "vibe" / "assets"
            outputs.mkdir(parents=True)
            assets.mkdir(parents=True)
            (outputs / "receipt.json").write_text("{}", encoding="utf-8")
            (assets / "keep.txt").write_text("keep", encoding="utf-8")
            skill_sync.prune_runtime_state(root)
            self.assertFalse(outputs.exists())
            self.assertTrue((assets / "keep.txt").is_file())

    def test_capture_deduplicates_shared_skill_and_adds_evals(self):
        with tempfile.TemporaryDirectory() as home_directory, tempfile.TemporaryDirectory() as repo_directory:
            agent_home = Path(home_directory)
            repo = Path(repo_directory)
            shared = agent_home / ".codex" / "skills" / "shared-skill"
            shared.mkdir(parents=True)
            (shared / "SKILL.md").write_text("---\nname: shared-skill\ndescription: Test skill.\n---\n", encoding="utf-8")
            claude_skills = agent_home / ".claude" / "skills"
            claude_skills.mkdir(parents=True)
            (claude_skills / "shared-skill").symlink_to(shared)
            commands = agent_home / ".claude" / "commands"
            commands.mkdir(parents=True)
            (commands / "sample.md").write_text("sample", encoding="utf-8")
            inventory = repo / "inventory"
            inventory.mkdir()
            community_manifest = inventory / "community-skills.json"
            community_manifest.write_text(json.dumps({"version": 1, "skills": []}), encoding="utf-8")
            community_lock = inventory / "community-lock.json"
            community_lock.write_text(json.dumps({"version": 1, "skills": []}), encoding="utf-8")

            with mock.patch.multiple(
                skill_sync,
                REPO_ROOT=repo,
                SKILLS_ROOT=repo / "skills",
                CLAUDE_COMMANDS=repo / "commands" / "claude",
                AGENT_MANIFEST=repo / "inventory" / "agent-skills.json",
                COMMUNITY_MANIFEST=community_manifest,
                COMMUNITY_LOCK=community_lock,
            ):
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(0, skill_sync.capture(agent_home))
                manifest = json.loads((repo / "inventory" / "agent-skills.json").read_text())
                self.assertEqual(["shared-skill"], manifest["agents"]["codex"])
                self.assertEqual(["shared-skill"], manifest["agents"]["claude"])
                self.assertTrue((repo / "skills" / "shared-skill" / "evals" / ".gitkeep").is_file())


if __name__ == "__main__":
    unittest.main()
