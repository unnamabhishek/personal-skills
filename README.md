# Shared Agent Skills

This repository is the shared source for Codex, Claude Code, and Pi skills.
`skills/` contains canonical instructions and supporting files. The active
catalog, origin, maintenance owner, and upstream paths are explicit in
[`inventory/skill-policy.json`](inventory/skill-policy.json).

Normal installation uses a pinned snapshot of `origin/main`, in a separate Git
worktree. Contributor edits stay in the authoring checkout until published and
installed. All selected harnesses receive the same active skill catalog.

## Commands

Requires Python 3.11+, Git, Make, and the dependency in `requirements.txt`:

```bash
python3 -m pip install -r requirements.txt
./skillsctl --help
```

Every `skillsctl` command is listed below. Run `./skillsctl <command> --help`
for its flags. The examples in later sections explain the complete workflows.

| Command | Purpose |
|---|---|
| `./skillsctl install-from-repo` | Install the latest shared branch snapshot; `--dry-run` previews changes and `--use-checkout` installs development links |
| `./skillsctl check-installed` | Fetch the shared branch and flag missing, changed, or wrongly linked installed skills; `--offline` cannot certify freshness |
| `./skillsctl check-local` | Check links and content against the recorded local installation without fetching the remote |
| `./skillsctl publish-to-repo --branch skills/my-change --message "Improve skills"` | Validate staged changes, commit, and push to a contributor branch; `--dry-run` validates without committing or pushing |
| `./skillsctl pull-upstream` | Update all eligible community skills and report blocked entries; use `--skill <logical-id>` to select a skill |
| `./skillsctl update-community` | Alias for `pull-upstream`, with the same options and source rules |
| `./skillsctl cleanup` | Preview obsolete links and legacy commands; `--apply` performs eligible cleanup and `--restore <run-id>` restores a recorded cleanup |
| `./skillsctl audit-catalog` | Audit provenance, format, duplicate owners, migration status, and eval coverage |
| `./skillsctl verify-sources --base-ref origin/main` | Verify registered source checkpoints and community-maintained payloads; optionally compare checkpoints with a Git revision |
| `./skillsctl set-maintenance --skill <logical-id> --maintenance <mode>` | Switch between `self-maintained` and `community-maintained` while preserving community origin and upstream tracking |
| `./skillsctl register --skill <logical-id> --origin <origin> --maintenance <mode> --maintainer <owner> --capability <unique-job>` | Register an existing canonical package with explicit source ownership; see the registration examples below |

Global options go before the command: `--repo <checkout>` selects the repository,
`--home <directory>` selects the installation home, and `--json` requests structured
output. `--json` also works after a command. `--help` works globally and for every
command. For example:

```bash
./skillsctl --repo /path/to/personal-skills check-installed --json
./skillsctl install-from-repo --harnesses codex claude --dry-run
```

| Command-specific options | Applies to |
|---|---|
| `--harnesses codex claude pi` | `install-from-repo`, `check-installed`, `check-local`, `cleanup`; choose only the harnesses you need |
| `--dry-run` | `install-from-repo`, `publish-to-repo`, `pull-upstream`, `update-community`, `cleanup` |
| `--skill <logical-id>` (repeatable), `--upstream <source-id>`, `--baseline-ref <original-commit>` | `pull-upstream` and `update-community`; baseline initialization requires an explicit skill |
| `--apply-review <review-id> --decisions <file.json>` | `pull-upstream` and `update-community`; apply a reviewed update instead of fetching another one |
| `--project <directory>`, `--migrate-command <file.md> --skill <name>` | `cleanup`; project cleanup or preparation of a native skill candidate |
| `--source-url <https-git-url> --source-path <path>`, `--ref <ref>`, `--pending` | `register`; community source details and optional pending status |
| `--direct` | `publish-to-repo`; requires `publish_mode: direct-allowed` in the distribution policy and is disabled by this repository's default topic-branch policy |

Use `--json` for machine-readable output. `check-installed` exits **0** when
installed content and links match, **1** for differences, and **2** when remote
freshness cannot be established. `--offline` always reports freshness unknown;
it cannot certify that pushed changes are present. Checks compare content, not
just directory names. They fetch without merging into your contributor branch.

`inventory/distribution.json` selects the shared remote and branch. The first
installation defaults to Codex and Claude. Add Pi explicitly with
`--harnesses codex claude pi`. Later calls use the recorded scope unless
`--harnesses` is supplied. Unselected harness profiles are preserved. Codex and
Pi share `.agents/skills`; when a revision change would affect both configured
profiles, the installer requires both in `--harnesses`.

Run `make check` after installing to check the recorded local installation.
Use `check-installed` when the question is whether pushed changes have arrived.
A harness may need a restart or skill reload to notice new entries.

## Contribute and publish

```bash
# Edit canonical skill files in this checkout.
make catalog
make verify
git diff
# Stage only the intended files, including generated catalog links.
git add <reviewed-paths>
./skillsctl publish-to-repo --branch skills/my-change \
  --message "Improve skills" --dry-run
./skillsctl publish-to-repo --branch skills/my-change \
  --message "Improve skills"
```

Publication validates the exact staged tree in an isolated worktree, runs
`make verify`, checks source locks and community-owned content, and scans outgoing
files for recognizable secret patterns. CI repeats repository checks and
`skillsctl verify-sources --base-ref origin/main` to verify recorded source
checkpoints against upstream. It reports missing eval cases before
committing or pushing. **Missing evals are allowed; no override flag is needed.**
Placeholder `.gitkeep` files do not count as evals. Structural validation and
sync-tool tests do not prove a skill's behavior or external dependencies.

Tracked unstaged edits stop publication; untracked files are reported and excluded.
The default policy requires a topic branch. Review and merge that branch into
`main` through your normal process, then run `install-from-repo` on each machine.
Publication never pushes to a third-party skill source. It does not force-push,
rebase, auto-merge, or change branch protection. A rejected push leaves its local
commit available for reconciliation.

For live development links, explicitly use:

```bash
./skillsctl install-from-repo --use-checkout
make check
```

This mode exposes uncommitted edits on this machine and is reported as
`development`. Normal installs reject modified installed snapshots; preserve
and reconcile those edits in the authoring checkout first. Retain the clone and
its release worktrees while using their installed links.

## Sources and upstream updates

| Origin | Maintenance | Upstream behavior |
|---|---|---|
| `self-origin` | `self-maintained` | Source is this repository and its canonical path; no upstream pull |
| `community-origin` | `community-maintained` | Refresh from a verified upstream baseline; refuse local customizations |
| `community-origin` | `self-maintained` | Compare baseline, local content, and new upstream; prepare a review without changing canonical files |

Community records specify a credential-free HTTPS Git repository URL, path,
ref, source ID, and whether updates are enabled. Sources are independent of the
shared distribution branch. `inventory/source-lock.json` records immutable
upstream commits and normalized payload digests. Upstream code and install
scripts are not executed by the fetcher.

Existing imports with no recorded baseline need their **original upstream
revision**, verified before initialization:

```bash
./skillsctl pull-upstream --skill <logical-id> \
  --baseline-ref <original-upstream-commit> --dry-run
./skillsctl pull-upstream --skill <logical-id> \
  --baseline-ref <original-upstream-commit>
```

Do not choose today's upstream revision as a guessed historical baseline.
Community-maintained content must match the selected baseline. Metadata-only
normalization converts supported fields to the Agent Skills format; extra
frontmatter fields are preserved under `metadata`. Repository `.gitkeep`
scaffolding is excluded from upstream comparisons.

To start customizing an upstream skill while retaining its source tracking:

```bash
./skillsctl set-maintenance --skill create-rfc --maintenance self-maintained
./skillsctl pull-upstream --skill create-rfc
```

A maintained-fork pull writes an overview, candidate files, and decision template
under `.skillsctl/reviews/<review-id>/`. Review the baseline-to-upstream and
baseline-to-local diffs. Each changed file can be accepted, rejected, modified,
or deferred. For `modify`, edit its candidate file. Save a decisions JSON object
using the template, then apply it:

```bash
./skillsctl pull-upstream --apply-review <review-id> \
  --decisions <decisions.json>
make catalog
make verify
```

The updater rejects stale reviews if source policy, baseline, or local content
changed. Portable receipts live in `inventory/upstream-reviews/`; include them
in the commit. Deferred items do not advance the baseline. Earlier decisions
are carried forward when the result is unchanged. Rejected changes remain
intentional local differences after a completed review advances the baseline.
Multiple upstreams must be reviewed separately with `--upstream <source-id>`.
Updates are atomic per package. A batch continues across independent packages,
reports blocked skills with their reasons, and exits nonzero if any were blocked.
Inspect its results and the Git diff before publishing successful updates.

Switching back to community maintenance requires that all customizations have
been reconciled and the package again matches its verified baseline.

## Add or resolve a skill

Create or selectively copy a reviewed package into `skills/<name>/`. Do not copy
whole harness directories, credentials, sessions, plugin caches, or backups.
Every active skill needs valid Agent Skills frontmatter, a source, a maintainer,
and a canonical capability. Register an owned workflow with:

```bash
./skillsctl register --skill my-skill --origin self-origin \
  --maintenance self-maintained --maintainer <owner> --capability <unique-job>
```

For a community package:

```bash
./skillsctl register --skill my-skill --origin community-origin \
  --maintenance self-maintained --maintainer <owner> --capability <unique-job> \
  --source-url https://github.com/<owner>/<repository> \
  --source-path skills/my-skill --ref main
make catalog
make verify
```

Only claim `self-origin` for locally authored instructions. Registration refuses
unresolved community origins and duplicate public capability owners. Use
`--pending` for a known source awaiting format or workflow consolidation. Unknown
historical origins remain explicit pending migration records until resolved.
`make new-skills` remains a read-only inventory of machine-local candidates;
the legacy automatic importer is not the source-policy admission workflow.

The validator enforces the [Agent Skills specification](https://agentskills.io/specification)
with an ASCII lowercase naming convention and an explicit supported-frontmatter
subset. Tool permissions and plugin dependencies still depend on the harness;
see [the plugin inventory](inventory/plugins.md).

## Cleanup and rollback

New installs create native skill directories/links, never `.claude/commands`
wrappers. Cleanup removes only unchanged journal-owned aliases with a verified
native replacement. It preserves unique commands, modified owned paths, and
unowned lookalikes as findings that need review. It does not follow a directory
symlink into another project or delete plugin caches.

```bash
./skillsctl cleanup
./skillsctl cleanup --apply
./skillsctl cleanup --restore <run-id>
```

Backups and a restore manifest live under
`~/.personal-skills-backups/<run-id>/` (the ID starts with `cleanup-`). Restore refuses to overwrite newer
changes. `--project /path/to/project` explicitly scopes a project cleanup.
For a unique legacy command, prepare a skill candidate without deleting it:

```bash
./skillsctl cleanup --migrate-command /path/to/command.md \
  --skill my-skill --apply
```

Review the candidate in `.skillsctl/migrations/`, copy any referenced assets,
resolve harness-specific instructions, and register its source before promotion.
A command filename is not evidence of authorship or safe deletion.

## Repository layout and migration

- `skills/`: canonical payloads; excluded source material is retained for review.
- `inventory/skill-policy.json`: active, pending, and retired entries; source and
  maintenance tags, canonical capabilities, aliases, and migration reasons.
- `inventory/agent-skills.json`, `.agents/skills/`, and the interaction index:
  generated by `make catalog`; repository discovery exposes only active entries.
- `inventory/source-lock.json`, `inventory/upstream-reviews/`: source checkpoints
  and review evidence shared between machines.
- `inventory/community-*.json`: historical import
  evidence; the new source policy controls upstream updates.
- `.skillsctl/`: ignored local reviews and candidates.
- `scripts/skill_manager/`: CLI implementation; `tests/`: isolated integration tests.

The initial migration selects **334 active** workflows, leaves **35 pending**,
and retires **22 overlapping entries** from discovery. Source files and attribution
are preserved. The detailed decisions and unresolved origins are in
[the catalog audit](.chalk/docs/engineering/1_rfc_skill_catalog_audit.md) and policy.
`create-rfc` now has the exact Chalk repository source and a verified immutable
baseline. Octocode's redundant source package and import record were removed;
`create-rfc` is the only public RFC workflow. The cleanup alias remains so older
machines can retire their installed Octocode links without carrying its payload.

The [Addy Osmani Agent Skills](https://github.com/addyosmani/agent-skills)
catalog is distributed under its [MIT license](inventory/licenses/addyosmani-agent-skills.txt).
Skills that use upstream shared checklists bundle them under their own
`references/` directories and use the self-maintained review workflow. When
reviewing those skills, check upstream's top-level `references/` for updates
to the bundled checklists.

To adopt the catalog from `main` on another machine, clone or update this
repository, install `requirements.txt`, and run `./skillsctl install-from-repo`.
`check-installed` can also diagnose the older branch format during migration.
Existing global links are not switched merely by changing the catalog in a
checkout. Preview installation to see which excluded legacy links will be retired.
Cleanup recovery data stays machine-local; do not add backup or archive copies of
retired skills to this repository.

## Make commands and compatibility

`make` with no target runs `make catalog`. All targets are listed here, including
retired commands so an old workflow fails with an explanation rather than being
mistaken for a supported import path.

| Make command | Behavior |
|---|---|
| `make catalog` | Regenerate the manifest, index, and repo discovery links |
| `make validate` | Validate repository structure, inventories, source policy, and generated catalog |
| `make test` | Run the synchronization tooling's unit and integration tests |
| `make verify` | Run `make validate` and `make test` |
| `make install` | Explicit development install from the checkout (`install-from-repo --use-checkout`) |
| `make sync` | Install the shared remote branch snapshot (`install-from-repo`) |
| `make check` | Check the recorded local installation (`check-local`); no remote freshness claim |
| `make install-community` | Compatibility alias for `make install`; installs the same unified catalog |
| `make check-community` | Compatibility alias for `check-local`; checks the same unified catalog |
| `make update-community` | Tag-aware upstream pulls; historical baselines required |
| `make new-skills` | List installed packages not yet present in the repository; does not import them |
| `make audit` | Audit the catalog (`audit-catalog`) |
| `make cleanup` | Preview cleanup; use `./skillsctl cleanup --apply` to apply it |
| `make sync-new-skills` | Disabled for source-policy repositories; selectively copy a reviewed package and use `skillsctl register` |
| `make capture` | Retired; refuses to bulk-copy global folders over canonical repository files |

The legacy `python3 scripts/skill_sync.py` entry point remains for compatibility.
Its `install`, `install-community`, `check`, `check-community`, and
`update-community` actions redirect to the corresponding `skillsctl` workflows.
Use `python3 scripts/skill_sync.py --help` for discovery options such as
`new-skills --source-dir <directory>`. New automation should use `skillsctl` and
its JSON output.
