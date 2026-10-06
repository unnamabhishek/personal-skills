# Installed plugins

Inventory of marketplace-managed Claude plugins, initially captured on
2026-09-25. Vercel was added on 2026-10-06. Plugin versions and upstream sources
are recorded here; the owning harness installs and runs each plugin.

## Marketplaces

| Marketplace | Upstream |
|---|---|
| `claude-plugins-official` | [anthropics/claude-plugins-official](https://github.com/anthropics/claude-plugins-official) |
| `superpowers-marketplace` | [obra/superpowers-marketplace](https://github.com/obra/superpowers-marketplace) |
| `cyclomatic-complexity-skill` | [saurabhkumar8112/cyclomatic-complexity-skill](https://github.com/saurabhkumar8112/cyclomatic-complexity-skill) |

## Plugins

| Plugin | Marketplace | Installed version | Commit, when recorded |
|---|---|---|---|
| `agent-sdk-dev` | `claude-plugins-official` | `3b600518a637` | `7458b5e539d2b1d4bff72a303250cab2f4744ef0` |
| `atlassian` | `claude-plugins-official` | `798f8138c976` | `9b52fb18e184edc307ce33f8bf4cdf148dedf1f2` |
| `chrome-devtools-mcp` | `claude-plugins-official` | `1.8.0` | `c2d8009ff75f76bce1ec4cf79c2467b50d81725e` |
| `code-simplifier` | `claude-plugins-official` | `1.0.0` | `d53f6ca4cdb000c671dfdc1c181b021e97c25505` |
| `context7` | `claude-plugins-official` | `3b600518a637` | `7458b5e539d2b1d4bff72a303250cab2f4744ef0` |
| `figma` | `claude-plugins-official` | `2.2.107` | `f046182e32c8160b1254ad12ec8318f9a9aa50b5` |
| `frontend-design` | `claude-plugins-official` | `3b600518a637` | `7458b5e539d2b1d4bff72a303250cab2f4744ef0` |
| `playwright` | `claude-plugins-official` | `3b600518a637` | `7458b5e539d2b1d4bff72a303250cab2f4744ef0` |
| `ralph-loop` | `claude-plugins-official` | `1.0.0` | `78497c524da3762865d47377357c30af5b50d522` |
| `superpowers` | `superpowers-marketplace` | `5.0.4` | Not recorded by installer |
| `cyclomatic-complexity` | `cyclomatic-complexity-skill` | `567886f48506` | `567886f485063c5f5f94503d5712ef75cbcbbd94` |
| `vercel` | `claude-plugins-official` | `0.50.0` | `882e66c2698689324c341b7bb8fd8beb92c27bf6` |

## Vercel installation and dependencies

- Upstream: [vercel/vercel-plugin](https://github.com/vercel/vercel-plugin).
- Harness and scope: Claude Code, user scope; enabled as
  `vercel@claude-plugins-official`.
- Installed snapshot: version `0.50.0`, commit
  `882e66c2698689324c341b7bb8fd8beb92c27bf6`. The official marketplace's
  Vercel entry points to that upstream repository and records this commit.
- Prerequisites documented by the installed plugin: Node.js 18+ and Bun.
- MCP: the plugin declares the HTTP endpoint `https://mcp.vercel.com`;
  authenticate through Vercel OAuth when connecting. Authentication state stays
  local to the harness.

For a new Claude Code installation:

```bash
claude plugin marketplace add anthropics/claude-plugins-official
claude plugin install vercel@claude-plugins-official --scope user
claude plugin enable vercel@claude-plugins-official --scope user
```

Skip marketplace registration if it is already configured. These commands
install the marketplace's current revision; the table records the reviewed
snapshot and does not force the installer to select that version. Compare the
installed version and commit with this inventory after installation, and review
any difference before updating the record.

Vercel ships skills, commands, agents, hooks, and MCP configuration. Its runtime
is managed by the Claude plugin system. `make install` manages the shared skill
links and does not install plugins or enable them in other harnesses.

## Maintenance

After an intentional plugin install, removal, or upgrade:

1. Read the owning harness's installation metadata. For Claude, use
   `~/.claude/plugins/installed_plugins.json` and the relevant entry in
   `~/.claude/plugins/known_marketplaces.json`; verify the upstream source in
   the marketplace manifest and the plugin's own manifest.
2. Update this inventory with the marketplace, installed version, recorded
   commit, harness, scope, and any relevant runtime dependencies. Record plugin
   configuration by explicit non-secret values; keep authentication state local.
3. Run `make verify`, review the Git diff, and commit the inventory update.
   Push the reviewed commit when publishing the workflow change.

Plugin caches, local installation metadata, credentials, tokens, sessions, and
telemetry state stay outside Git. Importing any plugin skills into the shared
catalog is a separate repository change with upstream provenance and license
preservation.
