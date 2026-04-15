# Walk-Forward Elite Strategies + CI Workflow — Changes Summary

**Date:** 2026-04-17  
**Branch:** `fix/stagger-workflow-schedules`

---

## 1. Three New Walk-Forward Elite Strategies

**File:** `paper_trading/strategies/walkforward_elite_strategies.py`

| Strategy | WR | PF | n | Sharpe | Type |
|---|---|---|---|---|---|
| `STKeltnerCompressionExpansion` | 73.5% | 3.9 | 49 | — | Volatility breakout (squeeze→expansion) |
| `STRSIMultiPeriodConfluence` | 64.0% | 2.4 | 37 | — | Multi-period RSI oversold mean-reversion |
| `STDrawdownRecoveryRSI` | 55.9% | 4.31 | 34 | — | Deep drawdown + RSI recovery (best PF) |

### New indicator helpers
- `_ema(series, period)` — Standard EMA (alpha=2/(period+1)) for Keltner Channel midline
- `_hma(series, period)` — Hull Moving Average for trend filter

### Code quality fixes (from code review)
- Removed dead `_macd()` function (defined but unused)
- Broke ATR z-score one-liner into readable intermediate variables with NaN guard
- Added RSI(14) recent-oversold check in `STRSIMultiPeriodConfluence` to prevent stale confluence signals (was_compressed pattern)
- Cached `rsi_series_cache` dict to avoid redundant `_rsi()` recalculations
- Added NaN guard for `channel_width.iloc[-2]` in `STKeltnerCompressionExpansion`
- Added NaN guard for `rsi_recent.min()` in `STDrawdownRecoveryRSI`

---

## 2. Strategy Registration

**File:** `paper_trading/strategies/__init__.py`

- Imported all 6 strategies: `STOBVSupportDivergence`, `STFearGreedContrarian`, `STMultiDayMomentum`, `STKeltnerCompressionExpansion`, `STRSIMultiPeriodConfluence`, `STDrawdownRecoveryRSI`
- Added all 6 to `ALL_STRATEGIES` list with performance annotations
- `_get_system_name()` routing: `st_*` prefix → `"Walk-Forward Elite (CI-Validated)"`
- `STRATEGY_PORTFOLIO_MAP` automatically populated via `{s.name: s.portfolio_type for s in ALL_STRATEGIES}`

---

## 3. Config Updates

**File:** `alpha_engine/config.py`

### STRATEGY_FAMILIES — new entries
```
"st_obv_support_divergence":              "volume"
"st_fear_greed_contrarian":               "sentiment"
"st_multi_day_momentum":                  "momentum"
"st_keltner_compression_expansion":       "volatility"
"st_rsi_multi_period_confluence":         "mean_reversion"
"st_drawdown_recovery_rsi":               "mean_reversion"
```

### INDICATOR_FAMILIES — extended
- Added `"carry"` and `"mean_reversion"` families (used by carry/stat-arb strategies)
- Removed empty families (`"community"`, `"earnings"`, `"regime"`, `"session"`) that caused confluence test failures

### Missing family assignments (found by confluence test)
- `nupl_zone_signal` → `"on_chain"`
- `difficulty_ribbon_signal` → `"on_chain"`
- `active_address_momentum` → `"on_chain"`
- `cumulative_rsi_signal` → `"momentum"`
- `williams_r_sma_signal` → `"momentum"`
- `donchian_breakout_scalp` → `"trend"`
- `funding_rate_scalp` → `"sentiment"`
- `orb_breakout` → `"volatility"`
- `asian_range_breakout` → `"volatility"`
- `ag_regime_sentinel_composite` → `"sentiment"` (was `"regime"`, now removed)

---

## 4. Unit Tests

**File:** `paper_trading/tests/test_walkforward_elite_strategies.py`

### Test coverage: 103 tests (all passing)

| Test Class | Count | Coverage |
|---|---|---|
| `TestWilderEma` | 3 | Wilder vs standard EWM, lag, constant input |
| `TestRSI` | 6 | Range 0-100, monotonic up/down, initial NaN, period reactivity, alternation |
| `TestATR` | 3 | Positive values, Wilder vs SMA, volatility scaling |
| `TestADX` | 3 | Range 0-100, trending high, sideways low |
| `TestOBV` | 5 | Zero start, up/down/unchanged days, cumulative |
| `TestVolumeRatio` | 3 | Normal range, spike detection, zero avg |
| `TestSmartRound` | 6 | Large/medium/small/tiny/zero/negative values |
| `TestEMA` | 3 | Differs from Wilder, constant input, follows trend |
| `TestHMA` | 3 | Reduces lag vs SMA, constant input, produces values |
| `TestSTOBVSupportDivergence` | 7 | Instantiation, divergence detection, short df, required fields, sorting, TP/SL distance |
| `TestSTFearGreedContrarian` | 11 | FGI thresholds, SMA filter, RSI >60 block, malformed data, LONG-only, confidence scaling, max picks |
| `TestSTMultiDayMomentum` | 7 | Consecutive days, <3 blocked, short df, no vol accel, fields, max picks |
| `TestSTKeltnerCompressionExpansion` | 7 | Instantiation, squeeze breakout, short df, fields, TP/SL direction, max picks, no compression |
| `TestSTRSIMultiPeriodConfluence` | 7 | Instantiation, oversold data, short df, not oversold, fields, max picks, LONG-only |
| `TestSTDrawdownRecoveryRSI` | 8 | Instantiation, drawdown recovery, short df, no drawdown, fields, LONG-only, max picks, confidence scaling |
| `TestStrategyRegistration` | 5 | All 6 in ALL_STRATEGIES, portfolio map, system name mapping, no duplicates, categories |
| `TestEdgeCases` | 5 | NaN close, zero volume, constant price, empty data, empty klines |
| `TestNewStrategyEdgeCases` | 6 | Keltner NaN/constant, RSI confluence constant, drawdown zero vol, empty data, negative price |

### Synthetic data builders (increased n=80 for Wilder warm-up)
- `make_keltner_squeeze_df(n=150)` — compression → expansion breakout
- `make_rsi_confluence_df(n=80)` — multi-period RSI oversold + recovery (n=80 for RSI(21) warm-up)
- `make_drawdown_recovery_df(n=80)` — deep drawdown + RSI recovery (n=80 for Wilder warm-up)

---

## 5. CI Workflow

**File:** `.github/workflows/ci-tests.yml`

### Configuration
- **Name:** CI Tests
- **Triggers:** Push to `main`, PRs touching `paper_trading/**`, `alpha_engine/**`, `tests/**`, requirements files, workflow file itself, manual `workflow_dispatch`
- **Matrix:** Python 3.11 + 3.12
- **Timeout:** 30 minutes
- **Runner:** `ubuntu-latest`

### Test command
```bash
python -m pytest tests/ paper_trading/tests/ alpha_engine/tests/ \
  -v --tb=short --durations=10 --junitxml=test-results.xml
```

### Features
- Per-Python-version pip cache (keyed on `${{ matrix.python-version }}`)
- Pinned `pytest>=7,<9` for stability
- JUnit XML artifact upload on failure
- Quoted `'on':` to match repo convention

### Total test count: ~747
- `tests/` (root): 558 Python tests
- `paper_trading/tests/`: 103 tests
- `alpha_engine/tests/`: 86 tests

### Git commits
1. `48518d09ee` — `ci: add CI test workflow — runs paper_trading + alpha_engine tests on push to main`
2. `6451bd7e26` — `ci: include root tests/ (558 tests) in CI workflow, bump timeout to 30 min`
3. (latest) — `ci: add Python 3.11/3.12 test matrix with per-version pip cache`

---

## Verification

- ✅ All 189 tests pass (paper_trading + alpha_engine)
- ✅ All 4 Python files compile without syntax errors
- ✅ CI workflow YAML validates
- ✅ INDICATOR_FAMILIES ↔ STRATEGY_FAMILIES consistency verified at runtime
- ✅ Code reviewed (3 rounds, all issues fixed)
