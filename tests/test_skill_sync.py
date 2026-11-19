from pathlib import Path
import tempfile
import unittest

from scripts import skill_sync as sync
from scripts.skill_manager.common import read_json, write_json


class SkillSyncTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.repo = self.root / "repo"
        self.home = self.root / "home"
        self.home.mkdir()
        (self.repo / "inventory").mkdir(parents=True)
        self.skill("sample")
        self.skill("interaction-catalog")
        entries = [
            {"id": name, "path": f"skills/{name}", "origin": "self-origin",
             "maintenance": "self-maintained", "maintainer": "tests", "capability": name,
             "source": {"repository": ".", "skill_path": f"skills/{name}"}}
            for name in ("sample", "interaction-catalog")
        ]
        write_json(self.repo / "inventory/skill-policy.json", {"version": 1, "skills": entries})
        self.refresh()

    def skill(self, name):
        folder = self.repo / "skills" / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "SKILL.md").write_text(f"---\nname: {folder.name}\ndescription: Test skill.\n---\n{name} instructions\n")
        (folder / "evals").mkdir(exist_ok=True)
        (folder / "evals/.gitkeep").touch()
        return folder

    def refresh(self):
        sync.refresh_catalog(self.repo)

    def test_real_repository_validates(self):
        self.assertEqual([], sync.validate(sync.REPO_ROOT))

    def test_manifest_cannot_diverge_by_harness(self):
        value = read_json(self.repo / "inventory/agent-skills.json")
        value["harnesses"].remove("pi")
        write_json(self.repo / "inventory/agent-skills.json", value)
        self.assertTrue(sync.validate(self.repo))

    def test_nested_skills_have_unambiguous_catalog_links(self):
        self.skill("bundle/nested/sample")
        self.refresh()
        catalog = (self.repo / "skills/interaction-catalog/references/catalog.md").read_text()
        self.assertIn("`bundle/nested/sample`", catalog)
        self.assertIn("../../bundle/nested/sample/SKILL.md", catalog)

    def test_unsafe_state_path_is_rejected(self):
        write_json(self.home / ".personal-skills/install-state.json", {"links": {"../escape": "/somewhere"}})
        with self.assertRaisesRegex(ValueError, "Unsafe path"):
            sync.installation_state(self.home)

if __name__ == "__main__":
    unittest.main()
