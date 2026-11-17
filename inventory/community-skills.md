# Community skills

Snapshot of community skills intentionally downloaded through the cross-agent
skills installer. Their current contents are captured under `skills/`; this
file summarizes the generated `inventory/community-lock.json`, originally
captured on 2026-09-25, with `frontend-design` added on 2026-10-05.
These projects remain owned and licensed by their upstream authors. This is
historical import evidence. The active source/maintenance policy is now
`inventory/skill-policy.json`; immutable checkpoints are in `inventory/source-lock.json`.

| Skill | Upstream | Installed folder hash | Purpose/status |
|---|---|---|---|
| `autobrowse` | [browserbase/skills](https://github.com/browserbase/skills) | `0567025052d402028858de73fe397c72298d6d49` | Installed and used for browser automation research |
| `deepeval` | [confident-ai/deepeval](https://github.com/confident-ai/deepeval) | `fa2428181c528b8c3440755c04f7421598745d7f` | Installed and used for LLM/agent evaluation |
| `excel-automation` | [claude-office-skills/skills](https://github.com/claude-office-skills/skills) | `6b782ba55a18abcb612a0b1ae06a5b970be57a2e` | Installed for spreadsheet automation |
| `figma-use` | [figma/mcp-server-guide](https://github.com/figma/mcp-server-guide) | `4ba2615050e8340a11b0f43f6eee21ce73ff1c56` | Installed for Figma MCP usage |
| `find-skills` | [vercel-labs/skills](https://github.com/vercel-labs/skills) | `3013fdeb8a11b10b1eb795ec3ae8bfca38f7c26d` | Installed for community skill discovery |
| `frontend-design` | [anthropics/claude-plugins-official](https://github.com/anthropics/claude-plugins-official/tree/main/plugins/frontend-design) | `266f7e61a968fc9156a8eabed8583d4af3c5c52ce625b7115c83c5cc31048a2a` | Added 2026-10-05 for shared frontend design guidance; upstream instructions and Apache 2.0 license preserved |
| `typesafe-ai` | [typesafe-ai/skills](https://github.com/typesafe-ai/skills) | `678c375b883794bf4292715a43acbba5c84681aa` | Installed for TypeSafe AI workflows |

## Additional local imports

`create-rfc` was imported from the local installation on 2026-11-15 with author
`chalk`, version `1.0.0`, and no installer source record. On 2026-11-17 the owner
supplied the exact source:
[jerelvelarde/chalk-skills, skills/create-rfc](https://github.com/jerelvelarde/chalk-skills/tree/main/skills/create-rfc)
([discovery page](https://skills.rest/skill/create-rfc-jerelvelarde)).

The Agent Skills normalized payload was verified against upstream commit
`831619d9a5ddbce077f3433edd88d78d62c5c042`. Its policy is now
`community-origin` / `community-maintained`, with a source lock enabling
`./skillsctl pull-upstream --skill create-rfc`. Normalization changed frontmatter
representation while preserving the instruction body and attribution.
The hash below identifies the original import, not the normalized current file.

Imported `SKILL.md` SHA-256:
`faa3345ce038270a55b95d08fcd5c4288c554bc9869fed0ee0c0466f8f33c1b1`.

## Maintenance

Use `./skillsctl register` for explicit source admission and
`./skillsctl pull-upstream` for updates. Community-maintained content refreshes
only from a verified baseline; community-origin/self-maintained content produces
a review. Old folder hashes in this table are not assumed to be Git revisions.

Run `make catalog` and `make verify`, review and publish a contributor branch,
then install the merged shared revision with `./skillsctl install-from-repo`.
`make install` is the explicit development-link alternative. See [the command
reference](../README.md) for baseline initialization, review receipts, and cleanup.

Plugin-owned tools and configuration retain their separate lifecycle; see
[the plugin inventory](plugins.md).
