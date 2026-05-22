---
name: consult-kimi
description: Get a second opinion from Kimi (Moonshot) via its headless CLI. Use when the user says "/consult-kimi", "ask kimi", "kimi second opinion", or wants an outside model's take on a question, plan, or code.
---
# consult-kimi
Query Kimi for a second opinion, non-interactively.
## When to use
User asks "ask kimi" / "/consult-kimi" / second opinion from Kimi.
## The one command that works (Linux — verified 2026-05-22)
`cd /tmp && kimi --quiet -p "PROMPT"`

The model's reply is printed to stdout. The entire trimmed stdout is the answer.
## Why each flag is mandatory
| Flag | Purpose |
|------|---------|
| `cd /tmp` | Runs the CLI from a clean directory outside any repository — prevents Kimi discovering repo-local config / rules that pollute the opinion. |
| `-p "PROMPT"` | Non-interactive prompt mode. Without it the CLI starts an interactive REPL. |
| `--quiet` | Suppresses banner / progress chrome so stdout is just the answer. |
## Windows fallback
`powershell -NoProfile -Command 'Set-Location $env:TEMP; kimi --quiet -p "PROMPT"'`
## Verify alive
`cd /tmp && kimi --quiet -p "reply with exactly: PONG"`
## Known issues
- **Repo CWD pollution** — starting inside a git repo loads project config/tools. `cd /tmp` is mandatory for an uncontaminated opinion.
- **Authentication required** — if the command errors on auth, the CLI was never logged in. Run `kimi` interactively once to complete login / API-key setup; subsequent headless calls succeed.
