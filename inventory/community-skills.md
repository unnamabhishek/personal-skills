# Community skills

Snapshot of community skills intentionally downloaded through the cross-agent
skills installer. Their current contents are captured under `skills/`; this
file summarizes the generated `inventory/community-lock.json`, originally
captured on 2026-09-25, with `frontend-design` added on 2026-10-05.
These projects remain owned and licensed by their upstream authors. The editable
desired install set is `inventory/community-skills.json`.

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

`create-rfc` was imported from the existing local installation on 2026-11-15
into `skills/create-rfc/`. Its metadata declares author `chalk` and version
`1.0.0`. The instructions were preserved byte-for-byte; only the required
`evals/` scaffold was added. The source installer lockfile had no entry for this
skill, so its upstream repository and license have not been verified. It is
versioned as a local snapshot and is not yet included in automatic community
updates.

Imported `SKILL.md` SHA-256:
`faa3345ce038270a55b95d08fcd5c4288c554bc9869fed0ee0c0466f8f33c1b1`.

## Maintenance

Add or remove entries in `inventory/community-skills.json`, then run
`make update-community`. All entries target Codex, Claude, and Pi uniformly.
The updater fetches into isolated project directories, validates the proposed
snapshot, and updates repository content and the lock directly. It never runs
an upstream installer against the global links.

Run `make verify`, review the diff, then run `make install` and `make check`.
No capture step is needed. Use a normal Git pull and `make install` to use the
repository-pinned contents without contacting upstream. The table above is the
historical capture; the generated lock is authoritative for later updates.

Items surfaced by plugins, internal tooling, or generated command adapters are
not listed here; their lifecycle belongs to the corresponding plugin, tool, or
repository-owned command.
