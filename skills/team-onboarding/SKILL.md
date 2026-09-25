---
name: team-onboarding
description: Bootstrap a new repository with CLAUDE.md, AGENTS.md, and docs/ structure. Use when starting a new project, creating a new repo, initializing a codebase, or setting up starter files for a repository.
---

# Team Onboarding

Collect answers to the questions below, then write `CLAUDE.md`, `AGENTS.md`, and the `docs/` skeleton into the current working directory. Never overwrite a file that already exists — skip it and warn.

---

## Step 1 — Ask these questions in order

Ask all questions before writing anything.

1. **Project name** — the repository or service name (e.g. `payments-api`)
2. **One-line description** — what it does
3. **Problem statement** — why it exists; 2–3 sentences
4. **Language and framework** — primary language; framework or "none"
5. **Deployment** — how and where it runs (e.g. Docker on ECS, AWS Lambda, local CLI, VM)
6. **HTTP API?** — yes or no
7. **Database?** — yes or no; if yes, which type (MySQL, PostgreSQL, DynamoDB, …)
8. **AI / LLMs?** — yes or no; if yes: provider + model name, and list of agent tool names (comma-separated, can be left blank)

---

## Step 2 — Write the files

### `CLAUDE.md`

```
# <name>

<description>

<problem statement>

---

## Tech stack

- **Language:** <language>
- **Framework:** <framework>          ← omit this line if answer was "none"
- **LLM:** <provider + model>         ← include only if AI/LLMs = yes
- **Database:** <type>                ← include only if Database = yes

---

## Deployment

<deployment>

<!-- TODO: add endpoint URLs, auth method, and platform-specific notes -->

---

## Quick start

```bash
# TODO: fill in setup and run commands
```

---

## API                                ← include this section only if HTTP API = yes

<!-- TODO: document the primary endpoints -->

Full contract: `docs/API_DOCS.md`.

---

## Schema                             ← include this section only if Database = yes

<!-- TODO: document key tables / collections -->

Database: <type>

---

## AI / Agent                         ← include this section only if AI/LLMs = yes

LLM: <provider + model>

## Agent tools                        ← include this sub-section only if tool names were given

| Tool | Purpose |
|---|---|
| `<tool1>` | <!-- TODO: describe --> |
| `<tool2>` | <!-- TODO: describe --> |   ← one row per named tool

---

## Key directories

| Path | Purpose |
|---|---|
| `app/` | Application source |
| `docs/` | Architecture, API, specs |

<!-- TODO: add project-specific paths -->

---

## Environment variables

See `.env.example` for the full list.

---

## Coding conventions

- **Product spec first.** Before any non-trivial change, write `docs/product-specs/<YYYY-MM-DD>_<n>.md` documenting why, what files change, and how to verify. Commit the spec before the first code edit.
- **Prefer editing existing files.** Do not create new files for logic used in one place — inline it.
- **Prefer fewer lines.** Single-use functions should be inlined, not extracted.
- **Do not invoke superworker skills** (`deep-research`, `autobrowse`, `code-review --fix`, `simplify`).
- **Code style:** no leading underscores on function names; docblock immediately after `def`; all imports at top of file; single logical lines not split across continuations.
- **After any code change:** update `CLAUDE.md` and `AGENTS.md` to reflect what changed.

---

## Docs reference

| Document | Use for |
|---|---|
| `docs/API_DOCS.md` | Request/response contract, error codes |   ← include only if HTTP API = yes
| `docs/ARCHITECTURE.md` | Component flow, data flow |
| `docs/product-specs/` | Executed implementation plans |
| `docs/changelogs/` | What changed and when (with commit IDs) |
| `docs/feature-log/` | Feature entries (commit IDs required) |
```

---

### `AGENTS.md`

```
# AGENTS.md — Coding Agent Guide

## What not to do

- Do not invoke superworker skills (`deep-research`, `autobrowse`, `code-review --fix`, `simplify`). They are not appropriate for code tasks in this repo.
- Do not create new files when editing an existing one will do.
- Do not add new functions for logic used in only one place — inline it.
- Do not split a single logical line across multiple lines.
- Do not add error handling for scenarios that cannot happen. Trust internal guarantees.

---

## Code style

- No leading underscores on function names.
- Docblock immediately after `def` (purpose, inputs, outputs — 2–3 lines).
- All imports at top of file; no imports inside function bodies.
- Single logical lines not split across continuations.

---

## Runtime tools             ← include this section only if AI/LLMs = yes AND tool names were given

| Tool | Purpose |
|---|---|
| `<tool1>` | <!-- TODO: describe --> |
| `<tool2>` | <!-- TODO: describe --> |   ← one row per named tool

<!-- TODO: document what each tool does and when to call it -->

---

## Output format             ← include this section only if AI/LLMs = yes

<!-- TODO: document what structured output (if any) the agent must produce.
     Example: JSON with `text` and `rule_expression` keys. -->

---

## Mandatory: product spec before implementation

Before any non-trivial code change:

1. Write `docs/product-specs/<YYYY-MM-DD>_<n>.md` with:
   - **Why** — the problem or requirement driving the change
   - **What** — file-by-file change summary
   - **Verify** — how to confirm it works end-to-end
2. Commit the spec as the first commit. Code changes follow in subsequent commits.

Do not start coding until the spec file exists.

---

## Mandatory after every code change

Update `CLAUDE.md` and `AGENTS.md` to reflect:
- Output format changes
- Tool additions or removals
- Schema or column changes
- Behaviour changes
```

---

### `docs/ARCHITECTURE.md`

```
# Architecture

This document describes the running system for **<name>**.

<description>

---

## Deployment

<deployment>

<!-- TODO: diagram or table of components -->

---

## Components

<!-- TODO: list key components and how they connect -->

---

## Data flow

<!-- TODO: describe request/response or event flow -->
```

---

### `docs/API_DOCS.md` — write only if HTTP API = yes

```
# API Docs — <name>

<!-- TODO: document endpoints, request/response shapes, and error codes -->

## Endpoints

### POST /...

**Request:**
```json
{}
```

**Response:**
```json
{}
```
```

---

### Directories to create (with an empty `.gitkeep` in each)

- `docs/product-specs/`
- `docs/changelogs/`
- `docs/feature-log/`

---

## Step 3 — Safety and summary

- Skip any file that already exists; print `SKIP (exists): <path>` for each.
- After writing, print a summary:
  ```
  Created: CLAUDE.md, AGENTS.md, docs/ARCHITECTURE.md, docs/product-specs/, docs/changelogs/, docs/feature-log/
  Skipped: <any that existed>
  ```
