import importlib.util
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/skill_sync.py"
SPEC = importlib.util.spec_from_file_location("skill_sync", SCRIPT)
sync = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sync)


class SkillSyncTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.repo = self.root / "repo"
        self.home = self.root / "home"
        self.home.mkdir()
        (self.repo / "inventory").mkdir(parents=True)
        (self.repo / "commands/claude").mkdir(parents=True)
        self.skill("sample")
        self.skill("interaction-catalog")
        (self.repo / "commands/claude/sample.md").symlink_to("../../skills/sample/SKILL.md")
        for name in ("community-skills", "community-lock"):
            sync.write_json(self.repo / f"inventory/{name}.json", {"version": 1, "skills": []})
        self.refresh()

    def skill(self, name, content="Original", root=None):
        folder = (root or self.repo / "skills") / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "SKILL.md").write_text(f"---\nname: {folder.name}\ndescription: Test skill.\n---\n{content}\n")
        (folder / "evals").mkdir(exist_ok=True)
        (folder / "evals/.gitkeep").touch()
        return folder

    def refresh(self):
        with redirect_stdout(io.StringIO()):
            sync.refresh_catalog(self.repo)

    def install(self, dry_run=False):
        with redirect_stdout(io.StringIO()):
            sync.install(self.repo, self.home, dry_run)

    def community(self):
        entry = {"name": "sample-community", "source": "owner/repo", "agents": list(sync.HARNESSES)}
        self.skill(entry["name"])
        sync.write_json(self.repo / "inventory/community-skills.json", {"version": 1, "skills": [entry]})
        sync.write_json(self.repo / "inventory/community-lock.json", {"version": 1, "skills": [
            {**entry, "skill_path": "skills/sample-community/SKILL.md", "folder_hash": "old"}
        ]})
        self.refresh()
        return entry

    def snapshot(self):
        return {str(p.relative_to(self.repo)): (str(p.readlink()) if p.is_symlink() else p.read_bytes())
                for p in self.repo.rglob("*") if p.is_symlink() or p.is_file()}

    def test_real_repository_validates(self):
        self.assertEqual([], sync.validate(SCRIPT.parents[1]))

    def test_same_catalog_and_live_edits_across_harnesses(self):
        self.install()
        for root in sync.SKILL_ROOTS:
            self.assertTrue((self.home / root / "sample").is_symlink())
            self.assertTrue((self.home / root / "sample/SKILL.md").samefile(self.repo / "skills/sample/SKILL.md"))
        edited = self.home / ".pi/agent/skills/sample/SKILL.md"
        edited.write_text(edited.read_text() + "\nLearned correction.\n")
        self.assertIn("Learned correction", (self.home / ".claude/skills/sample/SKILL.md").read_text())
        self.assertEqual([], sync.check(self.repo, self.home))
        self.assertTrue((self.home / ".claude/commands/sample.md").samefile(edited))

    def test_existing_files_are_backed_up_and_unmanaged_files_survive(self):
        original = self.skill("sample", "Local changes", self.home / ".claude/skills")
        saved_text = (original / "SKILL.md").read_text()
        unrelated = self.skill("unrelated", root=self.home / ".claude/skills")
        command = self.home / ".claude/commands/sample.md"
        command.parent.mkdir(parents=True)
        command.write_text("local command")
        self.install()
        backups = list((self.home / ".personal-skills-backups").glob("*/.claude/skills/sample/SKILL.md"))
        self.assertEqual(1, len(backups))
        self.assertEqual(saved_text, backups[0].read_text())
        self.assertTrue(unrelated.is_dir())
        self.assertEqual("local command", next((self.home / ".personal-skills-backups").glob("*/.claude/commands/sample.md")).read_text())
        self.install()
        self.assertEqual(1, len(list((self.home / ".personal-skills-backups").iterdir())))

    def test_dry_run_has_no_side_effects(self):
        self.install(dry_run=True)
        self.assertEqual([], list(self.home.iterdir()))

    def test_codex_claude_install_leaves_pi_directory_absent(self):
        with redirect_stdout(io.StringIO()):
            sync.install(self.repo, self.home, harnesses=("codex", "claude"))
        self.assertFalse((self.home / ".pi").exists())
        self.assertEqual([], sync.check(self.repo, self.home, harnesses=("codex", "claude")))
        state = sync.installation_state(self.home)
        self.assertEqual(["codex", "claude"], state["harnesses"])
        self.assertFalse(any(key.startswith(".pi/") for key in state["links"]))

    def test_scoped_install_preserves_existing_pi_links_and_state(self):
        self.install()
        before = {key: value for key, value in sync.installation_state(self.home)["links"].items() if key.startswith(".pi/")}
        pi_links = {key: (self.home / key).lstat().st_mtime_ns for key in before}
        with redirect_stdout(io.StringIO()):
            sync.install(self.repo, self.home, harnesses=("codex", "claude"))
        after = sync.installation_state(self.home)
        self.assertEqual(before, {key: value for key, value in after["links"].items() if key.startswith(".pi/")})
        self.assertEqual(pi_links, {key: (self.home / key).lstat().st_mtime_ns for key in before})
        self.assertEqual(list(sync.HARNESSES), after["harnesses"])

    def test_same_content_copy_is_drift(self):
        self.install()
        path = self.home / ".pi/agent/skills/sample"
        path.unlink()
        shutil.copytree(self.repo / "skills/sample", path)
        self.assertTrue(any(str(path) in error for error in sync.check(self.repo, self.home)))

    def test_install_rolls_back_replaced_files_on_failure(self):
        self.skill("sample", "User content", self.home / ".agents/skills")
        before = (self.home / ".agents/skills/sample/SKILL.md").read_text()
        real = Path.symlink_to

        def fail_one(path, *args, **kwargs):
            if str(path).endswith(".codex/skills/sample"):
                raise OSError("simulated failure")
            return real(path, *args, **kwargs)

        with mock.patch.object(Path, "symlink_to", fail_one), self.assertRaises(OSError):
            self.install()
        self.assertFalse((self.home / ".agents/skills/sample").is_symlink())
        self.assertEqual(before, (self.home / ".agents/skills/sample/SKILL.md").read_text())
        self.assertFalse((self.home / ".personal-skills/install-state.json").exists())

    def test_retired_managed_links_are_removed_without_touching_other_skills(self):
        self.install()
        self.skill("unmanaged", root=self.home / ".pi/agent/skills")
        (self.repo / "commands/claude/sample.md").unlink()
        shutil.rmtree(self.repo / "skills/sample")
        self.refresh()
        self.assertTrue(sync.check(self.repo, self.home))
        self.install()
        for root in sync.SKILL_ROOTS:
            self.assertFalse((self.home / root / "sample").is_symlink())
        self.assertTrue((self.home / ".pi/agent/skills/unmanaged").is_dir())
        self.assertEqual([], sync.check(self.repo, self.home))

    def test_modified_retired_destination_blocks_before_any_replacement(self):
        self.install()
        target = self.home / ".pi/agent/skills/sample"
        target.unlink()
        self.skill("sample", "Do not overwrite", self.home / ".pi/agent/skills")
        (self.repo / "commands/claude/sample.md").unlink()
        shutil.rmtree(self.repo / "skills/sample")
        self.refresh()
        with self.assertRaisesRegex(ValueError, "Retired managed path was modified"):
            self.install()
        self.assertIn("Do not overwrite", (target / "SKILL.md").read_text())

    def test_manifest_cannot_diverge_by_harness(self):
        value = sync.read_json(self.repo / "inventory/agent-skills.json")
        value["harnesses"].remove("pi")
        sync.write_json(self.repo / "inventory/agent-skills.json", value)
        self.assertTrue(sync.validate(self.repo))

    def test_nested_skills_have_unambiguous_catalog_links(self):
        self.skill("bundle/nested/sample")
        self.refresh()
        catalog = (self.repo / "skills/interaction-catalog/references/catalog.md").read_text()
        self.assertIn("`bundle/nested/sample`", catalog)
        self.assertIn("../../bundle/nested/sample/SKILL.md", catalog)

    def test_update_stages_before_replacing_and_keeps_personal_edits(self):
        self.community()
        self.install()
        personal = self.repo / "skills/sample/SKILL.md"
        personal.write_text(personal.read_text() + "\nPersonal learning.\n")

        def fetch(entry, stage):
            self.assertIn("Original", (self.repo / "skills/sample-community/SKILL.md").read_text())
            return self.skill(entry["name"], "Upstream update", stage / ".agents/skills")

        with mock.patch.object(sync, "fetch_skill", side_effect=fetch), redirect_stdout(io.StringIO()):
            sync.update_community(self.repo)
        self.assertIn("Personal learning", personal.read_text())
        self.assertIn("Upstream update", (self.home / ".pi/agent/skills/sample-community/SKILL.md").read_text())
        lock = sync.read_json(self.repo / "inventory/community-lock.json")["skills"][0]
        self.assertEqual("sha256-tree", lock["hash_format"])
        self.assertEqual(sync.tree_digest(self.repo / "skills/sample-community"), lock["folder_hash"])
        self.assertEqual([], sync.check(self.repo, self.home))

    def test_failed_download_leaves_repo_unchanged(self):
        self.community()
        before = self.snapshot()
        with mock.patch.object(sync, "fetch_skill", side_effect=OSError("network failure")), redirect_stdout(io.StringIO()):
            with self.assertRaises(OSError):
                sync.update_community(self.repo)
        self.assertEqual(before, self.snapshot())

    def test_update_dry_run_does_not_fetch_or_write(self):
        self.community()
        before = self.snapshot()
        with mock.patch.object(sync, "fetch_skill") as fetch, redirect_stdout(io.StringIO()):
            sync.update_community(self.repo, dry_run=True)
        fetch.assert_not_called()
        self.assertEqual(before, self.snapshot())

    def test_dirty_community_snapshot_blocks_before_fetch(self):
        self.community()
        (self.repo / ".git").mkdir()
        with mock.patch.object(sync.subprocess, "run", return_value=mock.Mock(stdout=" M skills/sample-community/SKILL.md\n")), mock.patch.object(sync, "fetch_skill") as fetch, redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, "Save/reconcile"):
                sync.update_community(self.repo)
        fetch.assert_not_called()

    def test_snapshot_commit_failure_rolls_back_content_and_lock(self):
        self.community()
        before = self.snapshot()
        real = Path.rename

        def fail_manifest(path, destination):
            if ".community-" in str(path) and str(path).endswith("repository/inventory/agent-skills.json"):
                raise OSError("simulated commit failure")
            return real(path, destination)

        with mock.patch.object(sync, "fetch_skill", side_effect=lambda e, s: self.skill(e["name"], "New", s)), mock.patch.object(Path, "rename", fail_manifest), redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(OSError, "simulated commit failure"):
                sync.update_community(self.repo)
        self.assertEqual(before, self.snapshot())

    def test_global_parent_cannot_write_into_canonical_repository(self):
        (self.home / ".agents").mkdir()
        (self.home / ".agents/skills").symlink_to(self.repo / "skills")
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "parent points into"):
            self.install()
        self.assertEqual(before, self.snapshot())

    def test_upstream_installer_is_project_scoped_in_staging(self):
        entry = self.community()
        stage = self.root / "download"
        stage.mkdir()
        expected = self.skill(entry["name"], root=stage / ".agents/skills")
        with mock.patch.object(sync.subprocess, "run") as run:
            self.assertEqual(expected, sync.fetch_skill(entry, stage))
        args, kwargs = run.call_args
        self.assertNotIn("-g", args[0])
        self.assertEqual(stage, kwargs["cwd"])
        self.assertTrue(kwargs["check"])

    def test_update_retirement_preserves_old_snapshot(self):
        self.community()
        sync.write_json(self.repo / "inventory/community-skills.json", {"version": 1, "skills": []})
        with redirect_stdout(io.StringIO()):
            sync.update_community(self.repo)
        self.assertFalse((self.repo / "skills/sample-community").exists())
        self.assertEqual(1, len(list((self.repo / ".personal-skills-backups").glob("*/skills/sample-community/SKILL.md"))))
        self.assertEqual([], sync.validate(self.repo))

    def test_secret_guard_rejects_download_without_changing_repo(self):
        entry = self.community()
        before = self.snapshot()
        with mock.patch.object(sync, "fetch_skill", side_effect=lambda e, s: self.skill(e["name"], "ghp_" + "a" * 36, s)), redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, "Possible secrets"):
                sync.update_community(self.repo)
        self.assertEqual(before, self.snapshot())

    def test_unsafe_state_path_is_rejected(self):
        sync.write_json(self.home / ".personal-skills/install-state.json", {"links": {"../escape": "/somewhere"}})
        with self.assertRaisesRegex(ValueError, "Unsafe path"):
            self.install()

    def test_retired_capture_cannot_overwrite_repository(self):
        with mock.patch.object(sys, "argv", [str(SCRIPT), "capture"]), mock.patch("sys.stderr", new_callable=io.StringIO) as stderr:
            self.assertEqual(1, sync.main())
            self.assertIn("Bulk capture is retired", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
