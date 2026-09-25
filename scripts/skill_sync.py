#!/usr/bin/env python3
"""Capture, validate, deploy, and compare coding-agent skills and commands."""

from __future__ import annotations

import argparse
import filecmp
import hashlib
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SKILLS_ROOT = REPO_ROOT / "skills"
CLAUDE_COMMANDS = REPO_ROOT / "commands" / "claude"
AGENT_MANIFEST = REPO_ROOT / "inventory" / "agent-skills.json"
SKILL_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
IGNORED_NAMES = {".DS_Store", ".git", ".pytest_cache", "__pycache__"}
EXCLUDED_CAPTURE_PATHS = (Path("vibe/outputs"),)
SECRET_PATTERNS = {
    "AWS access key": re.compile(rb"AKIA[0-9A-Z]{16}"),
    "private key": re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "OpenAI-style key": re.compile(rb"sk-[A-Za-z0-9_-]{32,}"),
    "Anthropic key": re.compile(rb"sk-ant-[A-Za-z0-9_-]{20,}"),
    "GitHub token": re.compile(rb"(?:ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{40,})"),
    "Slack token": re.compile(rb"xox[baprs]-[A-Za-z0-9-]{20,}"),
}


def visible_directories(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    return sorted(path for path in root.iterdir() if not path.name.startswith(".") and path.is_dir())


def visible_files(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    return sorted(path for path in root.iterdir() if not path.name.startswith(".") and path.is_file())


def ignored(path: Path) -> bool:
    return path.name in IGNORED_NAMES or path.suffix in {".pyc", ".pyo"}


def tree_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if any(part in IGNORED_NAMES for part in relative.parts) or ignored(path):
            continue
        digest.update(relative.as_posix().encode("utf-8"))
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()


def copy_package(source: Path, target: Path) -> None:
    shutil.copytree(
        source,
        target,
        symlinks=False,
        copy_function=shutil.copy2,
        ignore=shutil.ignore_patterns(*IGNORED_NAMES, "*.pyc", "*.pyo"),
    )


def add_eval_scaffolds(root: Path) -> int:
    created = 0
    for entrypoint in root.rglob("SKILL.md"):
        evals = entrypoint.parent / "evals"
        if not evals.exists():
            evals.mkdir()
            (evals / ".gitkeep").touch()
            created += 1
        elif not any(evals.iterdir()):
            (evals / ".gitkeep").touch()
    return created


def prune_runtime_state(root: Path) -> None:
    for relative in EXCLUDED_CAPTURE_PATHS:
        path = root / relative
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()


def find_secrets(root: Path) -> list[str]:
    findings: list[str] = []
    for path in root.rglob("*"):
        if not path.is_file() or ignored(path):
            continue
        try:
            data = path.read_bytes()
        except OSError:
            continue
        for label, pattern in SECRET_PATTERNS.items():
            if pattern.search(data):
                findings.append(f"{label}: {path.relative_to(root)}")
    return findings


def source_roots(agent_home: Path) -> dict[str, Path]:
    return {"codex": agent_home / ".codex" / "skills", "claude": agent_home / ".claude" / "skills"}


def replace_directory(staged: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    backup = destination.with_name(f".{destination.name}.capture-backup")
    if backup.exists():
        shutil.rmtree(backup)
    if destination.exists():
        destination.rename(backup)
    try:
        staged.rename(destination)
    except Exception:
        if backup.exists() and not destination.exists():
            backup.rename(destination)
        raise
    if backup.exists():
        shutil.rmtree(backup)


def capture(agent_home: Path) -> int:
    sources = source_roots(agent_home)
    command_source = agent_home / ".claude" / "commands"
    missing = [str(path) for path in [*sources.values(), command_source] if not path.is_dir()]
    if missing:
        for path in missing:
            print(f"ERROR: source directory is missing: {path}", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix=".capture-", dir=REPO_ROOT) as temporary:
        stage = Path(temporary)
        staged_skills = stage / "skills"
        staged_commands = stage / "commands" / "claude"
        staged_skills.mkdir(parents=True)
        staged_commands.mkdir(parents=True)
        agents: dict[str, list[str]] = {"codex": [], "claude": []}
        source_hashes: dict[str, str] = {}

        for agent, root in sources.items():
            for skill in visible_directories(root):
                if not (skill / "SKILL.md").is_file():
                    print(f"SKIP (no SKILL.md): {skill}")
                    continue
                name = skill.name
                digest = tree_digest(skill)
                if name in source_hashes and source_hashes[name] != digest:
                    print(
                        f"ERROR: {name!r} differs between agents; reconcile or rename it before capture",
                        file=sys.stderr,
                    )
                    return 1
                if name not in source_hashes:
                    copy_package(skill, staged_skills / name)
                    source_hashes[name] = digest
                agents[agent].append(name)

        prune_runtime_state(staged_skills)
        eval_count = add_eval_scaffolds(staged_skills)
        for command in visible_files(command_source):
            shutil.copy2(command, staged_commands / command.name)

        findings = find_secrets(staged_skills) + find_secrets(staged_commands)
        if findings:
            print("ERROR: capture stopped because possible secrets were found:", file=sys.stderr)
            for finding in findings:
                print(f"  {finding}", file=sys.stderr)
            return 1

        manifest = {
            "version": 1,
            "source_roots": {
                "codex": "~/.codex/skills (excluding .system)",
                "claude": "~/.claude/skills",
            },
            "agents": {agent: sorted(names) for agent, names in agents.items()},
        }
        staged_manifest = stage / "agent-skills.json"
        staged_manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        replace_directory(staged_skills, SKILLS_ROOT)
        replace_directory(staged_commands, CLAUDE_COMMANDS)
        AGENT_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(staged_manifest, AGENT_MANIFEST)

    unique_count = len(set(agents["codex"] + agents["claude"]))
    print(
        f"Captured {unique_count} unique skills ({len(agents['codex'])} Codex, "
        f"{len(agents['claude'])} Claude), {len(visible_files(CLAUDE_COMMANDS))} Claude commands, "
        f"and created {eval_count} eval scaffolds."
    )
    return 0


def load_manifest() -> dict[str, object]:
    return json.loads(AGENT_MANIFEST.read_text(encoding="utf-8"))


def validate() -> list[str]:
    if not AGENT_MANIFEST.is_file():
        return [f"missing agent manifest: {AGENT_MANIFEST}"]
    try:
        manifest = load_manifest()
    except (OSError, json.JSONDecodeError) as error:
        return [f"invalid agent manifest: {error}"]
    errors: list[str] = []
    agents = manifest.get("agents")
    if not isinstance(agents, dict):
        return [f"{AGENT_MANIFEST}: missing agents object"]

    mapped: set[str] = set()
    for agent in ("codex", "claude"):
        names = agents.get(agent)
        if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
            errors.append(f"{AGENT_MANIFEST}: agents.{agent} must be a string list")
            continue
        if names != sorted(set(names)):
            errors.append(f"{AGENT_MANIFEST}: agents.{agent} must be sorted and unique")
        mapped.update(names)

    packages = {path.name for path in visible_directories(SKILLS_ROOT)}
    for name in sorted(mapped):
        skill = SKILLS_ROOT / name
        if not SKILL_NAME.fullmatch(name):
            errors.append(f"{skill}: folder name must be lowercase kebab-case")
        if not (skill / "SKILL.md").is_file():
            errors.append(f"{skill}: missing top-level SKILL.md")
    for name in sorted(packages - mapped):
        errors.append(f"{SKILLS_ROOT / name}: package is not assigned to an agent")
    for name in sorted(mapped - packages):
        errors.append(f"{SKILLS_ROOT / name}: manifest entry has no package")

    for entrypoint in SKILLS_ROOT.rglob("SKILL.md"):
        text = entrypoint.read_text(encoding="utf-8", errors="replace")
        if not text.startswith("---\n") or "\nname:" not in text or "\ndescription:" not in text:
            errors.append(f"{entrypoint}: missing YAML name/description frontmatter")
        if not (entrypoint.parent / "evals").is_dir():
            errors.append(f"{entrypoint.parent}: missing required evals/ directory")
    for command in visible_files(CLAUDE_COMMANDS):
        if command.suffix != ".md":
            errors.append(f"{command}: Claude commands must be Markdown files")
    return errors


def same_file(source: Path, target: Path) -> bool:
    return target.is_file() and filecmp.cmp(source, target, shallow=False)


def same_tree(source: Path, target: Path) -> bool:
    if not source.is_dir() or not target.is_dir():
        return False
    for child in source.iterdir():
        if ignored(child):
            continue
        installed = target / child.name
        if child.is_dir():
            if not same_tree(child, installed):
                return False
        elif not same_file(child, installed):
            return False
    return True


def overlay_tree(source: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    for child in source.iterdir():
        if ignored(child):
            continue
        destination = target / child.name
        if child.is_dir():
            overlay_tree(child, destination)
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(child, destination)


def copy_tree(source: Path, target: Path, dry_run: bool) -> None:
    state = "CURRENT" if same_tree(source, target) else "UPDATE"
    print(f"{state}: {target}")
    if not dry_run and state == "UPDATE":
        overlay_tree(source, target)


def copy_file(source: Path, target: Path, dry_run: bool) -> None:
    state = "CURRENT" if same_file(source, target) else "UPDATE"
    print(f"{state}: {target}")
    if not dry_run and state == "UPDATE":
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def install(agent_home: Path, dry_run: bool) -> int:
    errors = validate()
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    manifest = load_manifest()
    roots = source_roots(agent_home)
    for agent, names in manifest["agents"].items():
        for name in names:
            copy_tree(SKILLS_ROOT / name, roots[agent] / name, dry_run)
    command_target = agent_home / ".claude" / "commands"
    for command in visible_files(CLAUDE_COMMANDS):
        copy_file(command, command_target / command.name, dry_run)
    return 0


def check(agent_home: Path) -> int:
    errors = validate()
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    manifest = load_manifest()
    roots = source_roots(agent_home)
    drift: list[str] = []
    for agent, names in manifest["agents"].items():
        for name in names:
            target = roots[agent] / name
            if not same_tree(SKILLS_ROOT / name, target):
                drift.append(f"{agent} skill differs or is missing: {target}")
    command_target = agent_home / ".claude" / "commands"
    for command in visible_files(CLAUDE_COMMANDS):
        target = command_target / command.name
        if not same_file(command, target):
            drift.append(f"Claude command differs or is missing: {target}")
    if drift:
        for item in drift:
            print(f"DRIFT: {item}")
        return 1
    print("All repository-managed Codex/Claude skills and commands are current.")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("capture", "validate", "install", "check"))
    parser.add_argument("--home", type=Path, default=Path.home(), help="agent home directory")
    parser.add_argument("--dry-run", action="store_true", help="show install changes without writing")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    agent_home = args.home.expanduser().resolve()
    if args.action == "capture":
        return capture(agent_home)
    if args.action == "validate":
        errors = validate()
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        print("Skill, command, and agent mapping layout is valid.")
        return 0
    if args.action == "install":
        return install(agent_home, args.dry_run)
    return check(agent_home)


if __name__ == "__main__":
    raise SystemExit(main())
