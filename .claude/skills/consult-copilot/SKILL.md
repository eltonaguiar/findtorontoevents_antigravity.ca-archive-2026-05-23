---
name: consult-copilot
description: Get a second opinion from GitHub Copilot via its headless CLI. Use when the user says "/consult-copilot", "ask copilot", "copilot second opinion", or wants an outside model's take on a question, plan, or code.
---
# consult-copilot
Query GitHub Copilot for a second opinion, non-interactively.
## When to use
User asks "ask copilot" / "/consult-copilot" / second opinion from GitHub Copilot.
## The one command that works (Linux — verified 2026-05-22)
`cd /tmp && copilot -p "PROMPT" -s`

The model's reply is printed to stdout. The entire trimmed stdout is the answer.
## Why each flag is mandatory
| Flag | Purpose |
|------|---------|
| `cd /tmp` | Runs the CLI from a clean directory outside any repository — prevents Copilot discovering repo-local instructions / `.github/copilot-*` config that pollute the opinion. |
| `-p "PROMPT"` | Non-interactive prompt mode. Without it the CLI starts an interactive session. |
| `-s` | One-shot / non-streaming output so the reply prints cleanly and the process exits. |
## Windows fallback
`powershell -NoProfile -Command 'Set-Location $env:TEMP; copilot -p "PROMPT" -s'`
## Verify alive
`cd /tmp && copilot -p "reply with exactly: PONG" -s`
## Known issues
- **Repo CWD pollution** — starting inside a git repo loads project instructions. `cd /tmp` is mandatory for an uncontaminated opinion.
- **Authentication required** — if the command errors on auth, the CLI was never logged in. Run `copilot` interactively once to complete GitHub auth; subsequent headless calls succeed.
