from __future__ import annotations

import importlib.util
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_ROOT / "scripts" / "generate_report.py"


def load_generator():
    spec = importlib.util.spec_from_file_location("complexity_report_generator", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


GENERATOR = load_generator()


def command(*args: str, cwd: Path, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=cwd, check=check, capture_output=True, text=True)


def git(repo: Path, *args: str) -> str:
    return command("git", *args, cwd=repo).stdout.strip()


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def make_fake_complexipy(root: Path, *, malformed: bool = False) -> Path:
    path = root / ("malformed-complexipy" if malformed else "complexipy")
    payload = "{not-json" if malformed else "records"
    write(
        path,
        f"""#!/usr/bin/env python3
import json
import re
import sys
from pathlib import Path

if "--version" in sys.argv:
    print("complexipy 99.0-test")
    raise SystemExit(0)

output = Path(sys.argv[sys.argv.index("--output") + 1])
if {malformed!r}:
    output.write_text({payload!r}, encoding="utf-8")
    raise SystemExit(0)

records = []
for source in Path.cwd().rglob("*.py"):
    for line_number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
        match = re.search(r"# complexity: ([A-Za-z0-9_.]+) ([0-9]+)", line)
        if match:
            records.append({{
                "path": source.relative_to(Path.cwd()).as_posix(),
                "name": match.group(1),
                "complexity": int(match.group(2)),
                "line_start": line_number,
                "line_end": line_number,
            }})
output.write_text(json.dumps(records), encoding="utf-8")
""",
    )
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def init_repo(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir()
    command("git", "init", "-b", "main", cwd=repo)
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "Test User")
    return repo


def commit_all(repo: Path, message: str) -> str:
    git(repo, "add", ".")
    git(repo, "commit", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def run_generator(repo: Path, binary: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return command(
        sys.executable,
        str(SCRIPT),
        "--repo",
        str(repo),
        "--complexipy-bin",
        str(binary),
        *extra,
        cwd=repo,
        check=False,
    )


class PureFunctionTests(unittest.TestCase):
    def test_slugify_is_stable_and_bounded(self) -> None:
        self.assertEqual(GENERATOR.slugify("Feature/Complex Plan", fallback="plan"), "feature-complex-plan")
        self.assertEqual(len(GENERATOR.slugify("x" * 100, fallback="plan")), 64)

    def test_compare_scores_classifies_changes(self) -> None:
        score = GENERATOR.FunctionScore
        current = [score("app.py", "up", 1, 1, 12), score("app.py", "new", 2, 2, 16)]
        base = [score("app.py", "up", 1, 1, 4), score("app.py", "gone", 3, 3, 8)]
        statuses = {(item.name, item.status) for item in GENERATOR.compare_scores(current, base)}
        self.assertEqual(statuses, {("up", "regressed"), ("new", "new"), ("gone", "removed")})

    def test_nested_json_is_normalized(self) -> None:
        payload = [{"path": "app.py", "functions": [{"name": "work", "complexity": 7, "line_start": 2}]}]
        scores = GENERATOR.normalize_complexipy_json(payload, Path("."))
        self.assertEqual([(item.path, item.name, item.score) for item in scores], [("app.py", "work", 7)])


class IntegrationTests(unittest.TestCase):
    def test_index_is_analyzed_report_is_staged_and_rerun_is_stable(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = init_repo(root)
            binary = make_fake_complexipy(root)
            write(repo / "app.py", "# complexity: work 2\n")
            base = commit_all(repo, "base")

            write(repo / "app.py", "# complexity: work 12\n# complexity: added 16\n")
            git(repo, "add", "app.py")
            write(repo / "app.py", "# complexity: work 1\n")

            first = run_generator(repo, binary, "--plan-id", "Plan/Alpha")
            self.assertEqual(first.returncode, 0, first.stderr)
            report = repo / "docs" / "cyclomatic-complexity" / f"{base[:12]}__main__plan-alpha.md"
            content = report.read_text(encoding="utf-8")
            self.assertIn("review_required: true", content)
            self.assertIn("| app.py | work | 1 | 12 | 2 | +10 | regressed | refactor |", content)
            self.assertIn("| app.py | added | 2 | 16 | — | — | new | split |", content)
            self.assertNotIn("| app.py | work | 1 | 1 |", content)
            self.assertIn(report.relative_to(repo).as_posix(), git(repo, "diff", "--cached", "--name-only"))
            fingerprint = re.search(r'^staged_diff_sha256: "([0-9a-f]+)"$', content, re.MULTILINE).group(1)

            second = run_generator(
                repo,
                binary,
                "--plan-id",
                "Plan/Alpha",
                "--disposition",
                "accepted",
                "--rationale",
                "The branch is covered by focused tests.",
            )
            self.assertEqual(second.returncode, 0, second.stderr)
            updated = report.read_text(encoding="utf-8")
            self.assertIn('disposition: "accepted"', updated)
            self.assertIn("The branch is covered by focused tests.", updated)
            second_fingerprint = re.search(r'^staged_diff_sha256: "([0-9a-f]+)"$', updated, re.MULTILINE).group(1)
            self.assertEqual(fingerprint, second_fingerprint)

    def test_non_python_change_skips_without_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = init_repo(root)
            binary = make_fake_complexipy(root)
            write(repo / "README.md", "base\n")
            commit_all(repo, "base")
            write(repo / "README.md", "changed\n")
            git(repo, "add", "README.md")

            result = run_generator(repo, binary, "--plan-id", "docs-only")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Skipped", result.stdout)
            self.assertFalse((repo / REPORT_ROOT).exists())

            forced = run_generator(repo, binary, "--plan-id", "docs-only", "--force")
            self.assertEqual(forced.returncode, 0, forced.stderr)
            reports = list((repo / REPORT_ROOT).glob("*.md"))
            self.assertEqual(len(reports), 1)
            self.assertIn("| Functions | 0 |", reports[0].read_text(encoding="utf-8"))

    def test_plan_file_derives_identifier(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = init_repo(root)
            binary = make_fake_complexipy(root)
            write(repo / "app.py", "# complexity: work 2\n")
            commit_all(repo, "base")
            write(repo / "docs" / "plans" / "2026-09-01-feature.md", "# Plan\n")
            write(repo / "app.py", "# complexity: work 3\n")
            git(repo, "add", "app.py", "docs/plans/2026-09-01-feature.md")

            result = run_generator(repo, binary, "--plan", "docs/plans/2026-09-01-feature.md")
            self.assertEqual(result.returncode, 0, result.stderr)
            reports = list((repo / REPORT_ROOT).glob("*.md"))
            self.assertEqual(len(reports), 1)
            self.assertTrue(reports[0].name.endswith("__2026-09-01-feature.md"))
            self.assertIn('plan_path: "docs/plans/2026-09-01-feature.md"', reports[0].read_text(encoding="utf-8"))

    def test_python_deletion_generates_removed_delta(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = init_repo(root)
            binary = make_fake_complexipy(root)
            write(repo / "obsolete.py", "# complexity: legacy 18\n")
            commit_all(repo, "base")
            git(repo, "rm", "obsolete.py")

            result = run_generator(repo, binary, "--plan-id", "remove-legacy")
            self.assertEqual(result.returncode, 0, result.stderr)
            report = next((repo / REPORT_ROOT).glob("*.md"))
            self.assertIn("| obsolete.py | legacy | — | 18 | — | removed |", report.read_text(encoding="utf-8"))

    def test_malformed_analyzer_output_leaves_no_report(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = init_repo(root)
            binary = make_fake_complexipy(root, malformed=True)
            write(repo / "app.py", "# complexity: work 2\n")
            commit_all(repo, "base")
            write(repo / "app.py", "# complexity: work 3\n")
            git(repo, "add", "app.py")

            result = run_generator(repo, binary, "--plan-id", "broken")
            self.assertEqual(result.returncode, 2)
            self.assertIn("Invalid Complexipy JSON", result.stderr)
            self.assertFalse((repo / REPORT_ROOT).exists())

    def test_unborn_repository_uses_root_base(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = init_repo(root)
            binary = make_fake_complexipy(root)
            write(repo / "app.py", "# complexity: first 4\n")
            git(repo, "add", "app.py")

            result = run_generator(repo, binary, "--plan-id", "initial")
            self.assertEqual(result.returncode, 0, result.stderr)
            report = repo / REPORT_ROOT / "root__main__initial.md"
            self.assertTrue(report.is_file())
            content = report.read_text(encoding="utf-8")
            self.assertIn("base_commit: null", content)
            self.assertIn("| app.py | first | 1 | 4 | — | — | new | fine |", content)

    def test_disposition_requires_rationale(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = init_repo(root)
            binary = make_fake_complexipy(root)
            write(repo / "app.py", "# complexity: work 2\n")
            commit_all(repo, "base")
            write(repo / "app.py", "# complexity: work 3\n")
            git(repo, "add", "app.py")

            result = run_generator(repo, binary, "--plan-id", "decision", "--disposition", "accepted")
            self.assertEqual(result.returncode, 2)
            self.assertIn("--rationale is required", result.stderr)
            self.assertFalse((repo / REPORT_ROOT).exists())


REPORT_ROOT = Path("docs/cyclomatic-complexity")


if __name__ == "__main__":
    unittest.main()
