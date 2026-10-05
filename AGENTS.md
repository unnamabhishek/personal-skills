# Maintaining shared interactions

- This repository is the source of truth for managed Codex, Claude Code, and Pi
  interactions. All three harnesses receive the same top-level skill catalog.
- Edit canonical instructions under `skills/`. Repo-local `.agents/skills` and
  installed global package links resolve to those same files.
- Command workflows are skills. `commands/claude/` contains compatibility links,
  not separate copies of the instructions.
- After adding or removing a package, run `make catalog` to refresh the package
  manifest and the logical index. Run `make verify` for repository changes and
  `make check` after installing links.
- Update upstream-owned packages through `make update-community`. Preserve
  community provenance and review diffs. Put personal customizations in a
  separate skill or maintained fork.
- Record reusable learning in the relevant personal skill's instructions,
  references, and eval cases. Do not bulk-capture global folders over the repo.
- Keep plugin-specific configuration and dependencies explicit. Shared content
  does not imply that every harness has the same runtime tools or permissions.
- Do not commit credentials, sessions, generated backups, or plugin caches.
