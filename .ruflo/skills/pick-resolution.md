# Pick Resolution Skill

> **Hermes Skill Reference — Created 2026-05-05**
> **Location in Hermes:** `~/.hermes/skills/pick-resolution/SKILL.md`

---

Manages the resolution of trading picks, calculating take-profit and stop-loss outcomes.

## When to Use
- Resolving open picks to closed status
- Calculating TP/SL hits and PnL
- Updating `universal_resolved_picks.json`
- Validating pick resolution accuracy
- Forward resolution tracking

## Core Functionality
- TP/SL hit detection algorithms
- PnL calculation with transaction costs
- Forward resolution tracking
- Integration with MySQL closed picks table

## Key Components
- `universal_pick_resolver.py` — Main resolution engine
- `outcome_resolver.py` — Outcome classification
- `mysql_client.py` — Closed picks database access

## Current Issues (2026-05-05)
- Forward resolution tracker broken: all `forward_wr=0.5`
- 0 of 7,645 closed picks have populated score fields
- Non-crypto elite score starvation (1232/1293 picks have elite_score < 0.5)
- `alpha_engine/elite_scorer.py:1448` returns 0.5 when fw_trades < 3

## Project Files
- `audit_trail/universal_pick_resolver.py`
- `audit_trail/outcome_resolver.py`
- `audit_trail/resolution_tracker.py`
- `alpha_engine/elite_scorer.py`
- `audit_trail/mysql_client.py`

## Enhancement Roadmap
1. Fix forward resolution tracker (P0-A)
2. Add RuVector pattern learning for TP/SL prediction
3. Implement per-asset-class resolution thresholds
4. Add resolution confidence scoring
