---
name: total-recall
description: Contextify Total Recall - search your past AI coding sessions for prior decisions, solutions, and discussions. Use whenever a task touches earlier work, even faintly. That includes anything you or the team did, decided, tried, fixed, or discussed before; a feature, bug, error, ticket ID, filename, or term that plausibly already has history; resuming an existing project, branch, or doc; and writing a report, plan, or spec beyond a trivial change. Also on "total recall", "search our history", "what did we decide about", "find where we discussed", "have we hit this before". To wait on what another session is doing right now, use the live-recall skill instead. https://contextify.sh
---

# Contextify Total Recall

Search your conversation history to find past decisions, solutions, and discussions.

## IMPORTANT: Command Format

**The CLI command is `contextify` (one word, no hyphen).**

- Correct: `contextify search "my query"`
- Correct: `contextify status --json`
- **WRONG:** `contextify query search` (no `query` subcommand)

The legacy name `contextify-query` still works (backwards-compatible symlink) but `contextify` is the canonical command.

Always use the exact commands shown in this skill file. Do not improvise command formats.

## Output Format

Every response ends with a `skill:<hash> cli:<version>` footer (e.g., `skill:d06c6623 cli:1.8.0`). Both values come from the `contextify status` call the canonical loop already makes -- there is no separate fingerprint command to run:

- `contextify status` prints them on its first lines, `cli_version:` and `skill_hash:`.
- `contextify status --json` carries them as `.data.cliVersion` and `.data.skill.sha256Prefix`.

The CLI resolves the installed SKILL.md across Claude-only, Codex-only, and dual installs. When no installed copy is found, `skill_hash` is absent (and `.data.skill` is `null`); that is not an error. Write `skill:unknown` in the footer and continue.

## Team-aware search (shared history)

On Contextify Cloud, `contextify search` can include a teammate's history for a cloud-synced
project that is in scope. It is per-user, and a project must be in scope for it to engage:

- Activation: a team-inclusive search runs when cloud is configured and enabled, a cloud-synced
  project is in scope, and the user did not pass `--mine`. Put a project in scope with
  `--project .` (the current repo) or `--project <name>`. A bare `contextify search "query"` with
  no project stays local-only and does not include team history. The server decides visibility;
  the client sends the request and merges what comes back. With no team context the output is
  byte-identical to a local-only search (silent, no cloud round-trip).
- Up-front signal on stderr (never stdout, so `--json` stays clean):
  `Including shared team history for <project>: N teammates`.
- Per-result provenance: each result is labeled `own` or `teammate:<display-name>` in human
  output, and in `--json` carries `provenance: {scope: "own" | "team", user_name, label}`.
  Only the display name is ever shown, never an email address. The team `--json` is a
  deliberate superset of the local-only shape: snake_case `entry_id`, the `provenance` object,
  and a `merge_score` (a normalized cross-source ordering key in [0,1], not a raw relevance
  score). It is byte-identical across the macOS and Linux CLIs.
- `--mine` searches the user's own context only (opt out of team history).
- Sharing is per-user and off by default: a teammate's entries appear only if that teammate
  shared the project. A user shares their own entries with `contextify cloud share <project>`
  (and `--off` to stop); sharing also enables cloud sync for that project. You only ever
  expose your own entries, and no one else's switch affects yours.
- Scope a project to include team history with `--project .` or `--project <name>` on macOS, or
  `--project-id <id>` on the Linux CLI. On macOS, `--project .` also expands across sibling
  worktrees of the repo, so one search covers the whole worktree group.

Treat team results like local results for analysis, and cite provenance when it matters
(for example, "a teammate worked through this").

## Preconditions

This skill requires the Contextify app and CLI.
It works with Claude Code and Codex CLI.

1) Check CLI availability:

```bash
command -v contextify
```

2) If `contextify` is missing:

**Error response:**
> Contextify CLI not found.
>
> **DMG users:** Open Contextify -> Settings -> CLI -> "Install/Repair CLI"
>
> **App Store users:** Run `brew install PeterPym/contextify/contextify-query` (installs as `contextify`)
>
> For help: https://contextify.sh/help

## Data model

Contextify organizes conversations into three levels:

- **Project:** A codebase or working directory (e.g., `~/code/my-app`). Maps 1:1 with a git repo or folder.
- **Transcript:** A single conversation session within a project. Each time you start a new Claude Code or Codex session, a new transcript is created.
- **Entry:** One message within a transcript. Each user prompt, assistant response, or system message is an entry with a `kind` (user/assistant/system), `content`, and `timestamp`.

Search results return entries. Use `transcriptId` to see the full conversation, `projectId` to scope by codebase.

## FTS5 search behavior

The Contextify search backend uses FTS5 with **porter stemming**. The porter algorithm automatically matches morphological variants of English words.

- `deploy` matches "deploy", "deploys", "deployed", "deploying", "deployment", "deployments"
- `run` matches "run", "running", "runs", "runner" (but NOT irregular forms like "ran")
- Searches are case-insensitive
- The prefix operator `*` matches token prefixes: `run*` matches any token starting with "run"
- Quoted phrases match exact sequences with stemming: `"memory leak"` requires both stems adjacent in order
- **Quoted phrases still apply stemming** to each word within the phrase, but enforce adjacency

**Stemming limitations:** The query builder quotes tokens with special characters (dots, colons) to enforce exact matching for those tokens. Irregular verb forms (e.g., "ran" from "run") are NOT matched by stemming -- use explicit OR for those.

**Tokenization and special characters:** Hyphens, underscores, and most punctuation act as token separators. For example, `CT-97` is tokenized as two separate tokens `CT` and `97`. To match hyphenated or snake_case identifiers, search for `CT AND 97` or try the quoted form `"CT 97"`. File paths and punctuation-heavy identifiers may need simplified forms.

## Query construction

**Search here is lexical FTS5, not semantic -- pass entities, not sentences.** The engine matches tokens, not meaning, so a question-shaped query ("what uses X", "how did we fix Y", "is Z used for anything") collapses to near-zero results. Do not hand it the user's sentence: extract the 2-3 most distinctive nouns and identifiers and search those. Quote or drop dotted, hyphenated, and special-character tokens (`"com.banagale.colima"`, `"ct 389"`) so FTS5's token separators do not shred them. The entities-first rule below is what makes this tool return anything at all, not a style preference.

Before searching, analyze the user's request and build an effective query.

### Priority rule: entities first

Preserve rare names and identifiers exactly. Only expand common verbs and concepts.

- **Proper nouns, people, companies, products**: use as-is or in quoted phrases (`"Perch Innovations"`, `"Fulton House"`)
- **Task IDs, version numbers**: quote them (`"ct 389"`, `"v1.5.0"`)
- **Hyphenated project names**: quote without hyphens (`"contextify cloud"`, `"cli ai setup"`)
- **Common verbs**: porter stemming handles regular forms automatically; only add explicit OR for irregular forms (`run OR ran`)

Start your search with the 2-3 most distinctive terms from the question. If the question mentions a specific name, number, or identifier, that should be your primary search term, not a generic concept.

### Step 1: Classify intent

Determine the query type to set your strategy and starting `--days` window:

| Intent | Signals | Time window | Strategy |
|--------|---------|-------------|----------|
| **Counting** | "how many", "count", "every time", "frequency" | `--days 365` | Use `--count-only`. Add `--term-counts` for OR queries. |
| **Lookup** | "what did we decide", "find the discussion", "when did we" | `--days 365` | Balanced. Use quoted phrases for precision. Default `--limit 10`. |
| **Exploratory** | "what have we talked about", "find anything about" | `--days 365` | Start broad, refine iteratively. Use `--limit 20`. |
| **Negative proof** | "have we ever", "did we discuss", "was there any" | `--days 365` | Broad scope. Run 2-3 materially different query variations before declaring absence. |
| **Debugging** | "when did this break", "what changed", "recent error" | `--days 30` | Narrow, recent. Use `--project .` for current repo focus. |
| **Time-scoped** | "last N hours", "today", "yesterday", "this morning", "this week", "last week", "past hour" | See below | Detect the time reference and use `--hours` or `--days` accordingly. |

**Time-scoped intent:** When the user's request includes an explicit time reference, override the default window:

| User phrasing | Flag to use |
|---------------|-------------|
| "in the last N hours", "past N hours" | `--hours N` |
| "today", "this morning", "this afternoon" | `--hours 24` |
| "yesterday" | `--days 2` |
| "this week", "past few days" | `--days 7` |
| "last week" | `--days 14` |
| "last month", "past few weeks" | `--days 30` |

Use `--hours` for sub-day precision (e.g., "last 6 hours") and `--days` for multi-day windows. Do not default to `--days 365` when the user specifies a narrower time frame.

**Counting note:** Counts refer to matched entries (messages), not individual word occurrences within those entries. Use `--count-only` to get `totalCount` without fetching result bodies. For OR queries, add `--term-counts` to get per-term breakdowns. Apply `--days` and `--project` filters as needed.

### Step 1.5: Check for special characters

Before building the query, scan each search term for characters that FTS5 treats as token separators. The CLI auto-handles common cases (F-02), but verify your query terms are clean:

| Character | Example | Rewrite to |
|-----------|---------|------------|
| Hyphen `-` | `cli-ai-setup` | `"cli ai setup"` (quoted phrase without hyphens) |
| Hyphen `-` in task ID | `ct-361`, `bl-42` | `"ct 361"` (quoted phrase) |
| Underscore `_` | `UNREAD_COUNT` | `"UNREAD COUNT"` (quoted phrase without underscores) |
| Dot `.` | `v1.5.0` | `"v1.5.0"` (quote the whole term) |

**When to apply:** Always scan your query terms before Step 2. If any term contains hyphens, underscores, or dots, rewrite it using the table above. Note the reformulation in your response so the user knows what was searched.

**The CLI now auto-rewrites bare hyphenated tokens** (e.g., `review-loop` becomes `"review loop"`), but this only works for simple queries without FTS5 operators. When you construct complex queries with OR/AND, you must handle special characters yourself.

### Step 2: Expand query terms

Porter stemming automatically matches regular inflections: `deploy` finds "deployed", "deploying", "deployment". You do NOT need explicit OR for regular verb/noun forms.

**Still expand with OR for:**
- **Irregular verbs:** `run OR ran`, `break OR broke OR broken`
- **Synonyms and related terms:** `error OR failure OR bug`, `hat OR cap OR headwear`
- **Alternative phrasings:** `"pricing model" OR "pricing plan" OR "subscription"`, `rename OR rebrand OR retitle`

**Use prefix `*` when:**
- The stem is short or ambiguous: `config*` catches "config", "configure", "configuration"
- You want broad recall: `patcher*` catches "patcher", "patching", "patchers"

**Build multi-concept queries** by combining expanded terms with AND:
```
(deploy OR release) AND (fail OR error OR broke)
```

**Always try 2-3 query formulations** for non-trivial searches. A single query rarely covers all relevant phrasing. Vary your terms, try alternative angles, and broaden before concluding no results exist.

### Step 3: Consider synonyms and related terms

For conceptual searches (not word-counting), add synonyms:
```
"memory leak" OR "out of memory" OR OOM OR "memory pressure"
```

Do NOT add synonyms for literal word searches ("how many times did I say X").

### Step 4: Adjust parameters to intent

- **Counting queries:** Use `--count-only` (and `--term-counts` for OR queries). No `--limit` or pagination needed.
- **Lookup queries:** `--limit 10` is fine for finding an anchor.
- **Exploratory queries:** `--limit 20`, then refine.

**Quick recipe:** Classify intent, pick 2-3 distinctive terms + OR synonyms (stemming handles inflections, you handle synonyms), choose limit (or `--count-only`), search, try 2-3 query variations, paginate if `hasMore`, answer with citations.

## Canonical loop

1) Confirm database availability:

```bash
contextify status --json
```

Returns:
```json
{
  "data": {
    "cliVersion": "1.8.0",
    "skill": {
      "path": "/Users/.../.claude/skills/total-recall/SKILL.md",
      "sha256Prefix": "d06c6623"
    },
    "databasePath": "/Users/.../contextify.db",
    "entryCount": 315465,
    "newestEntryTimestamp": 1769380895,
    "projectCount": 46,
    "transcriptCount": 3285,
    "ftsEnabled": true,
    "summariesEnabled": true
  },
  "schemaVersion": 1,
  "type": "status"
}
```

`cliVersion` and `skill.sha256Prefix` are the two values your response footer needs; `skill` is `null` when no installed SKILL.md was found. Real output may include additional fields (e.g., `appSchemaVersion`, `scopeLag`). Ignore unknown keys.

If database not found, respond:
> Contextify database not found.
>
> Please open Contextify once to initialize the database.
>
> Download: https://contextify.sh/download

**Liveness check (detect a stopped/stale client, then funnel):** Before searching, read the ingest-liveness verdict, not the raw conversation timestamp. Plain `contextify status` prints it on the `liveness:` line, so no parser is needed:

```bash
contextify status
```

The verdict is one of `live`, `stale`, or `stopped`, derived from when entries were last *ingested* (not when conversations were authored), so it catches a stalled ingester even when the conversations themselves are old. Act on it:

- **`live`** - the index is current. Search normally.
- **`stale`** - the app is running but ingestion is catching up; recent sessions may be missing. Warn the user, then proceed and frame recent-window results as potentially incomplete:
  > **Note:** Contextify is catching up on indexing; very recent conversations may not appear yet.
- **`stopped`** - the Contextify app is not running, so the index is frozen and nothing new is being indexed. Returning results as if live would be wrong. Walk the funnel before trusting results (the `liveness_funnel:` line carries the reason and the ready-to-run command; under `--json` these are `.data.livenessMessage` and `.data.livenessRemediation`):
  1. **macOS, app installed:** open it with `open -a Contextify`, then re-run the status check.
  2. **App not installed:** point the user to install: https://contextify.sh/download
  3. **Fallback (or Linux):** run `contextify doctor` for the full diagnosis. On Linux the index depends on the local ingestion service rather than an app.

Do not gate liveness on `newestEntryTimestamp` (conversation authorship time): it cannot tell a stalled ingester from a genuinely quiet period. Use the `liveness` verdict above.

2) Construct query and search:

Build your query following the "Query construction" section above, then search:

```bash
contextify search "<expanded-query>" --days 365 --limit <N> --snippet-tokens 100
```

For repo-scoped debugging, add `--project .` and use `--days 30` instead.

When the request relates to specific code, subsystems, or files you can identify from your project knowledge, pass those files as anchors to boost results from conversations near commits touching those files:

```bash
contextify search "<expanded-query>" --days 365 --limit <N> --snippet-tokens 100 --anchor-files "<file1>,<file2>"
```

Determine the relevant files from your understanding of the codebase, not from the user's query text. For example, if the user asks "what did we decide about the database migration?", you know that relates to `DatabaseSchema.swift`, so pass `--anchor-files DatabaseSchema.swift`. If the user asks about the startup flow, you know that relates to `StartupCoordinator.swift`.

For queries where you cannot identify specific relevant files but the query contains literal filenames or symbols, fall back to `--anchor-git` which extracts cues from the query text automatically:

```bash
contextify search "<expanded-query>" --days 365 --limit <N> --snippet-tokens 100 --anchor-git
```

Git anchoring is additive, not exclusive:
- if the CLI reports it found git anchors, use that ranking signal
- if it reports no strong commit signal, continue with normal broad search
- do not stop exploring just because the git path was attempted

Set `--limit` based on intent: 10 for lookup, 20 for exploratory. For counting, use `--count-only --json` (counting requires JSON for structured `totalCount`).

**Search query syntax (FTS5):** Use `OR`, `AND`, `NOT` operators, quoted phrases for exact sequences, and `*` for prefix matching. Use parentheses when mixing AND/OR to control grouping; do not rely on default operator precedence.

**Text output format:** The default (non-JSON) output is designed to be read directly:

```
847 results across my-project, other-project
Showing 10 of 847

1. [assistant] my-project · Mar 29, 2026 14:06  entry:e897a104  3.2KB
   The database schema was migrated in phase 3 to support multi-device sync… [truncated]

2. [user] my-project · Mar 28, 2026 09:15  entry:5f981600  412B
   What did we decide about the migration strategy?

3. [user] my-project · Mar 28, 2026 09:12  entry:queue-be49c1d2f0a37b58  96B
   also check whether the old device rows get cleaned up

Drill down:
  contextify context <entry-id> --before 5 --after 15    # surrounding conversation
  contextify entry <entry-id>                             # full entry text
  Add --offset 10 to see the next page
```

Each result shows: numbered position, entry kind, project name, human-readable date, the entry ID handle, the entry's full content size, and the snippet. Read the last three together:

- **Entry ID handle.** A UUID entry shows its first 8 characters; any other id (a queued message's `queue-<hex>`, for example) prints whole. Whatever is printed is what `context` and `entry` accept -- copy it verbatim, do not shorten it.
- **Size.** The entry's full content size (`412B`, `3.2KB`), omitted when the row carried no content. Weigh the snippet against it: a 100-token snippet is most of a 400-byte entry and a sliver of a 10KB one.
- **`[truncated]`.** The snippet was cut. Its absence means you are reading the whole entry content, so no drill-down is needed for completeness.

Advisories (a database summary line, and one worktree-scope line when a worktree group is in scope) go to stderr, never into these results. The summary line shows total count and projects; the drill-down hints show how to fetch more detail.

Example -- user asks "how many times have I mentioned deploying":
```bash
contextify search "deploy" --project . --days 365 --count-only --term-counts --json
```

Porter stemming matches all regular forms automatically. Use `--json` here because counting queries need the structured `totalCount` and `termCounts` fields.

Example -- user asks "what did we decide about the database schema":
```bash
contextify search "\"database schema\" OR \"schema migration\" OR \"schema change\"" --project . --days 90 --limit 10
```

Example -- user asks "what did we discuss in the last 6 hours about testing":
```bash
contextify search "test OR testing OR \"test suite\"" --project . --hours 6 --limit 10
```

Returns:
```json
{
  "data": [
    {
      "id": "e897a104-...",
      "contentSnippet": "...matched text with context...",
      "contentTruncated": true,
      "kind": "assistant",
      "score": -12.34,
      "timestamp": 1769380895,
      "projectName": "my-project",
      "projectId": "AB12CD34-...",
      "transcriptId": "5F9816DE-...",
      "provider": "claude.code"
    }
  ],
  "metadata": {
    "returned": 10,
    "limit": 10,
    "offset": 0,
    "hasMore": true,
    "totalCount": 847,
    "databaseSummary": {
      "entryCount": 586093,
      "projectCount": 46,
      "deviceCount": 2
    }
  },
  "schemaVersion": 1,
  "type": "search"
}
```

**Important:** `data` is a flat array of results. Each result's `id` is the handle you pass to the `context` and `entry` commands. Ids are usually UUIDs; a few entry kinds (queued user messages) carry a synthetic `queue-<hex>` id instead. Both full ids and 8+ character prefixes are accepted (the CLI resolves prefixes like git resolves short SHAs). If a prefix is ambiguous (matches multiple entries), the CLI returns an `entryAmbiguousId` error with candidates -- pass more of the id.

`projectId` is an opaque string (format varies). `score` is an internal ranking value; treat it as opaque. Results are already returned in best-first order; do not re-sort. If `contentTruncated` is `true`, always fetch full content via `context` (preferred) or `entry`.

**Metadata fields:** `returned`, `limit`, `offset`, `hasMore`, and `totalCount` are always present. Other fields:
- `databaseSummary`: always present, contains `entryCount`, `projectCount`, `deviceCount` for the full database (not filtered by search scope)
- `termCounts`: per-term match counts (when `--term-counts` used with an OR query)
- `worktreeExpansion`: worktree group details (when worktree expansion is active, see "Worktree expansion" below)
- `sourceCounts`: per-project result counts (when worktreeExpansion is present)

**Count-only example** (for counting queries):
```bash
contextify search "deploy OR deploys OR deployed OR deploying OR deployment" --project . --days 365 --count-only --term-counts --json
```

Returns:
```json
{
  "data": [],
  "metadata": {
    "totalCount": 847,
    "termCounts": {
      "deploy": 312,
      "deployed": 201,
      "deploying": 98,
      "deployment": 187,
      "deploys": 49
    }
  },
  "schemaVersion": 1,
  "type": "search"
}
```

With `--count-only`, `data` is always an empty array. Only `totalCount` (and optionally `termCounts`) appear in metadata. No pagination is needed.

If `--project .` returns a `dbProjectNotFound` error, retry without `--project` (omit it entirely) to search all projects. If you need a specific project, run `contextify projects --json` which returns a `data` array of objects with `name` and `rootPath` fields, then pass `--project <name>`.

Anchor selection guidance:

- Prefer older transcripts unless the user asked about the current chat session.
- **The CLI already down-ranks the current session; do not do it by hand.** It resolves the running session from `CONTEXTIFY_CLAUDE_SESSION_ID`, `CLAUDE_SESSION_ID`, or `CODEX_THREAD_ID` (first one set wins) and pushes that session's entries below other matches on every search by default. Do not filter, skip, or re-rank self-hits yourself, and do not pass a session id as a query term.
- Override only when the question calls for it. The three flags conflict; pass at most one:

| Flag | Effect | Use when |
|------|--------|----------|
| `--include-this-session` | This session's entries rank normally, no down-rank | The user asks about something said earlier in this very conversation alongside history |
| `--only-this-session` | Returns this session's entries and nothing else | "What did I just say", "earlier in this chat" |
| `--exclude-this-session` | Drops this session's entries entirely, sub-agents included | The current session is echoing the query terms and drowning out real history |

- `--only-this-session` and `--exclude-this-session` error with `sessionIdUnavailable` when none of those environment variables is set. The default down-rank and `--include-this-session` never fail; they just have nothing to act on.

3) Decide whether to fetch context or use the snippet:

**Use the snippet directly** if it already contains the specific answer: a name, number, date, decision, or quote. At 100 snippet tokens (the current default, which the commands above also pass explicitly so older CLI installs match), snippets often contain enough detail. A snippet with no `[truncated]` marker is the entry's whole content; there is nothing more to fetch.

**Fetch context** when: the snippet is truncated and you need the full text, the answer depends on surrounding discussion or rationale, or pronouns/references need resolution.

```bash
contextify context "<entry-id>" --before 5 --after 15
```

The text output shows the surrounding conversation in chronological order, with a human-readable date and an entry ID on every line:

```
Context for entry be5fc567 (6 entries):

... (more entries before)

    [7/26/26, 2:48:34 PM] assistant (047b2677-9bc0-4b0e-aa7d-de85dce7c07b)
    CLI Release rebuild also succeeded. Doing the smoke sequence now.

    [7/26/26, 2:49:22 PM] user (queue-545c2fcc7fbd1899)
    window is showing, i can switch between projects and worktrees okay

>>> [7/26/26, 2:49:46 PM] assistant (be5fc567-b52d-4f81-b120-17ddadbad7b4)
>>> **1.7.7 build 42 is up with a window, and you're switching projects fine.**
>>> ...

    [7/26/26, 2:49:53 PM] assistant (ffc056ca-57cf-4238-a419-9c3db1a0a1ee)
    `rm` is aliased to `trash` here, which errored on a non-existent path.

... (more entries after)
(showing 6 of 356 entries in transcript)
```

- `>>>` marks the anchor entry you asked for; indented lines are its neighbors.
- The id in parentheses on each line is a full entry id, usable as the next `context` or `entry` argument. Cite the first 8 characters of a UUID in your Evidence section.
- `... (more entries before)` / `... (more entries after)` mean the window is clipped, not that the conversation ends there.
- `(showing N of M entries in transcript)` tells you how much of the conversation you have not seen.
- A trailing `...` under an entry means that entry's own content was cut for display; `contextify entry <id>` gets it whole.

Use the entry ID handle exactly as search printed it. For structured access, add `--json`.

4) If a snippet is too short and you need the full entry:

```bash
contextify entry "<entry-id>"
```

Returns the full untruncated entry text. Use the entry ID handle from search results.

5) Validate results before answering:

Before formatting your response, check:

- **Total count:** The text output header shows "N results across projects" and "Showing X of Y". If more exist, paginate with `--offset`:
  ```bash
  contextify search "<expanded-query>" --project . --limit 20 --offset 20
  ```
- **Result volume sanity check:** If a counting query returns fewer results than expected, re-examine your query. Did you miss an irregular form (e.g., "ran" for "run")? A synonym? Porter stemming handles regular inflections but not irregular verbs or synonyms.
- **For counting queries:** Use `--count-only --json` and report `totalCount` from metadata. List which search terms were used so the user can judge completeness.

If results seem incomplete, run additional searches with expanded terms before answering.

6) Format response:

Use the template matching the query type. Adapt the structure to the number of results, but keep the header, citation format, and summary sections.

### Lookup / exploratory template

```
> **Contextify Total Recall**
> _Searched <totalCount> entries across <project(s)> | <time range, e.g. "last 90 days" or "all time">_

[1-2 sentence summary: what was found, when, and the bottom line.]

> "[Quoted excerpt from the most relevant result. Keep it concise but include the key fact, decision, or detail.]"
>
> -- <project name>, <date in "Mon DD, YYYY" format> `entry:<first-8-chars-of-uuid>`

> "[Second excerpt if needed for a different facet or time period.]"
>
> -- <project name>, <date> `entry:<first-8-chars-of-uuid>`

**Summary:** [What was decided or what the current status is, synthesized from the evidence above. Distinguish "discussed and planned" from "implemented and merged" when relevant. If the answer is uncertain or incomplete, say so.]

## Evidence

- `entry:<first-8-of-uuid>` <project>, <date>: "<exact quoted span from the entry content>"
- `entry:<first-8-of-uuid>` <project>, <date>: "<exact quoted span from the entry content>"

`skill:<hash> cli:<version>`
```

### Counting template

```
> **Contextify Total Recall**
> _Searched <scope> | <time range>_

**<totalCount>** entries match across <project(s)>.

| Term | Matches |
|------|---------|
| deploy | 312 |
| deployed | 201 |
| ... | ... |

**Search terms:** `<the OR-expanded query as sent to the CLI>`

## Evidence

- `entry:<first-8-of-uuid>` <project>, <date>: "<exact quoted span from the entry content>"

`skill:<hash> cli:<version>`
```

### Negative result template

After completing the zero-result protocol (section below), if still no results:

```
> **Contextify Total Recall**
> _No results found._

Searched <N> entries across <scope> over <time range>.

**Queries tried:**
1. `<first query>`
2. `<second query>`
3. `<broadened query>`

[Brief note on what this means, e.g. "This topic does not appear in your indexed conversation history."]

`skill:<hash> cli:<version>`
```

### Formatting rules

- **Header is mandatory.** Every response starts with the `Contextify Total Recall` header line and search scope line.
- **Quote, don't paraphrase.** Use `> "..."` blockquotes for source excerpts. Trim for brevity but preserve the key fact.
- **Cite every excerpt.** Each blockquote gets a `-- project, date entry:<uuid-prefix>` attribution line.
- **One summary, at the end.** Synthesize across all cited results. Do not repeat what the quotes already say.
- **Timestamps as dates.** Convert Unix timestamps to "Mon DD, YYYY" (or "Mon DD, YYYY HH:MM" when time matters). Never show raw Unix timestamps to the user.
- **Multiple results.** Show 2-4 quoted excerpts for the most relevant hits. For exploratory queries with many results, briefly list additional hits by date and project after the key quotes.
- **Evidence section is mandatory** (except for negative results). Every response that found results must end with a `## Evidence` section. This section helps both humans verify the answer's sources and automated tooling validate search accuracy. Rules:
  - List 1-5 entries that directly support the answer
  - Each line: `- \`entry:<first-8-chars-of-uuid>\` <project>, <date>: "<exact quoted span>"`
  - The entry ID must be the first 8 characters of the entry UUID from search/context results (for a non-UUID id such as `queue-<hex>`, cite it whole)
  - The quoted span must be an EXACT substring of the entry's content (copy-paste, not paraphrased)
  - The quoted span should be the most relevant 1-2 sentences from the entry
  - For negative results (no matches found), omit the Evidence section

**Response fidelity rules:**

- **Quote distinctive terms verbatim.** When results contain technical identifiers (env vars like `SENTRY_ENVIRONMENT`, config values, error codes), exact job titles ("Quality Engineering Lead"), product names, or distinctive phrasing, reproduce them exactly from the source material rather than paraphrasing.
- **Name every individual mentioned.** When a question asks about decisions, stakeholders, or participants, name ALL individuals found in relevant results with their specific roles or requests, not just the first or most prominent one.
- **Verify implementation status.** When asked whether work was done or implemented, search for merge/commit evidence (commit hashes, PR numbers, "merged to main"), not just discussion. Clearly distinguish between "discussed and planned" vs "implemented and merged." If you find only discussion without merge evidence, say so.
- **Include technical details.** When results contain specific values (version numbers, config settings, measurements, URLs), include them in your response. These details are often what the user actually needs.
- **Fetch context for key results.** When a search snippet seems relevant but is truncated, always use `contextify context` to get the full surrounding conversation. Important details (names, status, outcomes) are often in adjacent entries, not the snippet itself.
- **Use source language.** When the source material uses distinctive or colorful terms (e.g., "bootleg hats" instead of "novelty hats"), use the source's wording in your response. This preserves the user's original framing.

## Exploration playbook

Search finds the conversation; exploring it finds the answer. Once a hit looks like the right conversation, stop reformulating queries and work inside that conversation.

**Follow up inside one transcript.** Take `transcriptId` from the hit's `--json`, then either narrow the search to it or walk it:

```bash
contextify search "<narrower-terms>" --transcript-id "<transcript-id>" --days 365 --limit 10
contextify context "<entry-id>" --before 20 --after 40
```

`--transcript-id` scopes the search to that single conversation, so ordinary words that were useless across 400,000 entries become precise inside one. A wide `context` window walks the conversation directly when you cannot name a term to search for.

**Size the window to the question.** The defaults (`--before 10 --after 20`) suit neither extreme:

| Question shape | Window | Why |
|---|---|---|
| "what happened next", "where did we leave off", "did it work" | `--before 2 --after 15` | The outcome is downstream of the anchor; the setup adds nothing. |
| "why did we decide", "what was the reasoning", "who asked for this" | `--before 15 --after 3` | The rationale and the request precede the decision. |
| "what was this conversation about" | `--before 20 --after 40` | Both directions in one call, instead of three narrow ones. |

`--max-window` caps `--before` + `--after` (default 200, hard max 2000), so a wide window is one call rather than a paging loop.

**Hop to a better anchor.** Every `context` line carries its own entry id, and the footer reports `(showing N of M entries in transcript)`. When a neighbor sits closer to the answer than the entry you searched into, re-center on that id and widen instead of paging outward from the original:

```bash
contextify context "<better-neighbor-id>" --before 5 --after 30
```

Two or three hops through one transcript usually beat two or three more searches. `... (more entries before)` and `... (more entries after)` mean the window is clipped: widen or hop, and never conclude "that is all there was" from a clipped window.

## NEVER pipe CLI output through external tools

**CRITICAL:** Do not pipe `contextify` output through `python3`, `jq`, `awk`, `sed`, `grep`, or any other tool. This is the single most common cause of errors shown to users. The text output is designed to be read directly. If you need structured data for counting, use `--json` and read the JSON directly from the Bash output. You are capable of reading JSON natively without external parsers.

**Never use `2>&1` with contextify.** The CLI writes informational messages to stderr. Using `2>&1` merges these into stdout and corrupts the output.

**When `--json` is used:** Successful responses return `{"data": ..., "schemaVersion": 1, "type": "..."}`. Errors return `{"type": "error", "code": "...", "message": "..."}`. Read the JSON directly.

## Error handling

Error responses have `"type": "error"` and a `code` field:
```json
{
  "code": "dbNotFound",
  "details": null,
  "message": "Database not found at expected location",
  "type": "error"
}
```

`details` may be `null` or an object with additional context (e.g., `details.suggestions` for `dbProjectNotFound`).

Branch on `code`:

| `code` | Response |
|-------|----------|
| `dbNotFound` | "Contextify database not found. Open Contextify to initialize. https://contextify.sh/download" If the user has a custom database location (Dropbox, iCloud Drive), use `--db-path <path>` or `--db-dir <dir>`. |
| `dbProjectNotFound` | Check `details.suggestions` for fuzzy name matches (typo correction). Offer alternatives: "Did you mean: X?" |
| `featureUnavailable` | Explain limitation clearly, do not imply workarounds |
| `entryNotFound` | Re-search for a new anchor |
| `cliNotFound` | "Contextify CLI not found. See https://contextify.sh/help for installation." |

## Zero-result protocol (mandatory)

This protocol is **mandatory** before declaring "not found." Skipping steps is a skill violation.

When search returns 0 results, follow this escalation path in order. Stop as soon as you get results:

**Step 1: Widen the time window.**
- If `--days` was < 90, retry with `--days 90`
- If `--days` was < 365, retry with `--days 365`
- If already at 365 or no `--days` was set, proceed to Step 2

**Step 2: Broaden query terms.**
- Simplify: reduce to the 1-2 most distinctive terms (porter stemming already covers regular inflections)
- Add irregular verb forms if applicable: `run OR ran`
- Check for special characters (Step 1.5) that may need quoting

**Step 3: Broaden project scope.**
- If using `--project .`, retry without `--project` (search all projects)
- Skip this step for clearly repo-scoped debugging queries

**Step 4: Try alternative terms.**
- Use synonyms or related phrasings
- For hyphenated identifiers, try both the quoted phrase form and the individual tokens

**Step 5: Only now declare "not found."**
Report what you searched: "Searched [N] days across [scope] with queries: [list]. No results found."

### Partial or suspicious results

If results are returned but may be incomplete:
1. **Check `totalCount` and `hasMore`:** `totalCount` tells you the full count. If you need more result bodies, raise `--limit` or paginate with `--offset`.
2. **Check irregular forms and synonyms:** Porter stemming covers regular inflections but not irregular verbs ("ran", "broke") or synonyms. Add those manually if relevant.
3. **Widen time range:** Results clustered in recent days may indicate older matches outside `--days` window.

For counting queries, use `--count-only` to get the authoritative `totalCount`. If counts seem low, check for irregular verb forms or synonyms that stemming does not cover.

## Advanced flags

These flags provide fine-grained control over search and output behavior.

### Counting and aggregation

| Flag | Subcommand | Description |
|------|-----------|-------------|
| `--count-only` | search | Returns only `totalCount` in metadata with an empty `data` array. No result bodies fetched. Use for counting queries instead of paginating. |
| `--term-counts` | search | Adds per-term match counts (`termCounts` object) for OR queries. Opt-in. Silently omitted if the query is not an OR query or has more than 10 unique terms. Works with or without `--count-only`. |

### Filtering

| Flag | Subcommand | Description |
|------|-----------|-------------|
| `--kinds <csv>` | search, context | Filter by entry kind: `user`, `assistant`, `summary`, `system`. Comma-separated. Example: `--kinds user,assistant` |
| `--exclude-tags <csv>` | search | Exclude transcripts that have any of the specified tags. Comma-separated tag names. Example: `--exclude-tags archived,noise` |
| `--since <ts\|iso>` | global | Time range start (inclusive). Accepts Unix timestamp, ISO 8601, or `YYYY-MM-DD`. Cannot combine with `--days`. |
| `--until <ts\|iso>` | global | Time range end (inclusive). Same formats as `--since`. Cannot combine with `--days`. `--since` must be <= `--until`. |
| `--include-hidden` | global | Include non-timeline entries (system messages, hidden entries). By default only `display_in_timeline=1` entries are returned. |
| `--transcript-id <id>` | global | Scope queries to a specific transcript by ID. Narrows search/activity results to a single conversation. |

### Content control

| Flag | Subcommand | Description |
|------|-----------|-------------|
| `--full-content` | activity, entry, context | Disable the default 2KB content truncation. Has no effect on search (search returns snippets). |
| `--no-content` | activity, entry, context | Returns `null` for content (metadata only). No effect on search. |
| `--snippet-tokens <n>` | search | Control search snippet length in tokens. Default 100. Positive values above the SQLite engine limit warn on stderr and clamp while still returning results. Longer snippets reduce the need to call `context` for each hit. |

### Context window

| Flag | Subcommand | Description |
|------|-----------|-------------|
| `--before <n>` | context | Entries before anchor (default 10). |
| `--after <n>` | context | Entries after anchor (default 20). |
| `--max-window <n>` | context | Cap `--before` + `--after` total. Default 200, hard max 2000. Errors if exceeded. |

### Scope and database

| Flag | Subcommand | Description |
|------|-----------|-------------|
| `--project-id <id>` | global | Scope queries to a project by UUID. Bypasses worktree expansion entirely. Use when you have a known project ID. |
| `--db-path <path>` | global | Full path to `contextify.db`. Use when the database is in a custom location (Dropbox, iCloud Drive). |
| `--db-dir <dir>` | global | Directory containing `contextify.db`. Appends the filename automatically. |

### Worktree scope

| Flag | Subcommand | Description |
|------|-----------|-------------|
| `--this-worktree` | search, activity | Suppress worktree group expansion. Search only the current worktree's project. |
| `--exclude <csv>` | search, activity | Exclude specific worktrees from expansion by display name or directory name. Comma-separated. |
| `--verbose-scope` | search, activity | List every searched, unindexed, and excluded worktree by name on stderr instead of the one-line summary. |

## Worktree expansion

When `--project .` is used inside a git worktree, Contextify auto-detects sibling worktrees and expands the search across all of them. This means a search in one worktree also returns results from conversations in sibling worktrees of the same repository.

**How it works:**
1. Contextify runs `git worktree list` to discover sibling worktrees
2. Each worktree is looked up in the database by path
3. The search runs across all matched project IDs
4. Results include a `worktreeExpansion` metadata object explaining what happened

**Stderr advisory.** When a group is detected, the CLI writes one line to stderr and nothing to stdout:

```
Worktree group: 13 searched, 3 unindexed (--this-worktree to narrow; contextify doctor for detail)
```

`, N excluded` is added when `--exclude` dropped worktrees. This is scope information, not a warning, and needs no action; it is normal for a fleet repo to carry unindexed siblings. Add `--verbose-scope` to list every worktree by name, or run `contextify doctor` for the full diagnosis. With `--this-worktree` the line reads `Worktree group detected; searching current only (--this-worktree)`.

**Example metadata with worktree expansion:**
```json
{
  "metadata": {
    "returned": 10,
    "limit": 10,
    "offset": 0,
    "hasMore": true,
    "totalCount": 234,
    "worktreeExpansion": {
      "enabled": true,
      "worktrees": ["main", "wb1", "wb2"],
      "excluded": [],
      "unresolved": []
    },
    "sourceCounts": {
      "AB12CD34-...": 150,
      "EF56GH78-...": 84
    }
  }
}
```

- `worktreeExpansion.worktrees`: display names of all included worktrees
- `worktreeExpansion.excluded`: names that were excluded (via `--exclude`)
- `worktreeExpansion.unresolved`: names not found in the database
- `sourceCounts`: maps each project ID to its result count

**Controlling expansion:**
- `--this-worktree` suppresses expansion entirely (search only the current worktree)
- `--exclude wb1,wb2` removes specific worktrees from expansion
- `--verbose-scope` lists the worktrees by name instead of counting them
- Worktrees marked `archived: true` in `.worktrees.json` are excluded automatically
- Using `--project-id` instead of `--project` bypasses expansion entirely

## Additional subcommands

Beyond `search`, `context`, `entry`, `status`, and `projects`, the CLI provides:

| Subcommand | Description |
|-----------|-------------|
| `activity` | Recent timeline entries. Supports `--project`, `--days`, `--limit`, worktree expansion. |
| `transcripts` | List transcripts for a project. Requires `--project` or `--project-id`. |
| `stats` | Project statistics (transcript count, entry count, last activity). |
| `summaries` | LLM-generated transcript summaries. Requires summaries capability (check `status`). |
| `doctor` | Check CLI installation health. Exit codes: 0=healthy, 1=degraded, 2=broken. |
| `feedback` | Record or manage CLI feedback items. Subcommands: `list`, `show`, `export`, `dismiss`, `archive`, `clear`. |

## Delegating to researcher agent

For complex multi-query searches, delegate to the Contextify researcher subagent. The name depends on which assistant you are running in:

**Claude Code:** delegate to `query:contextify-researcher` (shipped by the `query@contextify` plugin):

```
Use the query:contextify-researcher agent to thoroughly search for [topic]
```

The agent is namespaced because it comes from the plugin. A standalone `~/.claude/agents/contextify-researcher.md` file is not required and should not be created manually; Claude Code discovers the agent through the installed plugin.

**Codex CLI:** delegate to `contextify_researcher` (a Codex-native TOML subagent installed at `$CODEX_HOME/agents/contextify-researcher.toml`):

```
Use the contextify_researcher agent to thoroughly search for [topic]
```

Both agents run multiple queries in a read-only sandbox and return a cited synthesis (summary + evidence + citations + query log). If neither agent is installed, fall back to running searches directly and synthesizing results yourself.
