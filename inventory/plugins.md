# Installed plugins

Snapshot of marketplace-managed Claude plugins on 2026-09-25. Plugin contents
and caches are not vendored; versions and upstream marketplaces are recorded so
the setup can be reproduced without committing third-party code or local state.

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

Update this file after an intentional plugin install, removal, or upgrade. Never
copy `~/.claude/plugins/cache`, plugin data, credentials, or tokens into Git.
