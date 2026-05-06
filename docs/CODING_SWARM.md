# CODING SWARM — Parallel AI-Driven Development System (v2.0)

**Version:** 2.0 (2026-05-07)  
**Status:** Production Ready  
**Platforms:** Windows (Codebuff) + WSL

## Overview
A token-efficient, tiered (free/paid/hybrid) coding swarm that turns todo lists or `.md` files into implemented, reviewed, and tested code using massive parallel execution across multiple AI providers.

## Single Command Execution (Windows/Codebuff)

```powershell
cd C:\findtorontoevents_antigravity.ca

# Recommended: Massive parallel across all fronts
python tools\swarm\coding_swarm.py --task massive --tier hybrid --proactive --input latest

# Lightweight backup (Ruflo mini persona)
python .ruflo\orchestrator.py --swarm coding --tier hybrid
```

**`--input latest`** auto-selects the newest relevant `.md` file (prefers `CODING_SWARM_TODO_BACKLOG.md` or latest file in `updates/`).

## Tiers
- **hybrid** (default): Uses paid models when available, falls back to free OpenRouter models.
- **free**: Forces free-tier models only.
- **paid**: Forces paid models (Grok-4.3, Cerebras, etc.).

## Backup Methods (Mini Coding Swarm)

### 1. Ruflo `coding_swarm_mini` Persona
```powershell
python .ruflo\orchestrator.py --swarm coding --tier hybrid
```
This uses the dedicated lightweight persona at `.ruflo/agents/coding_swarm_mini.yaml`.

### 2. tools/SWARM
```powershell
python tools\swarm\swarm_run.py --prompt "Process the current todo backlog with code changes and tests" --type coding --tier hybrid
```

## Features
- Multi-front parallel execution (`--fronts audit,pr,strategy,github`)
- Automatic proactive enhancement generation
- Windows-native path support (`C:\...`)
- Thread-safe parallel front execution
- Auto input detection with `--input latest`

## Code Review Status (2026-05-07)
A full critical review was performed on:
- `alpha_engine/strategy_blocklist.py`
- `alpha_engine/forward_validator.py`
- `alpha_engine/production_scanner.py`
- `tools/swarm/coding_swarm.py`

High-priority issues identified and documented in `CODING_SWARM_TODO_BACKLOG.md` (P0-1 to P0-3).

## How to Trigger
Any agent can say:  
**"Run CODING SWARM on [file or 'latest']"**

The system will load the skill and execute the appropriate mode.

See also: `CODING_SWARM_TODO_BACKLOG.md`, `updates/2026-05-07-coding-swarm-v2-launch.md`, and the Ruflo mini persona.