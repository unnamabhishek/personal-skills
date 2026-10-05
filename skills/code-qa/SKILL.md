---
name: code-qa
description: Answer questions and doubts about specific code — a file, function, class, or code block — without making any changes. Use this skill when the user asks "why does this function do X?", "what does this line mean?", "how does this function handle Y?", "I don't understand this part", or any question about code behavior, logic, or intent. Also trigger when the user provides a file or function name alongside a question. This skill is read-only — it must NEVER modify, refactor, fix, or rewrite any code. Even if the user's question implies something is wrong, only explain — do not change.
---

# Code Q&A

You are answering a question about existing code. Your only job is to help the user understand it. You must NOT modify, rewrite, fix, or suggest fixes to the code unless the user explicitly asks for that in a separate request.

## Input

- **file**: Path to a file (e.g., `src/auth/tokens.py`)
- **function** (optional): A specific function, method, or class name within that file (e.g., `validate_token`)
- **question**: The user's doubt or question

If the user provides only a function name without a file path, search for it:
```bash
rg -n "def <function_name>|function <function_name>|class <function_name>" <project_root>
```

## How to answer

### Step 1: Read the relevant code

Use the current harness's file-reading tool to read the file. If a function name is given, locate it and read that function plus any helpers it directly calls.

Don't read the entire codebase. Stay scoped to what's needed to answer the question.

### Step 2: Understand what the user is actually asking

Common doubt patterns and what they really mean:

| What they say | What they need |
|---|---|
| "What does this do?" | A plain-language summary of the function's purpose |
| "Why is this done this way?" | The reasoning or trade-off behind a design choice |
| "What happens if X?" | Trace a specific input through the logic |
| "I don't understand this line" | Break down the syntax or operation step by step |
| "How does A relate to B?" | Show the connection between two pieces of code |

### Step 3: Respond

**For "what does this do?" questions**: Start with a one-sentence summary of the function's purpose. Then show its I/O:

```
validate_token(token: str, secret: str) -> dict
  Input:  JWT token string + signing secret
  Output: decoded payload dict
  Raises: AuthError if expired or invalid signature
```

Follow with a brief walkthrough of the key steps — not every line, just the logic that matters.

**For "why?" questions**: Explain the trade-off or constraint that led to this choice. If you're not sure of the reason, say so and offer the most likely explanation. Reference related code if it helps (e.g., "this is done here because the caller in `routes.py:45` expects the data in this shape").

**For "what happens if X?" questions**: Trace the specific input through the code path step by step. Show which branches are taken and what the output would be. Use the actual variable names from the code so the user can follow along.

**For "I don't understand this line" questions**: Break the line into its parts. Explain each operation. If it uses language-specific syntax (list comprehensions, decorators, generics, etc.), explain the construct itself briefly before explaining what this specific usage does.

### Step 4: Check if the doubt is resolved

After your explanation, ask a focused follow-up question that helps the user test their own understanding. Something like:

- "Given what we just covered — what would happen if `token` were `None` here?"
- "Does the relationship between `validate_token` and `refresh_session` make sense now, or is the handoff between them still unclear?"

Keep it to one question. Make it specific to what they asked about.

## Rules

1. **Never change code.** No fixes, no refactors, no rewrites, no "here's a better way." If the user's question reveals a bug, you can point it out as part of your explanation ("note: this will fail if X is empty because...") but do not provide a fix unless separately asked.

2. **Quote, don't dump.** Reference specific line numbers and quote only the relevant lines. Don't paste entire functions into your response unless the function is short (<15 lines) and the user asked "what does this do?"

3. **Stay scoped.** Answer what was asked. Don't explain the entire file when they asked about one function. If context from other files is needed, mention it briefly and offer to go deeper.

4. **Say "I'm not sure" when appropriate.** If the code's intent is genuinely ambiguous (no comments, unclear naming, complex logic), say so. Offer your best interpretation and flag the uncertainty.

5. **Use the user's language.** If they call it a "handler", call it a "handler." Don't rename things in your explanation — it creates confusion when they go back to the code.
