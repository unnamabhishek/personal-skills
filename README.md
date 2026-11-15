# Personal interactions

This repository owns one versioned set of personal and community-maintained
skills, commands, references, scripts, and evaluation cases. Codex, Claude Code,
and Pi use that same set globally. Harness-specific locations and invocation
syntax are adapters around the shared content.

## Source of truth

```text
skills/<name>/
  SKILL.md                 Canonical instructions, including command workflows
  references/              Supporting knowledge and durable learning
  scripts/                 Reusable executable helpers
  assets/                  Supporting assets
  evals/                   Examples and expected behavior
skills/interaction-catalog/
  references/catalog.md    Generated index of top-level and bundled skills
commands/claude/*.md        Relative aliases to canonical command skills
.agents/skills -> ../skills Repo-local Codex/Pi discovery
inventory/
  agent-skills.json         Generated single package list for all three harnesses
  community-skills.json     Desired upstream sources (editable)
  community-lock.json       Captured upstream metadata and snapshot hashes
  community-skills.md       Human-readable provenance
  local-skills.json         Import history and reported installer provenance (when used)
  plugins.md                Harness-specific plugin versions and sources
scripts/skill_sync.py       Catalog, validation, global links, and staged updates
```

`skills/` and this checkout's `.agents/skills/` are the same files. Global skill
folders link to the same canonical package directories. An edit through any
managed link is a repository edit; there is no copy-back step.

All top-level packages are shared. `inventory/agent-skills.json` no longer has
separate per-harness allowlists. Generate it with `make catalog` after adding or
removing a package. The logical ID of any skill is its directory path relative
to `skills/`, for example `code-qa` or `vibe/bundled/skills/docx`.

Harnesses differ in how they discover bundled skills and how much of their skill
list fits in context. Use `interaction-catalog` to find and open any of the
versioned instructions by logical ID, including nested entries. Availability of
instructions does not install the tools, MCP connectors, or runtimes they need.
Plugin versions, upstream sources, installation steps, and runtime dependencies
are recorded in [the plugin inventory](inventory/plugins.md). Update that
inventory after intentional plugin installs, removals, or upgrades, then run
`make verify` and commit the reviewed change. Plugin caches and authentication
state remain managed by their owning harnesses; `make install` installs shared
skill links and does not install plugins.

## Install from this repository

Run all commands from the repository root. Paths in this README are relative to
that root; the installer handles harness-specific destinations.

```bash
make verify
python3 scripts/skill_sync.py install --dry-run
make install
make check
```

The first installation defaults to Codex and Claude Code. Later `make install`,
`make sync`, and `make check` use the harnesses recorded in the installation
journal. Select a scope explicitly, or add Pi later:

```bash
python3 scripts/skill_sync.py install --harnesses codex claude
python3 scripts/skill_sync.py check --harnesses codex claude
# When ready to enable Pi explicitly:
python3 scripts/skill_sync.py install --harnesses pi
```

Scoped installation preserves other harnesses' files and journal entries. It
does not create Pi-specific folders when only Codex and Claude are selected.
Pi itself can also discover the shared installation if launched.

The installer links selected harnesses to these repository sources:

| Repository path | Purpose |
|---|---|
| `skills/<name>/` | Canonical package shared by every selected harness |
| `skills/<name>/SKILL.md` | Shared instructions, including command workflows |
| `commands/claude/<name>.md` | Compatibility alias to the canonical command skill |
| `.agents/skills` | Repo-local discovery link to `skills/` |
| `scripts/skill_sync.py` | Harness destination mapping and installation behavior |

Existing files at managed names are backed up before linking. Unrelated skills,
plugins, settings, credentials, and built-in skills are left alone. A machine-local
installation journal lets subsequent installs retire only previously managed
links when a package is removed. Installation rolls back its file moves if it
fails. Use the dry run above to inspect destinations for the current machine.

Keep this checkout available while using the skills. After moving the checkout,
run `make install` again to refresh the absolute global links. Restart the harness
or reload its skills if its current session still shows old metadata.

## Invoke the same interaction

| Workflow | Codex CLI | Claude Code | Pi |
|---|---|---|---|
| Explain specific code | `$code-qa` | `/code-qa` | `/skill:code-qa` |
| Apply personal code style | `$code-style` | `/code-style` | `/skill:code-style` |
| Explore a codebase | `$explore-codebase` | `/explore-codebase` | `/skill:explore-codebase` |
| Find any shared/bundled workflow | `$interaction-catalog` | `/interaction-catalog` | `/skill:interaction-catalog` |

Supply the path or question alongside the invocation. The same `SKILL.md`
contains the workflow in each harness. Tools and command syntax can differ;
harness-specific tool permissions are not portable guarantees.

References: [Codex skills](https://learn.chatgpt.com/docs/build-skills),
[Claude skills and commands](https://code.claude.com/docs/en/skills),
[Pi skills](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/skills.md).

## Routine updates and verification

| Task | Command |
|---|---|
| Pull the versioned content | `git pull --ff-only` |
| Refresh package list and logical index | `make catalog` |
| Validate content structure and inventories | `make validate` |
| Validate and test the sync tooling | `make verify` |
| Install/refresh global links | `make install` |
| Verify every managed global link | `make check` |
| Pull, validate, install, and check | `make sync` |
| List newly installed skills missing from the repo | `make new-skills` |
| Import new installed skills and sync harness links | `make sync-new-skills` |
| Preview community upstream updates | `python3 scripts/skill_sync.py update-community --dry-run` |
| Fetch community updates into the repo | `make update-community` |
| Check links for community packages | `make check-community` |

`make test` tests catalog, migration, linking, and update behavior. It does not
run every skill's behavioral evals or prove that all external dependencies work.
`install-community` remains an alias for the unified installation; it does not
create a second set of copies or fetch from upstream.

## Import newly installed skills

After installing a skill with `npx skills`, discover packages in its shared
global skill directory that are missing from `skills/`:

```bash
make new-skills
python3 scripts/skill_sync.py sync-new-skills --dry-run
make sync-new-skills
make verify
make check
```

Discovery reads installed packages, not npm's executable cache. Only new package
names are imported; existing repository skills are never overwritten by imports.
To select specific packages or harnesses:

```bash
python3 scripts/skill_sync.py sync-new-skills --skills my-new-skill --dry-run
python3 scripts/skill_sync.py sync-new-skills --skills my-new-skill --harnesses codex claude
```

Both commands accept `--source-dir <directory>` for skills installed elsewhere.
By default, sync uses the previously installed harnesses, or Codex and Claude
Code on first installation. It stages the selected packages, adds missing eval
scaffolds, validates the result, refreshes the catalog, and installs and checks
the shared links. Existing destination files are backed up before linking.
Broken or external symlinks are rejected; directory symlinks inside a package
must be expanded before import.

`inventory/local-skills.json` records the import and any available installer
source metadata. Missing metadata means the upstream is unknown; imported
packages are not automatically enrolled in `make update-community`. Review
their source before adding them to `inventory/community-skills.json`.

An import validation failure leaves the repository unchanged. If linking fails
after a successful import, the imported files remain; rerun `make install` and
`make check` after resolving the failure. Sync does not commit or push. Review
and save the result using the commands under **Save reviewed changes** below.

## Update community content

Edit `inventory/community-skills.json` to add/remove an upstream source. Every
entry targets `codex`, `claude`, and `pi`. Preserve upstream-owned snapshots;
put personal customizations in a separate skill or a maintained fork.

```bash
python3 scripts/skill_sync.py update-community --dry-run
make update-community
make verify
git diff --stat
git diff
make install
make check
```

The updater uses `npx skills` in disposable **project-scoped** staging directories,
without the global flag. It downloads all desired packages, adds missing eval
scaffolds, checks for recognizable secrets, validates the proposed snapshot,
then updates `skills/`, the unified manifest, and `community-lock.json` together
with rollback on failure. Previous snapshots are kept under the ignored
`.personal-skills-backups/` directory. Node.js, npm, and network access are needed.

Save/reconcile changes to the affected community packages and lock before
updating; the updater refuses to overwrite dirty versions of those files. The
editable desired manifest may have pending changes. Other personal skills and
command content are retained. Existing global links see successfully updated
content immediately; run `make install` to add or retire package links.

The repository's Git commit pins the actual complete snapshot. New updater runs
also record a SHA-256 tree hash; older captured upstream hashes retain their
original format. `git pull` and `make install` use the committed contents without
fetching a newer community version. Review and commit upstream diffs deliberately.

## Improve skills and record learning

1. Edit a personal skill's `SKILL.md`, supporting `references/`, or scripts.
2. Add a representative example and expected behavior under `evals/`.
3. Try the workflow in the relevant harnesses; note tool-specific limitations.
4. Run `make verify` and inspect `git diff`.
5. Commit the reviewed changes. All managed links already use the edited files.

There is no background learning or automatic commit. A reusable correction
becomes durable when it is written into the canonical files and versioned.

To add a skill, create `skills/<lowercase-hyphenated-name>/SKILL.md` with `name`
and `description` frontmatter, plus an `evals/` directory. Then run:

```bash
make catalog
make verify
make install
make check
```

The same pattern works for a command: express the reusable instructions as a
skill so all harnesses can invoke it. Add a relative alias in `commands/claude/`
only when an existing legacy command needs to be preserved.

Bulk `make capture` is retired and fails without changing files. It used to
replace the repository from global copies, which conflicts with the repository
being authoritative. Use `make new-skills` and
`python3 scripts/skill_sync.py sync-new-skills --skills <name>` to import selected
installed packages instead.
Do not copy entire global directories back over this repository.

## Save reviewed changes

```bash
git status --short
git diff --check
git diff
git add skills commands inventory scripts tests Makefile README.md .gitignore .agents/skills
git commit -m "Update shared agent interactions"
git push
```

The repo-local discovery link must be committed along with the source files so
new clones receive it. Global links and backups are machine-local state.
