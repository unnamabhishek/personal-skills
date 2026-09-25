# Community skills

Snapshot of community skills intentionally downloaded through the cross-agent
skills installer. Their current contents are captured under `skills/`; this
file summarizes the generated `inventory/community-lock.json` as of 2026-09-25.
These projects remain owned and licensed by their upstream authors. The editable
desired install set is `inventory/community-skills.json`.

| Skill | Upstream | Installed folder hash | Purpose/status |
|---|---|---|---|
| `autobrowse` | [browserbase/skills](https://github.com/browserbase/skills) | `0567025052d402028858de73fe397c72298d6d49` | Installed and used for browser automation research |
| `deepeval` | [confident-ai/deepeval](https://github.com/confident-ai/deepeval) | `fa2428181c528b8c3440755c04f7421598745d7f` | Installed and used for LLM/agent evaluation |
| `excel-automation` | [claude-office-skills/skills](https://github.com/claude-office-skills/skills) | `6b782ba55a18abcb612a0b1ae06a5b970be57a2e` | Installed for spreadsheet automation |
| `figma-use` | [figma/mcp-server-guide](https://github.com/figma/mcp-server-guide) | `4ba2615050e8340a11b0f43f6eee21ce73ff1c56` | Installed for Figma MCP usage |
| `find-skills` | [vercel-labs/skills](https://github.com/vercel-labs/skills) | `3013fdeb8a11b10b1eb795ec3ae8bfca38f7c26d` | Installed for community skill discovery |
| `typesafe-ai` | [typesafe-ai/skills](https://github.com/typesafe-ai/skills) | `678c375b883794bf4292715a43acbba5c84681aa` | Installed for TypeSafe AI workflows |

## Maintenance

Add or remove entries only in `inventory/community-skills.json`, then run
`make update-community`. The command installs missing entries, refreshes existing
entries from upstream, and removes entries deleted from the desired list.

Run `make capture` afterward to snapshot the installed contents and regenerate
`inventory/community-lock.json`. Community snapshots and the generated lock
should not be manually edited. Use `make install-community` when you instead
want to restore the exact versions pinned in the current Git checkout without
contacting upstream repositories.

Items surfaced by plugins, internal tooling, or generated command adapters are
not listed here; their lifecycle belongs to the corresponding plugin, tool, or
repository-owned command.
