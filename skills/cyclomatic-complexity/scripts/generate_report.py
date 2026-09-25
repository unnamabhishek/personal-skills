#!/usr/bin/env python3
"""Generate and stage a plan-scoped Complexipy report for the Git index."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10 compatibility
    tomllib = None


REPORT_ROOT = Path("docs/cyclomatic-complexity")
REPORT_SCHEMA_VERSION = 1
DEFAULT_THRESHOLD = 15
CONFIG_FILES = ("complexipy.toml", ".complexipy.toml", "pyproject.toml")
DISPOSITIONS = ("accepted", "deferred", "refactored")


class ReportError(RuntimeError):
    """A user-actionable report generation failure."""


@dataclass(frozen=True)
class FunctionScore:
    path: str
    name: str
    line_start: int | None
    line_end: int | None
    score: int

    @property
    def key(self) -> tuple[str, str]:
        return self.path, self.name


@dataclass(frozen=True)
class FunctionDelta:
    path: str
    name: str
    line_start: int | None
    line_end: int | None
    current: int | None
    base: int | None
    status: str

    @property
    def difference(self) -> int | None:
        if self.current is None or self.base is None:
            return None
        return self.current - self.base


@dataclass(frozen=True)
class GitContext:
    repo: Path
    base_commit: str | None
    branch: str
    staged_paths: tuple[str, ...]
    staged_diff_sha256: str
    unstaged_changes_ignored: bool


@dataclass(frozen=True)
class PlanIdentity:
    plan_id: str
    plan_path: str | None
    slug: str


def run(
    command: Sequence[str],
    *,
    cwd: Path,
    check: bool = True,
    text: bool = True,
) -> subprocess.CompletedProcess[Any]:
    result = subprocess.run(
        list(command),
        cwd=cwd,
        check=False,
        capture_output=True,
        text=text,
    )
    if check and result.returncode != 0:
        stderr = result.stderr.strip() if text else result.stderr.decode(errors="replace").strip()
        raise ReportError(f"Command failed ({' '.join(command)}): {stderr or 'no error output'}")
    return result


def git(repo: Path, *arguments: str, check: bool = True, text: bool = True) -> subprocess.CompletedProcess[Any]:
    return run(("git", *arguments), cwd=repo, check=check, text=text)


def resolve_repo(candidate: str) -> Path:
    path = Path(candidate).expanduser().resolve()
    result = run(("git", "-C", str(path), "rev-parse", "--show-toplevel"), cwd=path)
    return Path(result.stdout.strip()).resolve()


def optional_head(repo: Path) -> str | None:
    result = git(repo, "rev-parse", "--verify", "HEAD", check=False)
    return result.stdout.strip() if result.returncode == 0 else None


def current_branch(repo: Path) -> str:
    result = git(repo, "symbolic-ref", "--quiet", "--short", "HEAD", check=False)
    return result.stdout.strip() if result.returncode == 0 else "detached"


def staged_paths(repo: Path) -> tuple[str, ...]:
    result = git(repo, "diff", "--cached", "--name-only", "--diff-filter=ACMRD")
    return tuple(line for line in result.stdout.splitlines() if line)


def staged_diff(repo: Path) -> bytes:
    result = git(
        repo,
        "diff",
        "--cached",
        "--binary",
        "--",
        ".",
        ":(exclude)docs/cyclomatic-complexity/**",
        text=False,
    )
    return result.stdout


def has_unstaged_changes(repo: Path) -> bool:
    result = git(repo, "diff", "--name-only")
    return bool(result.stdout.strip())


def collect_git_context(repo: Path) -> GitContext:
    diff = staged_diff(repo)
    return GitContext(
        repo=repo,
        base_commit=optional_head(repo),
        branch=current_branch(repo),
        staged_paths=staged_paths(repo),
        staged_diff_sha256=hashlib.sha256(diff).hexdigest(),
        unstaged_changes_ignored=has_unstaged_changes(repo),
    )


def slugify(value: str, *, fallback: str, max_length: int = 64) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", value.strip()).strip("-._").lower()
    slug = re.sub(r"-{2,}", "-", slug)[:max_length].rstrip("-._")
    return slug or fallback


def resolve_plan(repo: Path, plan: str | None, plan_id: str | None) -> PlanIdentity:
    if bool(plan) == bool(plan_id):
        raise ReportError("Supply exactly one of --plan or --plan-id")
    if plan_id:
        raw_id = plan_id.strip()
        if not raw_id:
            raise ReportError("--plan-id cannot be empty")
        return PlanIdentity(raw_id, None, slugify(raw_id, fallback="plan"))

    assert plan is not None
    plan_file = (repo / plan).resolve() if not Path(plan).is_absolute() else Path(plan).resolve()
    try:
        relative = plan_file.relative_to(repo)
    except ValueError as exc:
        raise ReportError("--plan must be inside the repository") from exc
    if not plan_file.is_file():
        raise ReportError(f"Plan file does not exist: {relative.as_posix()}")
    raw_id = plan_file.stem
    return PlanIdentity(raw_id, relative.as_posix(), slugify(raw_id, fallback="plan"))


def resolve_complexipy(repo: Path, explicit: str | None) -> Path:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    candidates.extend(
        (
            repo / ".venv" / "bin" / "complexipy",
            repo / ".venv" / "Scripts" / "complexipy.exe",
        )
    )
    path_binary = shutil.which("complexipy")
    if path_binary:
        candidates.append(Path(path_binary))
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved.is_file() and os.access(resolved, os.X_OK):
            return resolved
    raise ReportError(
        "Complexipy was not found. Install it in the project environment, expose it on PATH, "
        "or pass --complexipy-bin."
    )


def analyzer_version(binary: Path, repo: Path) -> str:
    result = run((str(binary), "--version"), cwd=repo)
    return result.stdout.strip() or "unknown"


def safe_extract_tar(payload: bytes, destination: Path) -> None:
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:") as archive:
        destination_root = destination.resolve()
        for member in archive.getmembers():
            target = (destination / member.name).resolve()
            if destination_root not in target.parents and target != destination_root:
                raise ReportError(f"Unsafe path in git archive: {member.name}")
        archive.extractall(destination)


def export_base(context: GitContext, destination: Path) -> None:
    if context.base_commit is None:
        return
    archive = git(context.repo, "archive", "--format=tar", context.base_commit, text=False)
    safe_extract_tar(archive.stdout, destination)


def export_index(repo: Path, destination: Path) -> None:
    prefix = str(destination.resolve()) + os.sep
    git(repo, "checkout-index", "--all", f"--prefix={prefix}")


def selected_config(snapshot: Path) -> Path | None:
    for name in CONFIG_FILES:
        candidate = snapshot / name
        if candidate.is_file():
            return candidate
    return None


def align_base_config(staged: Path, base: Path) -> None:
    selected = selected_config(staged)
    for name in CONFIG_FILES:
        candidate = base / name
        if candidate.exists():
            candidate.unlink()
    if selected is not None:
        shutil.copy2(selected, base / selected.name)


def effective_threshold(snapshot: Path) -> int:
    config = selected_config(snapshot)
    if config is None or tomllib is None:
        return DEFAULT_THRESHOLD
    try:
        with config.open("rb") as handle:
            parsed = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError):
        return DEFAULT_THRESHOLD
    settings = parsed.get("tool", {}).get("complexipy", {}) if config.name == "pyproject.toml" else parsed
    value = settings.get("max-complexity-allowed", settings.get("max_complexity_allowed"))
    return value if isinstance(value, int) and value >= 0 else DEFAULT_THRESHOLD


def run_complexipy(binary: Path, snapshot: Path, output_path: Path) -> list[FunctionScore]:
    command = (
        str(binary),
        ".",
        "--output-format",
        "json",
        "--output",
        str(output_path),
        "--ignore-complexity",
        "--sort",
        "desc",
    )
    run(command, cwd=snapshot)
    if not output_path.is_file():
        raise ReportError("Complexipy completed without creating its JSON output")
    try:
        payload = json.loads(output_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ReportError(f"Invalid Complexipy JSON output: {exc}") from exc
    scores = normalize_complexipy_json(payload, snapshot)
    return sorted(scores, key=lambda item: (-item.score, item.path, item.name, item.line_start or 0))


def first_value(mapping: dict[str, Any], names: Iterable[str]) -> Any:
    for name in names:
        if name in mapping:
            return mapping[name]
    return None


def normalize_reported_path(raw: Any, snapshot: Path) -> str:
    value = str(raw or "unknown.py").replace("\\", "/")
    candidate = Path(value)
    if candidate.is_absolute():
        try:
            return candidate.resolve().relative_to(snapshot.resolve()).as_posix()
        except ValueError:
            return candidate.name
    while value.startswith("./"):
        value = value[2:]
    return value


def normalize_complexipy_json(payload: Any, snapshot: Path) -> list[FunctionScore]:
    found: list[FunctionScore] = []

    def visit(node: Any, inherited_path: Any = None) -> None:
        if isinstance(node, list):
            visit_items(node, inherited_path)
            return
        if not isinstance(node, dict):
            return

        path = first_value(node, ("path", "file_path", "file", "file_name")) or inherited_path
        functions = node.get("functions")
        if isinstance(functions, list):
            visit_items(functions, path)
        record = function_score_from_json(node, path, snapshot)
        if record is not None:
            found.append(record)
        visit_containers(node, path)

    def visit_items(items: Sequence[Any], inherited_path: Any) -> None:
        for item in items:
            visit(item, inherited_path)

    def visit_containers(node: dict[str, Any], inherited_path: Any) -> None:
        for key in ("files", "results", "complexities", "data"):
            child = node.get(key)
            if child is not None:
                visit(child, inherited_path)

    visit(payload)
    unique = {(item.path, item.name, item.line_start, item.line_end, item.score): item for item in found}
    if not unique and payload not in ([], {}, None):
        raise ReportError("Complexipy JSON did not contain recognizable function records")
    return list(unique.values())


def function_score_from_json(node: dict[str, Any], path: Any, snapshot: Path) -> FunctionScore | None:
    name = first_value(node, ("name", "function", "function_name"))
    score = first_value(node, ("complexity", "score"))
    if not isinstance(name, str) or not isinstance(score, int) or path is None:
        return None
    line_start = first_value(node, ("line_start", "start_line", "line"))
    line_end = first_value(node, ("line_end", "end_line"))
    return FunctionScore(
        path=normalize_reported_path(path, snapshot),
        name=name,
        line_start=line_start if isinstance(line_start, int) else None,
        line_end=line_end if isinstance(line_end, int) else None,
        score=score,
    )


def compare_scores(current: Sequence[FunctionScore], base: Sequence[FunctionScore]) -> list[FunctionDelta]:
    current_groups: dict[tuple[str, str], list[FunctionScore]] = defaultdict(list)
    base_groups: dict[tuple[str, str], list[FunctionScore]] = defaultdict(list)
    for item in current:
        current_groups[item.key].append(item)
    for item in base:
        base_groups[item.key].append(item)

    deltas: list[FunctionDelta] = []
    for key in sorted(set(current_groups) | set(base_groups)):
        current_items = current_groups.get(key, [])
        base_items = base_groups.get(key, [])
        if len(current_items) > 1 or len(base_items) > 1:
            deltas.extend(ambiguous_deltas(key, current_items, base_items))
            continue
        deltas.append(single_delta(key, current_items, base_items))
    return sorted(deltas, key=delta_sort_key)


def ambiguous_deltas(
    key: tuple[str, str],
    current: Sequence[FunctionScore],
    base: Sequence[FunctionScore],
) -> list[FunctionDelta]:
    rows: list[FunctionDelta] = []
    for item in current:
        rows.append(FunctionDelta(key[0], key[1], item.line_start, item.line_end, item.score, None, "ambiguous"))
    if not current:
        for item in base:
            rows.append(FunctionDelta(key[0], key[1], item.line_start, item.line_end, None, item.score, "ambiguous"))
    return rows


def single_delta(
    key: tuple[str, str],
    current: Sequence[FunctionScore],
    base: Sequence[FunctionScore],
) -> FunctionDelta:
    current_item = current[0] if current else None
    base_item = base[0] if base else None
    if current_item is None:
        assert base_item is not None
        return FunctionDelta(key[0], key[1], base_item.line_start, base_item.line_end, None, base_item.score, "removed")
    if base_item is None:
        return FunctionDelta(key[0], key[1], current_item.line_start, current_item.line_end, current_item.score, None, "new")
    status = "unchanged"
    if current_item.score > base_item.score:
        status = "regressed"
    elif current_item.score < base_item.score:
        status = "improved"
    return FunctionDelta(
        key[0],
        key[1],
        current_item.line_start,
        current_item.line_end,
        current_item.score,
        base_item.score,
        status,
    )


def delta_sort_key(item: FunctionDelta) -> tuple[int, int, str, str]:
    order = {"regressed": 0, "new": 1, "ambiguous": 2, "improved": 3, "removed": 4, "unchanged": 5}
    score = item.current if item.current is not None else item.base or 0
    return order[item.status], -score, item.path, item.name


def needs_review(deltas: Sequence[FunctionDelta], threshold: int) -> bool:
    return any(
        item.current is not None
        and item.current > threshold
        and item.status in {"regressed", "new", "ambiguous"}
        for item in deltas
    )


def report_identity(context: GitContext, plan: PlanIdentity) -> str:
    raw = "\0".join((context.base_commit or "root", context.branch, plan.plan_id)).encode()
    return hashlib.sha256(raw).hexdigest()


def report_path(context: GitContext, plan: PlanIdentity) -> Path:
    base = (context.base_commit or "root")[:12]
    branch = slugify(context.branch, fallback="detached")
    return context.repo / REPORT_ROOT / f"{base}__{branch}__{plan.slug}.md"


def yaml_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        return str(value)
    return json.dumps(str(value), ensure_ascii=False)


def markdown_cell(value: Any) -> str:
    if value is None:
        return "—"
    return str(value).replace("|", "\\|").replace("\n", " ")


def score_band(score: int) -> str:
    if score <= 5:
        return "fine"
    if score <= 10:
        return "watch"
    if score <= 15:
        return "refactor"
    return "split"


def format_delta(value: int | None) -> str:
    if value is None:
        return "—"
    return f"{value:+d}"


def render_report(
    *,
    context: GitContext,
    plan: PlanIdentity,
    version: str,
    threshold: int,
    current: Sequence[FunctionScore],
    deltas: Sequence[FunctionDelta],
    disposition: str | None,
    rationale: str | None,
) -> str:
    review = needs_review(deltas, threshold)
    final_disposition = disposition or ("review-required" if review else "no-regression")
    generated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    metadata = {
        "schema_version": REPORT_SCHEMA_VERSION,
        "report_identity": report_identity(context, plan),
        "plan_id": plan.plan_id,
        "plan_path": plan.plan_path,
        "branch": context.branch,
        "base_commit": context.base_commit,
        "staged_diff_sha256": context.staged_diff_sha256,
        "generated_at": generated_at,
        "scope": "git-index",
        "metric": "cognitive-complexity",
        "analyzer": "complexipy",
        "analyzer_version": version,
        "threshold": threshold,
        "review_required": review,
        "disposition": final_disposition,
        "rationale": rationale,
        "unstaged_changes_ignored": context.unstaged_changes_ignored,
    }
    lines = ["---", *(f"{key}: {yaml_scalar(value)}" for key, value in metadata.items()), "---", ""]
    lines.extend(render_body(context, plan, threshold, current, deltas, final_disposition, rationale))
    return "\n".join(lines).rstrip() + "\n"


def render_body(
    context: GitContext,
    plan: PlanIdentity,
    threshold: int,
    current: Sequence[FunctionScore],
    deltas: Sequence[FunctionDelta],
    disposition: str,
    rationale: str | None,
) -> list[str]:
    changed = [item for item in deltas if item.status != "unchanged"]
    lines = [
        f"# Cognitive complexity — {plan.plan_id}",
        "",
        "> Generated from the staged Git index. Unstaged source changes were not analyzed.",
        "",
    ]
    lines.extend(summary_section(current, deltas, threshold))
    lines.extend(score_band_section(current))
    lines.extend(agent_response_section(disposition, rationale))
    lines.extend(("## Hotspots", ""))
    hotspots = [item for item in current if item.score >= 11]
    lines.extend(function_table(hotspots[:20], deltas))
    lines.extend(("", "## Changes from base", ""))
    lines.extend(delta_table(changed))
    lines.extend(("", "## All staged functions", ""))
    lines.extend(function_table(current, deltas))
    lines.extend(provenance_section(context, plan))
    return lines


def summary_section(
    current: Sequence[FunctionScore],
    deltas: Sequence[FunctionDelta],
    threshold: int,
) -> list[str]:
    scores = [item.score for item in current]
    statuses = ("regressed", "improved", "new", "removed", "ambiguous")
    counts = {status: sum(item.status == status for item in deltas) for status in statuses}
    mean = f"{sum(scores) / len(scores):.2f}" if scores else "0.00"
    return [
        "## Summary",
        "",
        "| Measure | Value |",
        "|---|---:|",
        f"| Functions | {len(current)} |",
        f"| Maximum score | {max(scores, default=0)} |",
        f"| Average score | {mean} |",
        f"| Above threshold ({threshold}) | {sum(score > threshold for score in scores)} |",
        f"| Regressed | {counts['regressed']} |",
        f"| Improved | {counts['improved']} |",
        f"| New | {counts['new']} |",
        f"| Removed | {counts['removed']} |",
        f"| Ambiguous matches | {counts['ambiguous']} |",
        "",
    ]


def score_band_section(current: Sequence[FunctionScore]) -> list[str]:
    scores = [item.score for item in current]
    return [
        "## Score bands",
        "",
        "| Band | Range | Functions |",
        "|---|---:|---:|",
        f"| Fine | 0-5 | {sum(score <= 5 for score in scores)} |",
        f"| Watch | 6-10 | {sum(6 <= score <= 10 for score in scores)} |",
        f"| Refactor | 11-15 | {sum(11 <= score <= 15 for score in scores)} |",
        f"| Split | 16+ | {sum(score >= 16 for score in scores)} |",
        "",
    ]


def agent_response_section(disposition: str, rationale: str | None) -> list[str]:
    response = rationale or "No threshold-breaking staged regression detected."
    return ["## Agent response", "", f"Disposition: **{disposition}**", "", f"Rationale: {response}", ""]


def provenance_section(context: GitContext, plan: PlanIdentity) -> list[str]:
    return [
        "",
        "## Provenance",
        "",
        f"- Base: `{context.base_commit or 'root'}`",
        f"- Branch: `{context.branch}`",
        f"- Staged diff: `{context.staged_diff_sha256}`",
        f"- Plan path: `{plan.plan_path or 'not supplied'}`",
    ]


def function_table(functions: Sequence[FunctionScore], deltas: Sequence[FunctionDelta]) -> list[str]:
    if not functions:
        return ["No functions in this section."]
    delta_lookup = {(item.path, item.name, item.line_start): item for item in deltas if item.current is not None}
    lines = ["| File | Function | Lines | Score | Base | Delta | Status | Band |", "|---|---|---:|---:|---:|---:|---|---|"]
    for item in functions:
        lines.append(render_function_row(item, delta_lookup.get((item.path, item.name, item.line_start))))
    return lines


def render_function_row(item: FunctionScore, delta: FunctionDelta | None) -> str:
    base = delta.base if delta else None
    difference = delta.difference if delta else None
    status = delta.status if delta else "ambiguous"
    values = (
        item.path,
        item.name,
        format_line_range(item),
        item.score,
        base,
        format_delta(difference),
        status,
        score_band(item.score),
    )
    return "| " + " | ".join(markdown_cell(value) for value in values) + " |"


def format_line_range(item: FunctionScore) -> str | int:
    if item.line_start == item.line_end and item.line_start is not None:
        return item.line_start
    return f"{item.line_start or '—'}-{item.line_end or '—'}"


def delta_table(deltas: Sequence[FunctionDelta]) -> list[str]:
    if not deltas:
        return ["No staged complexity changes detected."]
    lines = ["| File | Function | Current | Base | Delta | Status |", "|---|---|---:|---:|---:|---|"]
    for item in deltas:
        lines.append(
            "| "
            + " | ".join(
                markdown_cell(value)
                for value in (item.path, item.name, item.current, item.base, format_delta(item.difference), item.status)
            )
            + " |"
        )
    return lines


def verify_overwrite(path: Path, identity: str) -> None:
    if not path.exists():
        return
    if not path.is_file():
        raise ReportError(f"Report target is not a regular file: {path}")
    marker = f'report_identity: "{identity}"'
    if marker not in path.read_text(encoding="utf-8", errors="replace")[:4096]:
        raise ReportError(f"Refusing to overwrite a report with a different identity: {path}")


def write_and_stage(path: Path, content: str, context: GitContext, identity: str) -> None:
    verify_overwrite(path, identity)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        handle.write(content)
        temporary = Path(handle.name)
    try:
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()
    relative = path.relative_to(context.repo).as_posix()
    git(context.repo, "add", "--", relative)


def validate_disposition(disposition: str | None, rationale: str | None) -> None:
    if disposition and not rationale:
        raise ReportError("--rationale is required when --disposition is supplied")
    if rationale and not disposition:
        raise ReportError("--disposition is required when --rationale is supplied")


def generate(args: argparse.Namespace) -> Path | None:
    validate_disposition(args.disposition, args.rationale)
    repo = resolve_repo(args.repo)
    plan = resolve_plan(repo, args.plan, args.plan_id)
    context = collect_git_context(repo)
    python_staged = any(path.endswith(".py") for path in context.staged_paths)
    if not python_staged and not args.force:
        print("Skipped: no staged Python changes. Use --force for an explicit snapshot.")
        return None

    binary = resolve_complexipy(repo, args.complexipy_bin)
    version = analyzer_version(binary, repo)
    with tempfile.TemporaryDirectory(prefix="complexity-report-") as temporary_root:
        root = Path(temporary_root)
        staged_snapshot = root / "staged"
        base_snapshot = root / "base"
        staged_snapshot.mkdir()
        base_snapshot.mkdir()
        export_index(repo, staged_snapshot)
        export_base(context, base_snapshot)
        align_base_config(staged_snapshot, base_snapshot)
        threshold = effective_threshold(staged_snapshot)
        current = run_complexipy(binary, staged_snapshot, root / "staged.json")
        base = run_complexipy(binary, base_snapshot, root / "base.json") if context.base_commit else []

    deltas = compare_scores(current, base)
    content = render_report(
        context=context,
        plan=plan,
        version=version,
        threshold=threshold,
        current=current,
        deltas=deltas,
        disposition=args.disposition,
        rationale=args.rationale,
    )
    destination = report_path(context, plan)
    identity = report_identity(context, plan)
    write_and_stage(destination, content, context, identity)
    print(f"Generated and staged {destination.relative_to(repo)}")
    if needs_review(deltas, threshold) and not args.disposition:
        print("Review required: refactor and rerun, or record --disposition with --rationale.")
    return destination


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", help="Git repository (default: current directory)")
    plan_group = parser.add_mutually_exclusive_group(required=True)
    plan_group.add_argument("--plan", help="Repository-relative plan document")
    plan_group.add_argument("--plan-id", help="Stable plan identifier")
    parser.add_argument("--complexipy-bin", help="Path to the Complexipy executable")
    parser.add_argument("--force", action="store_true", help="Generate even when no Python file is staged")
    parser.add_argument("--disposition", choices=DISPOSITIONS, help="Agent response to complexity findings")
    parser.add_argument("--rationale", help="Reason for the supplied disposition")
    return parser


def main() -> int:
    try:
        generate(build_parser().parse_args())
    except ReportError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
