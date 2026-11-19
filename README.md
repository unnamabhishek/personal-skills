# Shared Agent Skills

This repository maintains a shared skill catalog for Codex, Claude Code, and Pi.
Canonical packages live in `skills/`. The registry records each skill's origin,
maintainer, capability, and activation status. The source lock records verified
community revisions. [Registry](inventory/skill-policy.json) · [Source lock](inventory/source-lock.json)

## Everyday commands

Use Python 3.11 or later with the dependencies in `requirements.txt` installed.

| Command | Default behavior |
|---|---|
| `./skillsctl pull-upstream` | Install and verify the active catalog from the current checkout's committed `HEAD`. Community skills install at the revisions recorded by that commit. |
| `./skillsctl diff-upstream` | Compare installed packages with the committed catalog. Report additions, missing skills, file changes, and available revision evidence. |
| `./skillsctl push-upstream` | Prepare verified local additions and changes in the repository working tree. Report blocked candidates and community reviews. |

All three commands process every skill by default. Use `--skills` followed by
space-separated names, package paths, or `SKILL.md` paths to narrow a run.
Quote paths that contain spaces. `--dry-run` previews actions without persistent
changes. `--json` returns structured output. Put global `--repo` and `--home` options
before the command when overriding the checkout or home directory.

```bash
git pull
./skillsctl pull-upstream
./skillsctl pull-upstream --skills create-rfc code-qa --dry-run
./skillsctl diff-upstream --branch main --stat
./skillsctl diff-upstream --skills create-rfc ~/.claude/skills/my-skill
./skillsctl push-upstream --skills create-rfc ~/.claude/skills/my-skill --dry-run
```

Pull uses the harnesses already recorded on the machine, or Codex and Claude
on a first install. To include Pi, pass `--harnesses codex claude pi`.
A selective pull can leave different skills pinned to
different revisions. Reload the harness if it caches skill discovery.

Diff groups repository and installed paths by skill. It shows unified text
patches by default. `--stat` lists changed paths. `--branch` uses a locally
available Git ref, such as `main` or `origin/main`. Discovery covers common
local skill roots and active plugin installations. Use `--project <dir>` and
repeatable `--source-dir <dir>` for other locations. Pass an exact package
path with `--skills` to select one of several copies.

## Contribute skills

Create or check out a contributor branch with Git. After reviewing the proposed
batch, run `push-upstream`, inspect the working-tree changes, and use Git to
stage, commit, and push them for review. The Git index is preserved by the
skill commands. Approved skills reach other machines when those machines
update their checkout and run `pull-upstream`.

Pass `--decisions <file.json>` when a candidate needs source or selection details.
Decision paths are relative to your current directory, or absolute. For example:

```json
{
  "my-workflow": {
    "path": "/home/me/.claude/skills/my-workflow",
    "origin": "self-origin",
    "maintenance": "self-maintained",
    "maintainer": "repository-maintainers",
    "capability": "my-workflow"
  },
  "community-skill": {
    "origin": "community-origin",
    "maintenance": "community-maintained",
    "maintainer": "repository-maintainers",
    "capability": "community-workflow",
    "source": {
      "url": "https://github.com/example/skills",
      "path": "skills/community-skill",
      "ref": "main",
      "revision": "original-upstream-commit"
    }
  }
}
```

Use `self-origin` for skills authored here. Community skills retain
`community-origin` when customized. Community-maintained packages must match a
verified upstream revision. For an existing customizable skill, supply the
community revision in the decision to prepare a review. The command reports the
review location. Edit its decisions template before applying:

```bash
./skillsctl review-community --apply-review <review-id> --decisions <file.json>
```

## Maintainer commands

- `make catalog` regenerates the manifest, index, and repository skill links.
  `make verify` runs structural validation and tooling tests.
- `./skillsctl audit-catalog` reports ownership, conflicts, migration status,
  and missing eval cases. Missing evals are warnings.
- `./skillsctl verify-sources --base-ref origin/main` verifies source checkpoints,
  community-maintained packages, and review receipts. CI runs this check.
- `./skillsctl set-maintenance --skill <id> --maintenance <mode>` changes
  community maintenance ownership while preserving origin.
- `./skillsctl cleanup` previews obsolete links and legacy commands.
  `--apply` retires eligible paths and `--restore <run-id>` restores a cleanup.

Use `pull-upstream` in place of `install-from-repo`, `sync-repo-skills`, and
standalone installation checks. Use `diff-upstream` for local discovery and
`push-upstream` to prepare additions and updates. Use Git directly for
publication. [Plugin inventory](inventory/plugins.md)

The Addy Osmani Agent Skills catalog is distributed under its MIT license.
Packages that bundle shared checklists use the self-maintained review workflow.
[Upstream](https://github.com/addyosmani/agent-skills) · [MIT license](inventory/licenses/addyosmani-agent-skills.txt)
