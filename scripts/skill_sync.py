#!/usr/bin/env python3
"""Capture, validate, deploy, and compare coding-agent skills and commands."""

from __future__ import annotations

import argparse
import filecmp
import hashlib
import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SKILLS_ROOT = REPO_ROOT / "skills"
CLAUDE_COMMANDS = REPO_ROOT / "commands" / "claude"
AGENT_MANIFEST = REPO_ROOT / "inventory" / "agent-skills.json"
COMMUNITY_MANIFEST = REPO_ROOT / "inventory" / "community-skills.json"
COMMUNITY_LOCK = REPO_ROOT / "inventory" / "community-lock.json"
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


def community_target_roots(agent_home: Path) -> dict[str, Path]:
    return {
        "shared": agent_home / ".agents" / "skills",
        "codex": agent_home / ".codex" / "skills",
        "claude": agent_home / ".claude" / "skills",
    }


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


def build_community_lock(agent_home: Path, staged_skills: Path) -> dict[str, object]:
    cli_entries: dict[str, object] = {}
    cli_lock = agent_home / ".agents" / ".skill-lock.json"
    if cli_lock.is_file():
        try:
            raw = json.loads(cli_lock.read_text(encoding="utf-8"))
            if isinstance(raw.get("skills"), dict):
                cli_entries = raw["skills"]
        except (OSError, json.JSONDecodeError):
            cli_entries = {}

    locked: list[dict[str, object]] = []
    for desired in community_entries():
        name = desired["name"]
        package = staged_skills / name
        if not (package / "SKILL.md").is_file():
            raise FileNotFoundError(f"community skill {name!r} is not installed; run make update-community")
        cli_entry = cli_entries.get(name, {})
        if not isinstance(cli_entry, dict):
            cli_entry = {}
        locked.append(
            {
                "name": name,
                "source": desired["source"],
                "agents": desired["agents"],
                "skill_path": cli_entry.get("skillPath", "SKILL.md"),
                "folder_hash": cli_entry.get("skillFolderHash", tree_digest(package)),
            }
        )
    return {"version": 1, "skills": locked}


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
        desired_agents = {entry["name"]: entry["agents"] for entry in community_entries()}
        community = set(desired_agents)
        retired_community = set(community_lock_names()) - community
        shared_root = agent_home / ".agents" / "skills"

        for name in sorted(community):
            skill = shared_root / name
            if (skill / "SKILL.md").is_file():
                copy_package(skill, staged_skills / name)
                source_hashes[name] = tree_digest(skill)

        for agent, root in sources.items():
            for skill in visible_directories(root):
                if not (skill / "SKILL.md").is_file():
                    print(f"SKIP (no SKILL.md): {skill}")
                    continue
                name = skill.name
                if name in retired_community:
                    continue
                if name in community and agent not in desired_agents[name]:
                    continue
                digest = tree_digest(skill)
                if name in community and name in source_hashes:
                    agents[agent].append(name)
                    continue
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

        for name in sorted(community & source_hashes.keys()):
            for agent in desired_agents[name]:
                if name not in agents[agent]:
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

        try:
            community_lock = build_community_lock(agent_home, staged_skills)
        except FileNotFoundError as error:
            print(f"ERROR: {error}", file=sys.stderr)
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
        staged_community_lock = stage / "community-lock.json"
        staged_community_lock.write_text(json.dumps(community_lock, indent=2) + "\n", encoding="utf-8")
        replace_directory(staged_skills, SKILLS_ROOT)
        replace_directory(staged_commands, CLAUDE_COMMANDS)
        AGENT_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(staged_manifest, AGENT_MANIFEST)
        shutil.copy2(staged_community_lock, COMMUNITY_LOCK)

    unique_count = len(set(agents["codex"] + agents["claude"]))
    print(
        f"Captured {unique_count} unique skills ({len(agents['codex'])} Codex, "
        f"{len(agents['claude'])} Claude), {len(visible_files(CLAUDE_COMMANDS))} Claude commands, "
        f"and created {eval_count} eval scaffolds."
    )
    return 0


def load_manifest() -> dict[str, object]:
    return json.loads(AGENT_MANIFEST.read_text(encoding="utf-8"))


def load_community_manifest() -> dict[str, object]:
    return json.loads(COMMUNITY_MANIFEST.read_text(encoding="utf-8"))


def load_community_lock() -> dict[str, object]:
    return json.loads(COMMUNITY_LOCK.read_text(encoding="utf-8"))


def community_entries() -> list[dict[str, object]]:
    return load_community_manifest()["skills"]


def community_skill_names() -> list[str]:
    return sorted(item["name"] for item in community_entries())


def community_lock_names() -> list[str]:
    return sorted(item["name"] for item in load_community_lock()["skills"])


def ordered_agents(agents: list[str]) -> list[str]:
    return [agent for agent in ("codex", "claude") if agent in agents]


def community_manifest_errors(manifest: object) -> list[str]:
    errors: list[str] = []
    if not isinstance(manifest, dict):
        return [f"{COMMUNITY_MANIFEST}: root must be an object"]
    entries = manifest.get("skills")
    if not isinstance(entries, list):
        return [f"{COMMUNITY_MANIFEST}: skills must be a list"]

    names: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
            errors.append(f"{COMMUNITY_MANIFEST}: every skill needs a string name")
            continue
        name = entry["name"]
        names.append(name)
        if not SKILL_NAME.fullmatch(name):
            errors.append(f"{COMMUNITY_MANIFEST}: {name!r} must be lowercase kebab-case")
        if not isinstance(entry.get("source"), str) or not entry["source"]:
            errors.append(f"{COMMUNITY_MANIFEST}: {name}.source must be a non-empty string")
        agents = entry.get("agents")
        if (
            not isinstance(agents, list)
            or not all(isinstance(agent, str) for agent in agents)
            or agents != ordered_agents(agents)
            or not agents
        ):
            errors.append(
                f"{COMMUNITY_MANIFEST}: {name}.agents must be an ordered, unique subset of codex/claude"
            )
    if names != sorted(set(names)):
        errors.append(f"{COMMUNITY_MANIFEST}: skills must be sorted and unique")
    return errors


def validate() -> list[str]:
    missing_manifests = [path for path in (AGENT_MANIFEST, COMMUNITY_MANIFEST, COMMUNITY_LOCK) if not path.is_file()]
    if missing_manifests:
        return [f"missing manifest: {path}" for path in missing_manifests]
    try:
        manifest = load_manifest()
        community_manifest = load_community_manifest()
        community_lock = load_community_lock()
    except (OSError, json.JSONDecodeError) as error:
        return [f"invalid manifest: {error}"]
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

    errors.extend(community_manifest_errors(community_manifest))
    raw_community_entries = community_manifest.get("skills")
    if isinstance(raw_community_entries, list):
        for entry in raw_community_entries:
            if isinstance(entry, dict) and isinstance(entry.get("name"), str):
                name = entry["name"]
                if name not in packages:
                    errors.append(f"{SKILLS_ROOT / name}: community package is missing")

    lock_entries = community_lock.get("skills")
    lock_by_name: dict[str, dict[str, object]] = {}
    if not isinstance(lock_entries, list):
        errors.append(f"{COMMUNITY_LOCK}: skills must be a list")
    else:
        lock_names: list[str] = []
        for entry in lock_entries:
            if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
                errors.append(f"{COMMUNITY_LOCK}: every skill needs a string name")
                continue
            name = entry["name"]
            lock_names.append(name)
            lock_by_name[name] = entry
            for field in ("source", "skill_path", "folder_hash"):
                if not isinstance(entry.get(field), str) or not entry[field]:
                    errors.append(f"{COMMUNITY_LOCK}: {name}.{field} must be a non-empty string")
            entry_agents = entry.get("agents")
            if (
                not isinstance(entry_agents, list)
                or not all(isinstance(agent, str) for agent in entry_agents)
                or entry_agents != ordered_agents(entry_agents)
                or not entry_agents
            ):
                errors.append(f"{COMMUNITY_LOCK}: {name}.agents must be an ordered, unique subset of codex/claude")
        if lock_names != sorted(set(lock_names)):
            errors.append(f"{COMMUNITY_LOCK}: skills must be sorted and unique")

    if isinstance(raw_community_entries, list) and isinstance(lock_entries, list):
        desired_by_name = {
            entry["name"]: entry
            for entry in raw_community_entries
            if isinstance(entry, dict) and isinstance(entry.get("name"), str)
        }
        if set(desired_by_name) != set(lock_by_name):
            errors.append(
                f"{COMMUNITY_LOCK}: names must match the desired community skill list; "
                "run make update-community, then make capture"
            )
        for name in sorted(set(desired_by_name) & set(lock_by_name)):
            desired = desired_by_name[name]
            locked = lock_by_name[name]
            if desired.get("source") != locked.get("source") or desired.get("agents") != locked.get("agents"):
                errors.append(
                    f"{COMMUNITY_LOCK}: {name} source/agents differ from desired state; "
                    "run make update-community, then make capture"
                )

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


def exact_same_tree(source: Path, target: Path) -> bool:
    if not source.is_dir() or not target.is_dir():
        return False
    source_names = {child.name for child in source.iterdir() if not ignored(child)}
    target_names = {child.name for child in target.iterdir() if not ignored(child)}
    if source_names != target_names:
        return False
    for child in source.iterdir():
        if ignored(child):
            continue
        installed = target / child.name
        if child.is_dir():
            if not exact_same_tree(child, installed):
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


def mirror_tree(source: Path, target: Path, dry_run: bool) -> None:
    actual_target = target.resolve(strict=False) if target.is_symlink() else target
    state = "CURRENT" if exact_same_tree(source, actual_target) else "UPDATE"
    print(f"{state}: {target}")
    if dry_run or state == "CURRENT":
        return
    actual_target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f".{actual_target.name}.install-", dir=actual_target.parent) as temporary:
        staged = Path(temporary) / actual_target.name
        copy_package(source, staged)
        replace_directory(staged, actual_target)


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


def install_community(agent_home: Path, dry_run: bool) -> int:
    errors = validate()
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    names = community_skill_names()
    for target_name, root in community_target_roots(agent_home).items():
        for name in names:
            mirror_tree(SKILLS_ROOT / name, root / name, dry_run)
    if not dry_run:
        print(f"Installed {len(names)} pinned community skills to shared, Codex, and Claude directories.")
    return 0


def cli_agent_name(agent: str) -> str:
    return "claude-code" if agent == "claude" else agent


def run_skills_command(command: list[str], dry_run: bool) -> None:
    print(f"RUN: {shlex.join(command)}")
    if not dry_run:
        subprocess.run(command, check=True)


def remove_managed_skill(path: Path, dry_run: bool) -> None:
    if not path.exists() and not path.is_symlink():
        return
    print(f"REMOVE: {path}")
    if dry_run:
        return
    if path.is_symlink() or path.is_file():
        path.unlink()
    else:
        shutil.rmtree(path)


def update_community(agent_home: Path, dry_run: bool) -> int:
    """Reconcile installed community skills with the declarative desired list."""
    try:
        desired_manifest = load_community_manifest()
    except (OSError, json.JSONDecodeError) as error:
        print(f"ERROR: invalid community manifest: {error}", file=sys.stderr)
        return 1

    errors = community_manifest_errors(desired_manifest)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    try:
        lock_manifest = load_community_lock() if COMMUNITY_LOCK.is_file() else {"version": 1, "skills": []}
    except (OSError, json.JSONDecodeError) as error:
        print(f"ERROR: invalid community lock: {error}", file=sys.stderr)
        return 1
    lock_entries = lock_manifest.get("skills")
    if not isinstance(lock_entries, list):
        print(f"ERROR: {COMMUNITY_LOCK}: skills must be a list", file=sys.stderr)
        return 1

    desired_entries = desired_manifest["skills"]
    desired_by_name = {entry["name"]: entry for entry in desired_entries}
    previous_by_name = {
        entry["name"]: entry
        for entry in lock_entries
        if isinstance(entry, dict) and isinstance(entry.get("name"), str)
    }

    try:
        for entry in desired_entries:
            name = entry["name"]
            agents = entry["agents"]
            command = [
                "npx",
                "skills",
                "add",
                entry["source"],
                "--skill",
                name,
                "-g",
                "-y",
                "--copy",
            ]
            for agent in agents:
                command.extend(["-a", cli_agent_name(agent)])
            run_skills_command(command, dry_run)

            previous = previous_by_name.get(name)
            if previous:
                previous_agents = previous.get("agents", [])
                if isinstance(previous_agents, list):
                    for stale_agent in set(ordered_agents(previous_agents)) - set(agents):
                        remove_managed_skill(source_roots(agent_home)[stale_agent] / name, dry_run)

            if dry_run:
                continue
            targets = community_target_roots(agent_home)
            candidates = [targets["shared"] / name]
            candidates.extend(source_roots(agent_home)[agent] / name for agent in agents)
            source = next((path for path in candidates if (path / "SKILL.md").is_file()), None)
            if source is None:
                raise FileNotFoundError(
                    f"installer completed but {name!r} was not found under a managed skills directory"
                )
            with tempfile.TemporaryDirectory(prefix=f".{name}.community-", dir=agent_home) as temporary:
                staged = Path(temporary) / name
                copy_package(source, staged)
                mirror_tree(staged, targets["shared"] / name, dry_run=False)
                for agent in agents:
                    mirror_tree(staged, source_roots(agent_home)[agent] / name, dry_run=False)

        for name in sorted(set(previous_by_name) - set(desired_by_name)):
            previous_agents = previous_by_name[name].get("agents", ["codex", "claude"])
            if not isinstance(previous_agents, list):
                previous_agents = ["codex", "claude"]
            agents = ordered_agents(previous_agents)
            command = ["npx", "skills", "remove", name, "-g", "-y"]
            for agent in agents:
                command.extend(["-a", cli_agent_name(agent)])
            run_skills_command(command, dry_run)
            for root in community_target_roots(agent_home).values():
                remove_managed_skill(root / name, dry_run)
    except FileNotFoundError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as error:
        print(f"ERROR: community installer exited with status {error.returncode}", file=sys.stderr)
        return error.returncode or 1

    if dry_run:
        print("Dry run only; no community skills were changed.")
    else:
        print("Community skills now match the desired list. Run 'make capture' to snapshot and lock them.")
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


def check_community(agent_home: Path) -> int:
    errors = validate()
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    drift: list[str] = []
    for target_name, root in community_target_roots(agent_home).items():
        for name in community_skill_names():
            target = root / name
            actual_target = target.resolve(strict=False) if target.is_symlink() else target
            if not exact_same_tree(SKILLS_ROOT / name, actual_target):
                drift.append(f"{target_name} community skill differs or is missing: {target}")
    if drift:
        for item in drift:
            print(f"DRIFT: {item}")
        return 1
    print("All pinned community skills are current across shared, Codex, and Claude directories.")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=(
            "capture",
            "validate",
            "install",
            "check",
            "install-community",
            "update-community",
            "check-community",
        ),
    )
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
    if args.action == "install-community":
        return install_community(agent_home, args.dry_run)
    if args.action == "update-community":
        return update_community(agent_home, args.dry_run)
    if args.action == "check-community":
        return check_community(agent_home)
    return check(agent_home)


if __name__ == "__main__":
    raise SystemExit(main())
