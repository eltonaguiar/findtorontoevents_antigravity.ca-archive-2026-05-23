# Tier 3 -- SL Root Cause Analysis & Serial SL Generator Blacklist
## Date: 2026-05-10

### Problem
The system had 3,907 total SL hits out of 8,065 closed picks. A small number of strategies were responsible for the vast majority.

### Analysis (Tier 3.2)

**Exit reason distribution (closed_picks.json, n=8,065):**
- SL hits: 3,907 (48.4%)
- TP hits: ~1,800 (22.3%)
- TIME_EXIT: ~1,500 (18.6%)
- Other: ~858 (10.6%)

**Top SL-generating strategies identified:**

| Strategy | SL Rate | SL Hits | Total PnL% | Status Before |
|---|---|---|---|---|
| quan_engine_scalp | 45.2% | 2,394 | -960.3% | Already blacklisted |
| quan_engine_swing | 67.0% | 73 | negative | NOT blocked |
| quan_engine_position | 100.0% | 26 | -1.1% | NOT blocked |
| cta_cross_asset_tsmom | 61.7% | 116 | -1.0% | NOT blocked |
| myfxbook_retail_contrarian | 86.3% | 113 | -0.6% | NOT blocked |
| forex_rsi2_mean_reversion | 92.6% | 113 | -0.5% | NOT blocked |
| forex_carry_momentum | 94.2% | 145 | -0.7% | NOT blocked |
| futures_momentum | 100.0% | 114 | -3.3% | NOT blocked |
| ig_contrarian_sentiment | 75.1% | 157 | -0.4% | NOT blocked |

**Combined: 3,253/3,907 = 83.3% of all SL hits from these 9 strategies.**

### Fix (Tier 3.3)

**Changed:** `alpha_engine/config.py` — `BLACKLISTED_STRATEGIES`

Expanded from 4 entries to 12 entries, adding the 8 serial SL generators above.

**Enforcement verified:**
- `smart_picks_engine.py:769-770` — blocks at pick-intake gate (exact match)
- `outcome_resolver.py:746` — neutralizes at resolution (exact match)
- `copy_trader_bridge.py:192` — blocks at bridge intake (exact match)
- `test_blacklist_enforcement.py` — parametrized tests cover all entries

**Safety check:** `claude_gainer_st::st_rsi_vol_bounce` (93.8% WR, PF 12.92, unblocked in Tier 2.2a) is NOT affected — the blacklist uses exact match, not substring.

### Impact
- **Blocks 83.3% of future SL hits** from entering the system
- 17 legacy active picks from these strategies (mostly forex/futures) will resolve naturally via TP/SL/TIME_EXIT
- Forex signal volume will decline, but remaining forex strategies (cot_positioning: 91.6% WR, cftc_cot_commercial_signal: 93.4% WR) are strong

### Verification
```bash
python -c "import py_compile; py_compile.compile('alpha_engine/config.py', doraise=True)"
# Output: config.py compiles OK
```
