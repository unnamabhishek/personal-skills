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

            with mock.patch.multiple(
                skill_sync,
                REPO_ROOT=repo,
                SKILLS_ROOT=repo / "skills",
                CLAUDE_COMMANDS=repo / "commands" / "claude",
                AGENT_MANIFEST=repo / "inventory" / "agent-skills.json",
            ):
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(0, skill_sync.capture(agent_home))
                manifest = json.loads((repo / "inventory" / "agent-skills.json").read_text())
                self.assertEqual(["shared-skill"], manifest["agents"]["codex"])
                self.assertEqual(["shared-skill"], manifest["agents"]["claude"])
                self.assertTrue((repo / "skills" / "shared-skill" / "evals" / ".gitkeep").is_file())


if __name__ == "__main__":
    unittest.main()
