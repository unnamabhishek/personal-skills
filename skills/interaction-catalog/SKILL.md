---
name: interaction-catalog
description: Find and load a personal interaction, command, or bundled skill by logical ID across Codex, Claude, and Pi. Use when a workflow is missing from the harness skill picker or when asked which shared interactions are available.
---

# Shared interaction catalog

The canonical instructions are versioned in this repository. Harness discovery
and invocation syntax can differ; the workflow content is shared.

1. Read [the interaction index](references/catalog.md). The logical ID is the
   skill's directory path relative to the repository's `skills/` directory.
2. Match the requested ID or task to an active entry. Entries marked pending or
   retired are migration records, not alternate public workflows. Consult
   `inventory/skill-policy.json` for their canonical replacement and source.
3. Follow its `SKILL.md` link and read the instructions before acting. Resolve
   the index's relative links from the real, symlink-resolved index directory.
4. Resolve that skill's supporting files relative to its own canonical directory.
5. Use the tools available in the current harness. If the workflow requires a
   missing connector or executable, identify that dependency rather than claiming
   the workflow is available merely because its instructions can be read.

To improve a personal interaction, edit its canonical instructions, references,
or eval cases, then review the Git diff. Community snapshots are updated through
the repository updater; put intentional customizations in a separate personal
skill or a maintained fork. Never overwrite an upstream snapshot as incidental
"learning" during a task.
