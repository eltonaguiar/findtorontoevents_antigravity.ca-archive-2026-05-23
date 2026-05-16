# Task: Auto-Discover Proven Strategies in edge_filter_engine_v3

## Context
Repo: `c:\findtorontoevents_antigravity.ca`
Target file: `tools/edge_filter_engine_v3.py`

Currently `CRYPTO_PROVEN_STRATEGIES`, `EQUITY_PROVEN_STRATEGIES`, and `FOREX_PROVEN_STRATEGIES` are hardcoded sets. This requires manual updates whenever strategies evolve. The engine should auto-discover proven strategy families from `alpha_engine/data/strategy_performance.json`.

## Requirements

1. Add `auto_discover_proven_strategies(strategies_json: dict, asset_class: str) -> Set[str]`:
   - Load strategies from JSON
   - Filter by asset class (use existing `classify_strategy_asset_class`)
   - Select strategies where: `closed_picks >= 20`, `profit_factor >= 1.3`, `win_rate >= 0.50`
   - Return the set of strategy names

2. Replace hardcoded constants:
   - `CRYPTO_PROVEN_STRATEGIES` → call `auto_discover_proven_strategies(strategies, "CRYPTO")`
   - `EQUITY_PROVEN_STRATEGIES` → call `auto_discover_proven_strategies(strategies, "EQUITY")`
   - `FOREX_PROVEN_STRATEGIES` → call `auto_discover_proven_strategies(strategies, "FOREX")`

3. Add a cache/memoization so the discovery runs once per engine invocation, not per filter derivation.

4. Add a `--static-strategies` CLI flag (optional) to allow overriding with hardcoded sets for reproducibility.

5. Log discovered strategies at startup: `"Auto-discovered N proven strategies for ASSET_CLASS: [list]"`

## Constraints
- Do NOT break existing filter results (auto-discovered set should include or be very close to current hardcoded sets)
- Run the engine and verify CRYPTO still finds the 7 core families
- Keep backward compatibility: if auto-discovery returns empty set, fall back to hardcoded constants with a warning
