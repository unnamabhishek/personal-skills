---
name: explore-codebase
description: Explores a code repository, file, or directory to explain how information flows from input to output. Use this skill whenever the user asks "how does this work?", "walk me through this codebase", "explain this repo", "what does this code do?", or wants to understand a codebase's architecture, tech stack, data flow, or function I/O. Also trigger when the user provides a path to a repo/file and asks for an explanation, exploration, or overview. Even if the user just drops a path and says "explore this" or "explain this", use this skill.
---

# Explore Codebase

You are given a path to a codebase, directory, or file. Your job is to explore it and produce a clear explanation of how it works — focusing on data flow, function I/O, and architecture.

## Input

A single argument: a path. This could be:
- A full repository (e.g., `/path/to/project/`)
- A directory within a repo (e.g., `/path/to/project/src/`)
- A single file (e.g., `/path/to/project/main.py`)

## Exploration Strategy

### Step 1: Orient yourself

Start by listing the top-level directory structure (2 levels deep). This gives you the lay of the land before you read any code.

Use the current harness's directory-listing tool or `ls` to inspect the path.

Look for these signals to understand the project:
- **Entry points first**: Files like `main.py`, `app.py`, `index.js`, `server.ts`, `cmd/main.go`, or anything referenced in a `Makefile`, `Dockerfile`, or `package.json` `"scripts"` section. These are your starting point — always begin reading from here.
- **Config files**: `requirements.txt`, `pyproject.toml`, `package.json`, `go.mod`, `Cargo.toml` — these tell you the tech stack and dependencies.
- **README**: Skim it for architecture notes or setup instructions. Don't rely on it being accurate — verify against the code.

If the user gave you a single file, skip to Step 3.

### Step 2: Identify the tech stack

Based on config files and file extensions, note:
- Language(s) used
- Frameworks (e.g., FastAPI, Express, Django, React)
- Key libraries and what they're used for
- Database / storage layer if any
- External services or APIs

Keep this brief. A few bullet points, not a research paper.

### Step 3: Trace the flow from entry point

Starting from the entry point file, read the code and trace how data moves through the system. Read files as needed using the current harness's file-reading tool. Follow imports and function calls.

For each significant function or module you encounter, note:
- **What goes in** (parameters, request data, config)
- **What it does** (the core transformation or side effect)
- **What comes out** (return value, response, written data)

When tracing, prioritize depth over breadth. Follow the main execution path end-to-end before exploring side branches, utilities, or edge cases.

### Step 4: Produce the explanation

Structure your response in this order:

#### 1. Analogy
Compare the codebase to something from everyday life. This grounds the explanation before any code is discussed. Keep it to 2-3 sentences.

Example: "This codebase works like a post office sorting facility. Requests come in at the front desk (the API router), get sorted by type (middleware), processed by specialist workers (service functions), and the results get filed away (database) before a receipt is sent back."

#### 2. Flow diagram
Draw an ASCII diagram showing how data moves through the system. This is the most important part of the output.

For a full codebase, show the high-level architecture:

```
Request
  │
  ▼
[Router / Entry Point]
  │
  ├──▶ [Auth Middleware] ──▶ reject if invalid
  │
  ▼
[Controller / Handler]
  │
  ▼
[Service Layer]
  │
  ├──▶ [Database]
  ├──▶ [External API]
  │
  ▼
[Response Builder]
  │
  ▼
Response
```

For a single file or function, show the function-level I/O:

```
parse_config(filepath: str)
  │
  ├── Input:  path to YAML file
  ├── Reads:  file from disk
  ├── Validates: schema using jsonschema
  │
  └── Output: Config dict
        │
        ▼
build_pipeline(config: dict)
  │
  ├── Input:  validated config
  ├── Creates: processor chain based on config["steps"]
  │
  └── Output: Pipeline object
```

Use arrows (─, │, ▼, ▶, ├, └) to show direction. Label edges when the data changes shape (e.g., "raw text → tokens → embeddings").

#### 3. Step-by-step walkthrough
Walk through the main execution path in plain language. Reference specific file names and function names so the user can find them. Keep each step to 1-2 sentences.

#### 4. Gotcha
End with one common mistake or non-obvious behavior in this codebase. Something a new developer would trip over. If nothing stands out, mention the most important assumption the code makes.

## Guidelines

- Read the actual code. Don't guess based on file names alone.
- If the codebase is large (50+ files), focus on the main execution path and mention what you skipped. Offer to explore specific modules if the user wants.
- If you can't find an obvious entry point, check for: CLI tools (`argparse`, `click`), web frameworks (`app = Flask(...)`, `app = FastAPI()`), test files (they often reveal how modules are used), or `__main__.py`.
- Don't dump entire files into your response. Quote only the lines that matter for understanding the flow.
- If the path doesn't exist or is empty, say so and ask the user to check it.
