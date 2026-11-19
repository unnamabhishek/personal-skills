# Maintaining shared interactions

- This repository is the source of truth for managed Codex, Claude Code, and Pi
  skills. Every selected harness receives the same active catalog by default.
- Edit canonical instructions under `skills/`. `inventory/skill-policy.json`
  declares source, ownership, capabilities, and migration status. Missing source
  records require reconciliation before claiming local authorship.
- Repo-local `.agents/skills/` contains generated links. Run `make catalog`
  after catalog changes and `make verify` for repository changes.
- Use `skillsctl pull-upstream` to install the current commit and verify links.
  Use `skillsctl diff-upstream` to compare local skills. Use
  `skillsctl push-upstream` to prepare validated repository edits.
- Keep Git transport and review explicit. Review, stage, and commit intended
  files, then use Git to publish a contributor branch for review before merge.
- Community-maintained content must match its verified baseline.
  Self-maintained community updates require explicit review. Preserve origin,
  source checkpoints, and review receipts.
- Command workflows are native Agent Skills. Use `skillsctl cleanup` for legacy
  aliases and generated links.
- Missing evals are warnings. Tooling tests validate the manager. Record
  reusable learning in maintained skill instructions, references, and evals.
- Keep plugin configuration and dependencies explicit across harnesses. Remove
  redundant implementations and use Git history for previous versions.
- Keep credentials, sessions, generated backups, and plugin caches outside
  commits.
