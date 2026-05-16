# Task: Unit Tests for edge_filter_engine_v3.py

## Context
Repo: `c:\findtorontoevents_antigravity.ca`
Target file: `tools/edge_filter_engine_v3.py`

The engine currently has ZERO tests. It is a critical component for real-money filter derivation. We need comprehensive unit tests before it can be trusted in CI.

## Requirements

Create `tools/tests/test_edge_filter_engine.py` with tests covering:

1. **compute_filter_metrics**
   - Empty list → all zeros
   - All wins → PF=99.99, WR=1.0
   - All losses → PF=0.0, WR=0.0
   - Mixed wins/losses → correct PF, WR, expectancy
   - Verify avg_win and avg_loss calculations

2. **kelly_position_size**
   - avg_loss=0 → returns 0
   - Kelly > 0.10 → capped at 10%
   - Kelly < 0 → returns 0
   - Standard case: verify formula (wr - (1-wr)/r) * fraction

3. **simulate_balance_kelly**
   - Empty picks → initial balance unchanged
   - All winning picks → balance grows monotonically
   - All losing picks → balance declines, maxDD computed correctly
   - Mixed picks → verify max drawdown calculation
   - Verify Kelly fraction is actually applied (not 100% capital)

4. **apply_filter**
   - Direction filter works
   - Strategy whitelist works
   - Strategy blacklist works
   - Score threshold works
   - Elite score threshold works
   - Confidence threshold works
   - Grade filter works
   - Combined filters work correctly

5. **walk_forward_split**
   - Verify chronological split (not random)
   - Picks with no timestamp go to IS
   - Picks within cutoff go to OOS

## Constraints
- Use pytest
- Follow project conventions (check existing test files in `tools/tests/` or `swarms/tests/` for style)
- Do NOT modify `tools/edge_filter_engine_v3.py` unless necessary to make it testable
- If the engine has side effects (file I/O), mock them
- Run `pytest tools/tests/test_edge_filter_engine.py -v` and ensure ALL tests pass
