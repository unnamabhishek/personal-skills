---
name: code-style
description: Reformat code to match personal style preferences
metadata:
  legacy-argument-hint: '["file or directory path"]'
---

Reformat the code at the path supplied with this invocation to match the following style preferences. If no path is given, apply to all source files in the current directory.

## Rules

**Naming**
- Remove leading underscores from all function names. Update all call sites to use the new names.

**Comments**
- Remove all inline comments inside function bodies.
- Ensure each function has a 2–3 line comment block immediately after the function definition (not before), describing what it does along with its inputs and outputs.
- If a function has no such comment block, add one.

**Imports**
- Move any imports that appear inside a function body or immediately above a function definition to the top of the file, with the other imports.

**Line formatting**
- Unwrap any single logical line of code that has been split across multiple lines using line continuation characters or unnecessary parentheses. Write it as one line.
- Rewrite any multi-line for loops as single-line for loops where the body is a single expression.

**Functions**
- Identify any function that is called in only one place. Flag it with a comment `# NOTE: only used once — consider inlining` but do not automatically inline or delete it. Let the user decide.

## Instructions

1. Read each file in the given path.
2. Apply all the rules above.
3. Write the updated content back to the file.
4. After processing all files, print a short summary of what was changed per file.
