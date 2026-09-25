---
name: live-recall
description: Live Recall - block or stream on what another AI session is doing right now, from its live transcript. Wake when a worktree announces a PR, tail events as they land, pull a delta since your last check. Companion to total-recall. https://contextify.sh
---

# Live Recall

Total Recall searches what already happened. Live Recall waits for what happens
next. Contextify indexes every Claude Code and Codex transcript turn within
seconds of it being written, so you can block a downstream step on another
session's live narration without inventing a polling loop. The producer session
does nothing special; you read the side-channel it is already writing.

The signal is earlier than any artifact. An agent says "I'm about to push" in its
transcript minutes before `gh pr view` sees the PR. Live Recall lets a waiting
agent wake on that sentence instead of poll-looping on the PR.

## IMPORTANT: Command Format

**The CLI command is `contextify` (one word, no hyphen).**

- Correct: `contextify watch '"HOT-4018" AND push'`
- Correct: `contextify tail --query '"HOT-4018"' --json`
- Correct: `contextify since "$cursor" --query "HOT-4018" --json`

Use the exact commands shown here. Do not improvise command formats. The query is
SQLite FTS5 syntax (quote multi-word phrases, `AND`/`OR`/`NOT` between terms).

## The three verbs

### `contextify watch <query>` - block until the first match

```
contextify watch '"HOT-4018" AND push' --timeout 90m --json
```

Blocks until one new entry matches, prints that entry, exits `0`. Exits `124` on
timeout (same as GNU `timeout`, so a shell caller can branch on it). The default
`--timeout` is `60s`; pass human durations (`90m`, `2h`, `500ms`, max `7d`).
Internally it polls the index roughly every 400ms; you call it once and get one
result. Use `watch` when you have exactly one condition to wait for.

### `contextify tail` - stream events as they land

```
contextify tail --query '"HOT-4018" OR "HOT-4049"' --exclude-this-session --json
```

Emits one JSON object per line as new matching entries arrive (NDJSON). It runs
until you stop it and exits `0` cleanly on SIGINT/SIGTERM. This is the shape for
the harness `Monitor` tool: each line is a wake event, so you hand control back to
the harness and resume when a meaningful line arrives. Use `tail` when you are
gating on the next of several possible signals, not a single condition.

### `contextify since <cursor>` - pull everything new since a mark

```
cursor=$(cat /tmp/wb2-cursor 2>/dev/null || echo "")
contextify since "$cursor" --query "HOT-4018" --since-cursor /tmp/wb2-cursor --json
```

Returns the delta of matching entries newer than `<cursor>` as
`{ entries, count, cursor, hasMore }`. The canonical next cursor for an agent is the
stdout JSON `.cursor` field (it is also echoed to stderr for humans and written to the
`--since-cursor` file); parse `.cursor`, not stderr. Pass `--since-cursor PATH` to read
and advance a cursor file in one call. `hasMore: true` means more entries match than
were returned; call again with the returned cursor to drain them. Use `since` when
something else wakes you (a `ScheduleWakeup`, another process) and you want to grab
everything new at that moment.

## The freshness contract - check before you trust a wait

Live Recall is only as live as the ingester. Before a long `watch`, trust the
read verb's built-in staleness warning or check the liveness verdict:

```
contextify status
```

Plain `contextify status` prints both freshness fields directly, as `liveness` and
`newest_ingest_ts`, so no parser is needed. Under `--json` every response is wrapped
as `{ type, schemaVersion, data }` and the same fields live at `.data.liveness` and
`.data.newestIngestTimestamp`.

- `newest_ingest_ts` is when anything was last ingested. Far in the past means
  ingestion has stalled and every `watch` will time out for reasons that are not
  about the producer.
- `liveness` is the verdict to act on. Do not infer staleness from latency
  aggregates or tail metrics; the read verbs use scoped newest-ingest recency.

If the verdict or read-verb warning says the index is stale, widen the timeout,
pair with an artifact check, or tell the user, rather than gambling on an SLA the
system does not promise.

### Detect a stopped/stale client, then funnel

The `liveness` verdict tells you whether to park on a `watch` at all:

```
contextify status
```

- **`live`** - the ingester is current. A `watch` will see new turns; proceed.
- **`stale`** - the app is running but ingestion is behind. A `watch` will fire, just
  later than the producer; widen the timeout or pair with an artifact check.
- **`stopped`** - the Contextify app is not running, so the ingester is frozen and a
  `watch` will time out forever waiting on turns that will never be indexed. Do not
  park on it. Funnel to a live index first (the `liveness_funnel:` line is the
  ready-to-run command):
  1. **macOS, app installed:** `open -a Contextify`, then re-check `liveness`.
  2. **App not installed:** install it: https://contextify.sh/download
  3. **Fallback (or Linux):** `contextify doctor` for the full diagnosis; on Linux the
     index depends on the local ingestion service, not an app.

The read verbs (`watch`/`tail`/`since`/`search`) also print this verdict's warning to
stderr when the index is not live, so a stopped client is visible even if you did not
check `status` first. Suppress it with `--no-staleness-warning` when scripting.

## Three usage patterns, in order of trust

The transcript signal is fast but probabilistic. Pick the pattern that matches how
much confidence the gate needs.

1. **FTS keyword match, single-shot.** Cheap and fast. Good for a *discovery gate*
   ("work has started") anchored on a specific term: an issue ID, a branch name, a
   file path. Wrong when the term is ambiguous across worktrees.
2. **FTS match plus a read.** `watch` returns an entry; read its surroundings with
   `contextify context <id>` or a short `contextify search --hours 1` and decide
   whether it is the match you wanted. One extra turn buys lower false-wake.
3. **Transcript signal plus artifact signal.** `watch` for the early wake, then
   `gh pr view` (or `git log`, a build status) for authoritative confirmation. The
   transcript primes you that the artifact is imminent; the artifact answers whether
   the wait is over. This is the right default for a *completion gate* (PR merged,
   build green).

## Copy-paste reference patterns

**Discovery gate** - wake as soon as another worktree starts a known piece of work:

```
# Confirm the producer is actually the lane you think it is (see mis-assignment, below),
# then block until it starts. Watch machine-wide (no --this-worktree): the producer is a
# DIFFERENT worktree, so the issue ID is what scopes the match.
contextify watch '"HOT-4018"' --exclude-this-session --timeout 60m --json \
  && echo "another lane has started HOT-4018; begin dependent setup" \
  || echo "timed out with no match; check 'contextify status' lag or escalate"
```

Do not pass `--this-worktree` when waiting on another worktree: it scopes the watch to your
own lane, so a producer elsewhere never matches and the watch hangs to its timeout. Use
`--this-worktree` only when you are genuinely waiting on activity in your own worktree.

**Completion gate** - wake on the transcript, confirm with the artifact:

```
# Fast wake on the announcement...
contextify watch '"HOT-4018" AND ("opened" OR "pushed" OR "PR")' --timeout 90m --json
# ...then authoritative confirm before proceeding:
gh pr view 4018 --json state,mergedAt
```

**Monitor-driven tail** - hand the wait to the harness instead of blocking a turn:

```
contextify tail --query '"HOT-4018" OR "HOT-4049"' --exclude-this-session --json
# Attach the harness Monitor to this process; each NDJSON line is a wake event.
# Return control to the harness and resume when a meaningful line arrives.
```

## Avoid waking on yourself

Your own session narrates the term you are watching for. `--exclude-this-session`
drops entries from `$CLAUDE_SESSION_ID` (including sub-agents) so a watcher does not
match its own transcript. Use it on every `watch`/`tail`/`since` where you are
listening for *another* session.

## Confirm who is producing (mis-assignment check)

Before you park on a `watch` for another lane, confirm that lane is the one doing
the work. Two agents in one worktree, or a watcher pointed at the wrong lane, makes
a `watch` wait forever:

```
contextify fleet            # per-lane health + a MIS-ASSIGNED flag if two sessions share a lane
```

For the full fleet-introspection workflow (what each lane is doing, health,
forensics order), use the companion `fleet-introspect` skill. Live Recall blocks or
streams on one lane's live signal; `fleet` is the pull snapshot across all lanes.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | `watch` matched / `since` ran / `tail` exited cleanly (SIGINT/SIGTERM) |
| `124` | `watch` timed out with no match |
| `64` | invalid arguments (bad `--timeout`, missing query) |
| `2` | database not found |
| `1` | entry not found |
| `70` | unexpected error |

On a `124` timeout, do exactly one of: widen `--timeout`, broaden the query, check
`contextify status` lag, or escalate to the user. Do **not** silently re-arm the
same `watch` with the same cadence - that is the polling loop this skill exists to
remove.

## Writing queries that match

Queries are FTS5. The wake is only as good as the anchor:

- Anchor on high-specificity terms: issue IDs (`"HOT-4018"`), branch names, file
  paths. These rarely collide across worktrees.
- Avoid generic verbs (`"extracting"`, `"deploying"`, `"fixing"`) - they match many
  lanes and produce false wakes.
- Quote multi-word phrases. Combine with `AND`/`OR`/`NOT`.
- The query is positional on `watch` (`contextify watch "<query>"`) and a flag on
  `tail`/`since` (`--query "<query>"`). `watch` always needs a query. To stream or
  delta ALL activity in scope, omit `--query` on `tail`/`since`; an explicitly blank
  `--query ""` matches nothing (it never broadens to unfiltered).

## `watch` vs `ScheduleWakeup` vs `/loop`

- `watch` **blocks** the current turn until the condition or the timeout. Use it in
  a normal session when the next thing you do depends on the wait.
- `ScheduleWakeup` **returns control** and re-invokes you later. Use it when you
  have other work to do meanwhile; pair it with `since` to grab the delta on wake.
- In `/loop` dynamic mode, prefer `since` per iteration over a long blocking `watch`,
  so each tick stays short and the loop keeps its own cadence.

`watch` and `ScheduleWakeup` are not interchangeable: one holds the turn, the other
frees it.

## Cursor files survive a restart

`--since-cursor PATH` persists a cursor as a fingerprinted envelope that binds the
db, the project scope, the query, and the filters. If you reuse a cursor file under
a *different* query or scope, Live Recall fails closed rather than silently resuming
under different semantics; rerun with `--reset-cursor` to start fresh. The cursor is
written only after output is emitted, so a crash re-delivers (recoverable) instead
of skipping (silent loss).

## Trigger phrases

- "use live recall to..."
- "wake when..." / "block until..." / "wait until wb3 finishes"
- "watch for..."
- "gate on wb3" / "gate on the other worktree"
- "tail the transcripts" / "stream what wb2 is doing"

These do not overlap with total-recall ("search past", "what did we decide") - that
is the passive sibling. Live Recall is the active-read one.

## What this is not

- Not a push channel, queue, or agent-to-agent IPC. The producer does nothing
  differently; the consumer reads.
- Not cross-machine. Same machine, same user. Cross-machine memory is Contextify
  Cloud, a separate capability.
- Not a replacement for `gh`, git, or the harness scheduling primitives. It collapses
  the wait into one command and is at its best paired with an artifact check.
