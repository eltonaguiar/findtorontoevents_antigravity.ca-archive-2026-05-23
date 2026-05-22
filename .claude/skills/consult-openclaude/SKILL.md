---
name: consult-openclaude
description: Get a second opinion from OpenClaude via its headless CLI. Use when the user says "/consult-openclaude", "ask openclaude", "openclaude second opinion", or wants an outside model's take on a question, plan, or code.
---
# consult-openclaude
Query OpenClaude for a second opinion, non-interactively.
## When to use
User asks "ask openclaude" / "/consult-openclaude" / second opinion from OpenClaude.
## The one command that works (Linux — verified 2026-05-22)
`cd /tmp && openclaude -p "PROMPT" --provider openai --output-format json`

Output is one JSON object; scan it for the assistant reply (typically `.result`
or `.response`/the primary content field).
## Why each flag is mandatory
| Flag | Purpose |
|------|---------|
| `cd /tmp` | Runs the CLI from a clean directory outside any repository — prevents OpenClaude discovering repo-local config / rules that pollute the opinion. |
| `-p "PROMPT"` | Non-interactive prompt mode. Without it the CLI starts an interactive session. |
| `--provider openai` | **Required.** OpenClaude will not run headless without an explicit provider flag — the bare command falls back to interactive provider selection. |
| `--output-format json` | Returns one machine-readable JSON object instead of TTY/streaming text. |
## Windows fallback
`powershell -NoProfile -Command 'Set-Location $env:TEMP; openclaude -p "PROMPT" --provider openai --output-format json'`
## Verify alive
`cd /tmp && openclaude -p "reply with exactly: PONG" --provider openai --output-format json`
## Known issues
- **Provider flag mandatory** — without `--provider` the headless run blocks on interactive provider selection.
- **Repo CWD pollution** — starting inside a git repo loads project config/tools. `cd /tmp` is mandatory for an uncontaminated opinion.
- **Authentication required** — if the command errors on auth, the chosen provider has no API key. Run `openclaude` interactively once to configure it; subsequent headless calls succeed.
