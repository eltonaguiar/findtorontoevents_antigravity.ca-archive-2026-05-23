# Git Timeout Patterns: Large Repository Handling

**Problem:** Repository `findtorontoevents_antigravity.ca` has 119,598+ commits → git operations timeout after ~30s

---

## Observed Timeouts

| Command | Typical Timeout | Workaround |
|---------|----------------|------------|
| `git status` | 30s | Use `git status --porcelain` (faster) or skip entirely |
| `git add -A` | 30s | Use `git add <specific-files>` |
| `git commit` | 30s | Use `git commit -m "fast" --no-verify` |
| `git log` | 60s (large) | Use `git log --oneline --since="1 week"` |
| `git ls-files` | 60s+ | Don't use — use `find` + pattern matching |

---

## Safe Patterns for Large Repos

### 1. Targeted Operations (not whole-repo)

```bash
# DO NOT: git add -A . (timeout)
# DO: git add specific files
git add obsidian_vault/00-META/MOC.md
git add obsidian_vault/02-ASSET-CLASSES/CRYPTO.md

# Or use pathspecs
git add ':!*.pyc' ':!node_modules' obsidian_vault/
```

### 2. Use Plumbing Commands

```bash
# Faster plumbing (no color, less output)
git status --porcelain
git diff --name-only
git ls-files -m
```

### 3. Background Git Operations

```python
# Use subprocess with timeout guard
import subprocess
try:
    result = subprocess.run(['git', 'add', 'file.md'], timeout=15)
except subprocess.TimeoutExpired:
    # Fallback: manual file copy + write handoff file
    with open('HERMES_HANDOFF.md', 'w') as f:
        f.write('git add timed out, commits need manual merge')
```

---

## Hermes-Git Interaction Policy

**When git times out:**
1. Write file locally with `HERMES_HR: COMMIT_FALLBACK_*.md` marker
2. Do NOT retry hung commands (they remain hung)
3. Hand off to user with explicit Windows + WSL path
4. Use `git commit` directly in WSL with minimal scope

**Example fallback:**
```
File: HERMES_COMMIT_FALLBACK_20260514.md
===
Claude wrote: obsidian_vault/03-STRATEGIES/inverse-strategies.md
User action: cd /mnt/e/findtorontoevents_antigravity.ca && git add obsidian_vault/03-STRATEGIES/inverse-strategies.md && git commit -m "docs(obsidian): add inverse-strategies research note"
```

---

## Repository Worktrees: Why So Many?

`findtorontoevents_antigravity.ca` uses **worktree-per-agent**:
- `.claude/worktrees/agent-xxxxxx/` — Claude Code agent runs isolated
- `.kilo/worktrees/xxxx/` — Kilo agent sandboxes
- `.worktrees/` — Hermes/Terminal agent sessions

Each worktree has independent `.git` directory but shares main repo objects.

**Timeouts happen during:** cross-worktree file sync, large commit history traversal

---

## Changelog

- 2026-05-06: First observed 30s timeout on git add, identified 119k+ commit root cause
- 2026-05-08: Developed targeted add strategy
- 2026-05-10: Documented pathspec patterns

**See Also:** [[safe-db-operations.md]] for similar large-repo patterns
