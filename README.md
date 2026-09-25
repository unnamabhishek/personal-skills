# Personal Skills

This repository is the source of truth for Abhishek's coding-agent skills,
custom commands, and the third-party extensions intentionally in use.

## Repository layout

```text
skills/
  <skill>/                Canonical copy of every captured skill package
    SKILL.md               Required skill entry point
    evals/                 Required evaluation cases (`.gitkeep` until added)
    agents/                Optional agent metadata
    scripts/               Optional deterministic helpers
    references/            Optional supporting documentation
    assets/                Optional output assets
commands/
  claude/                  Custom Claude Code slash commands
inventory/
  agent-skills.json        Maps canonical packages to Codex and/or Claude
  community-skills.json    Declarative list of wanted community skills
  community-lock.json      Generated capture of installed community revisions
  community-skills.md      Installed third-party skills and provenance
  plugins.md               Marketplace-managed plugins and pinned versions
scripts/
  skill_sync.py            Capture, validate, install, and check artifacts
tests/
```

The repository contains the actual contents of every directly installed skill
under `~/.codex/skills` and `~/.claude/skills`. Claude symlinks are dereferenced
during capture, and identical packages used by both agents are stored once.
`inventory/agent-skills.json` records which agent receives each package.

Codex's built-in `.system` skills, plugin/cache directories, and generated Vibe
runtime-session outputs are excluded because their owning applications update
them. Marketplace plugin versions are still recorded in `inventory/plugins.md`.
Every captured `SKILL.md`, including skills bundled inside a larger package,
has a sibling `evals/` directory.

## First-time setup

```bash
git clone https://github.com/unnamabhishek/personal-skills.git
cd personal-skills
python3 scripts/skill_sync.py validate
python3 scripts/skill_sync.py install --dry-run
python3 scripts/skill_sync.py install
```

`install` uses the agent manifest to copy Codex packages to `~/.codex/skills`,
Claude packages to `~/.claude/skills`, and version-controlled commands to
`~/.claude/commands`. It only manages names present in the manifest and never
removes unrelated installed skills or commands.

## Regular sync

Run this whenever you start work on a new machine or want the latest version:

```bash
git pull --ff-only
python3 scripts/skill_sync.py validate
python3 scripts/skill_sync.py install
python3 scripts/skill_sync.py check
```

Or use the shorthand:

```bash
make sync
```

## Maintain community skills

Edit only `inventory/community-skills.json` when adding or removing a community
skill. Each entry declares an upstream source, skill name, and target agents:

```json
{
  "name": "find-skills",
  "source": "vercel-labs/skills",
  "agents": ["codex", "claude"]
}
```

Then reconcile the machine with that desired list:

```bash
make update-community
make capture
make validate
git diff --stat
```

`make update-community` re-runs the upstream installer for every listed skill,
so it installs missing skills and updates existing skills. It also uninstalls
skills that are present in the last generated `community-lock.json` but were
removed from the desired list. It copies each installed package into the shared
`~/.agents/skills` directory and the requested Codex/Claude directories so
custom `AGENTS.md` and command files can depend on the same names everywhere.

Preview the reconciliation without making changes:

```bash
python3 scripts/skill_sync.py update-community --dry-run
```

`make capture` snapshots the resulting installed contents under `skills/` and
regenerates `inventory/community-lock.json`. Do not manually edit captured
community packages or the generated lock; change the desired list and reconcile
again. Commit both the desired list and captured lock/snapshot.

The updater uses the cross-agent Skills CLI through `npx`, so Node.js and npm
must be installed. The commands and Python synchronization script work on macOS
and Linux. GNU-specific shell tools are not required.

### Restore the repository-pinned versions

Install the exact community versions stored in the checked-out Git commit:

```bash
make install-community
make check-community
```

Without `make`, run:

```bash
python3 scripts/skill_sync.py install-community
python3 scripts/skill_sync.py check-community
```

This copies every desired community package from `skills/` to the shared
`~/.agents/skills`, Codex `~/.codex/skills`, and Claude
`~/.claude/skills` directories. It does not contact upstream repositories, so
all machines checked out at the same Git commit receive the same contents.
The command treats these six installed package directories as repository-owned:
stale files and uncommitted local edits inside them are replaced so a machine
cannot retain a mixture of two community versions. Other skill directories are
untouched.

Preview the changes first with:

```bash
python3 scripts/skill_sync.py install-community --dry-run
```

Claude marketplace plugins are updated from Claude Code's `/plugin` manager.
After an intentional plugin change, update `inventory/plugins.md` from
`~/.claude/plugins/installed_plugins.json`. Direct skills exposed under
`~/.claude/skills` are included by the next `make capture`.

## Capturing local changes

Use capture when a skill or command was created, installed, or changed inside
Codex or Claude Code:

```bash
make capture
make validate
git diff --stat
git status --short
```

Capture replaces the repository's `skills/` and `commands/claude/` snapshots
with the current installed state. It dereferences top-level symlinks, ignores
transient Python/Git cache files and Vibe runtime receipts, adds missing eval
scaffolds, deduplicates identical cross-agent packages, and stops if
recognizable live-secret formats are found. Always review the Git diff before
committing.

Three captured upstream packages currently use agent-specific frontmatter that
the strict Codex validator does not recognize: `autobrowse`, `excel-automation`,
and `figma-use`. Their metadata is intentionally preserved byte-for-byte; the
repository validator accepts required `name` and `description` fields while
retaining cross-agent extensions.

To save an intentional change, edit the copy in this repository, run
`make check`, then commit and push it:

```bash
git add skills commands inventory
git commit -m "Update agent skills"
git push
```

For the first publication of this new repository, establish the upstream with:

```bash
git add .
git commit -m "Initialize personal skills repository"
git push -u origin main
```

You can either edit the repository copy and run `make sync`, or intentionally
edit/install locally and run `make capture`. Do not run `install` over an
unreviewed local change; use `python3 scripts/skill_sync.py check` first.

### Optional scheduled check

A scheduled job should run `check`, not `install`, so background automation
does not overwrite unreviewed local changes. For example, from this repository:

```cron
0 9 * * 1 cd /absolute/path/to/personal-skills && /usr/bin/python3 scripts/skill_sync.py check
```

## Adding a skill

1. Create or install the skill under the appropriate agent's skills directory.
2. Run `make capture` to add it to `skills/<lowercase-hyphenated-name>/` and
   update the agent manifest.
3. Keep `skills/<name>/evals/.gitkeep` until real evals exist.
4. Put optional scripts, references, assets, or agent metadata beside it.
5. Run `make validate` and `make test`.

## Updating community inventories

- The editable desired set is
  [`inventory/community-skills.json`](inventory/community-skills.json).
- Captured upstream revisions are generated in
  [`inventory/community-lock.json`](inventory/community-lock.json) and
  summarized in [`inventory/community-skills.md`](inventory/community-skills.md).
- Marketplace-managed Claude plugins are recorded in
  [`inventory/plugins.md`](inventory/plugins.md).

For community skills, edit only the desired set and then run
`make update-community && make capture`. Update the human-readable summary when
useful. Do not commit caches, access tokens, marketplace checkouts, or
machine-specific Claude/Codex configuration.

## Before publishing

This snapshot can include employer-specific skills, branded assets, and
third-party code. Confirm that the GitHub repository is private or that you have
permission to publish every captured package before pushing. In particular,
review `twg-*`, `shl-brand`, and any bundled third-party licenses.
