# Maintaining shared interactions

- This repository is the source of truth for managed Codex, Claude Code, and Pi
  skills. Every selected harness receives the same active catalog.
- Edit canonical instructions under `skills/`. `inventory/skill-policy.json`
  declares source, maintenance owner, capabilities, and migration status.
  Never infer self-authorship merely from a missing source record.
- Repo-local `.agents/skills/` contains generated links to active canonical skills.
  Normal global installs use a committed distribution worktree. Use
  `install-from-repo --use-checkout` explicitly for development links.
- Command workflows are native Agent Skills. Do not add `.claude/commands`
  wrappers. Use `skillsctl cleanup` to review old aliases before retiring them.
- After catalog changes, run `make catalog`. Run `make verify` for repository
  changes and `make check` after installing. Use `skillsctl check-installed`
  to establish whether the remote branch is reflected on the machine.
- Use `skillsctl pull-upstream` (or `make update-community`) for community updates.
  Preserve origin and source checkpoints. Community-maintained content must match
  its baseline; self-maintained community content requires an explicit review.
- Missing skill evals are warnings, not publication blockers. Do not call tooling
  tests a behavioral evaluation of all skills. Record reusable learning in the
  relevant maintained instructions, references, and eval cases.
- Publish reviewed staged changes with `skillsctl publish-to-repo` to a contributor
  branch. Do not bulk-capture global folders over the repo.
- Keep plugin configuration and dependencies explicit. Shared instructions do
  not imply identical runtime tools or permissions across harnesses.
- Remove redundant source packages once the canonical workflow is chosen. Do
  not keep backup or archive copies in the repository; use Git history. Keep
  migration aliases only when they help clean installations on older machines.
- Do not commit credentials, sessions, generated backups, or plugin caches.
