---
name: cyclomatic-complexity
description: Measure and reduce branching complexity, and record staged Python complexity before commits. Use for refactoring, code-quality review, deeply nested logic, god functions, pre-merge review of AI-generated code, or automatically before an agent commits staged Python changes.
---

# Cyclomatic Complexity

Use complexity as evidence for maintainable design. Measure before changing a hotspot, preserve behavior while refactoring, and record the final staged Python snapshot before an agent-created commit.

Complexipy reports **cognitive complexity**, not cyclomatic complexity. Always label Python results accordingly. Do not compare its scores directly with cyclomatic-complexity tools.

## When to Use This Skill

Use this skill when any of these applies:

- An agent is about to commit staged Python changes.
- The user requests a plan-scoped complexity snapshot or historical report artifact.
- A refactor or review targets deeply nested logic, god functions, or maintainability.
- AI-generated code needs complexity review before merging.

## Not For / Boundaries

- Persisted schema-v1 reports support Python and Complexipy only.
- The skill does not install dependencies, create commits, add hooks, or edit CI configuration.
- Automatic reporting is an agent convention and cannot observe commits created elsewhere.
- Staged reports analyze the Git index; unstaged source edits are intentionally ignored.
- Complexity scores are advisory evidence, not permission to change public APIs or behavior.

## Quick Reference

### Generate a staged report

Before committing staged `.py` changes, run `scripts/generate_report.py` from this skill as the final pre-commit step. The generator analyzes the Git index, not unstaged files, then writes and stages:

```text
docs/cyclomatic-complexity/<base12>__<branch-slug>__<plan-id>.md
```

Supply either a repository plan file or a stable plan ID:

```bash
python <skill-dir>/scripts/generate_report.py --repo <repo> --plan docs/plans/<plan>.md
python <skill-dir>/scripts/generate_report.py --repo <repo> --plan-id <plan-id>
```

Use `--force` only for an explicitly requested report when no Python file is staged. Use `--complexipy-bin <path>` when project tooling is not discoverable automatically.

The generator stages the report but never creates a commit. It runs automatically only as an agent convention; without a Git hook or CI integration, it cannot cover commits made by other tools or people.

### Respond to regressions

The report is advisory. A score never prevents a commit by itself. When the generated report says `review_required: true`, inspect the regressed or new threshold-breaking functions before committing:

1. Prefer refactoring and rerun the generator so the same report is replaced.
2. If retaining the change is justified, rerun with `--disposition accepted` or `--disposition deferred` and a concise `--rationale`.
3. Use `--disposition refactored --rationale <text>` when recording an intentional remediation decision.

Do not commit a report that remains `review_required` without a recorded disposition. The report schema is documented in [references/report-schema.md](references/report-schema.md).

## Measurement policy

Project Complexipy configuration and thresholds win. The generator resolves Complexipy from an explicit path, the repository virtual environment, or `PATH`; it never installs dependencies.

If the project defines no threshold, use these action bands:

- 1-5: fine; leave alone.
- 6-10: watch; refactor when already touching the function.
- 11-15: refactor now.
- Above 15: split the function.

For review-only requests without a staged report, measure and report without editing. If Complexipy is unavailable, say so rather than silently substituting a different metric.

## Refactor priorities

Prefer, in order:

1. Guard clauses that remove nesting.
2. Well-named extracted functions with one responsibility each.
3. Lookup tables or maps instead of conditional chains.
4. Named predicates instead of compound boolean expressions.
5. Polymorphism or strategies only when switch-on-type logic appears in more than one place.
6. Flattened loops using extracted loop bodies or `continue`.

Do not hide branches in dense expressions or clever one-liners. Preserve public APIs and exported signatures unless the user approves a change.

For requested refactors, run relevant tests before and after when feasible, measure touched functions with the same tool and configuration, and finish with:

```markdown
## Complexity report

Metric: cognitive complexity (Complexipy)

| Function | Before | After |
|----------|--------|-------|
| parseOrder | 14 | 4 |

Extracted: validateHeader, resolveDiscount
Behavior verified: <how>
```

## Examples

### Example 1: Plan document and staged Python change

- Input: `src/orders.py` and `docs/plans/2026-09-01-orders.md` are staged.
- Run: `python <skill-dir>/scripts/generate_report.py --repo . --plan docs/plans/2026-09-01-orders.md`.
- Expected: a `docs/cyclomatic-complexity/<base12>__<branch>__2026-09-01-orders.md` report is created and staged; unstaged edits are absent from its scores.

### Example 2: Review-required regression

- Input: the first run reports a new function above the configured threshold.
- Review the function, then refactor and rerun, or run with `--disposition accepted --rationale "<reason>"`.
- Expected: the same report path is replaced, its staged-diff fingerprint remains tied to code changes, and the agent response is recorded.

### Example 3: Explicit baseline without Python changes

- Input: the user explicitly requests a snapshot but no `.py` file is staged.
- Run: `python <skill-dir>/scripts/generate_report.py --repo . --plan-id baseline-2026-09-01 --force`.
- Expected: a full current-index report is created and staged. Without `--force`, the command exits successfully without creating an artifact.

## References

- [references/index.md](references/index.md): navigation and maintenance entrypoint.
- [references/report-schema.md](references/report-schema.md): versioned filename, front-matter, identity, and delta contract.
- [Complexipy](https://github.com/rohaquinlop/complexipy): analyzer behavior and CLI source of truth.

## Maintenance

- Sources: Complexipy's official repository, the bundled generator tests, and `references/report-schema.md`.
- Last updated: 2026-09-01.
- Known limits: schema v1 is Python-only, requires Git and Complexipy, and provides agent-level automation rather than hook-level enforcement.
