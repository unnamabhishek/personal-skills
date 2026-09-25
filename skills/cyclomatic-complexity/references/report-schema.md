# Complexity report schema

Reports use schema version `1` and live at:

```text
docs/cyclomatic-complexity/<base12>__<branch-slug>__<plan-id>.md
```

The filename is for routing. Database ingestion must use the full identities in YAML front matter.

## Front matter

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | integer | Report contract version; currently `1`. |
| `report_identity` | string | SHA-256 identity of the base, branch, and plan routing tuple. |
| `plan_id` | string | Unsanitized stable plan identifier. |
| `plan_path` | string or null | Repository-relative plan document when one supplied the ID. |
| `branch` | string | Branch at generation time, or `detached`. |
| `base_commit` | string or null | Full `HEAD` analyzed as the baseline; null for an unborn repository. |
| `staged_diff_sha256` | string | SHA-256 of the staged binary diff excluding generated complexity reports. |
| `generated_at` | string | UTC ISO-8601 generation time. |
| `scope` | string | Always `git-index` in schema v1. |
| `metric` | string | Always `cognitive-complexity` for Complexipy reports. |
| `analyzer` | string | Always `complexipy` in schema v1. |
| `analyzer_version` | string | Exact version output from the executable. |
| `threshold` | integer | Effective maximum complexity allowed. |
| `review_required` | boolean | Whether a new or regressed function exceeds the threshold. |
| `disposition` | string | `no-regression`, `review-required`, `accepted`, `deferred`, or `refactored`. |
| `rationale` | string or null | Required for caller-supplied dispositions. |
| `unstaged_changes_ignored` | boolean | Whether unstaged changes existed but were excluded from analysis. |

## Function identity and deltas

The report matches functions between `HEAD` and the staged snapshot by repository-relative path and analyzer-reported function name. A unique pair receives a delta. Duplicate pairs are marked `ambiguous` rather than assigned an unreliable delta.

Statuses are `unchanged`, `improved`, `regressed`, `new`, `removed`, or `ambiguous`. Removed functions appear in the changes table but not the current-function table.

## Compatibility

Consumers must reject unknown major schema versions rather than guessing. Additive Markdown sections do not change the schema; changing front-matter meaning, identity rules, or normalized table columns requires a new version.
