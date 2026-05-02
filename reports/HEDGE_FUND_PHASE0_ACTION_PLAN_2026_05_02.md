# Hedge Fund Enhancement — Foolproof Intervention Plan v2

**Source:** `reports/HEDGE_FUND_ENHANCEMENT_PR_2026_05_02_VERBATIM.md`
**Repo:** [eltonaguiar/findtorontoevents_antigravity.ca](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca)
**Current:** 506 resolved trades, Sharpe 2.83, PF 3.99
**Target:** Golden Portfolio — Sharpe 4.20, PF 7.35

---

## Codebase Reality Check

> [!IMPORTANT]
> Many "emergency" items from the report and AI review are **already implemented**. This plan focuses only on what still needs doing.

| Item | Status | Evidence |
|---|---|---|
| Kill `quan_engine_scalp` | ✅ Done | `strategy_kill_list.json` L3 + `PERMANENTLY_KILLED_STRATEGIES` L786 |
| Kill `st_rsi_momentum_confluence` | ✅ Done | `quality_gates.py` L799 |
| Kill `copy_hl_lb_None` | ✅ Done | `quality_gates.py` L834 |
| `WINNER_FILTER` abolition | ✅ Never existed | Full ripgrep: zero matches |
| Score floor 40 | ✅ Done | `hc_filter.js` L24: `scoreAbsoluteFloor: 40` |
| Confidence 0.85–0.90 unblocked | ✅ Done | Gate 7b removed 2026-04-23 (L377–385 commented) |
| R:R floor lowered | ✅ Done | `hf_quality_gates.json`: `min_risk_reward: 0.8` (below report's 1.25) |
| ATR-based adaptive SL/TP | ✅ Built | `adaptive_stops.py` (509 lines, MFE/MAE calibration) |
| `enhanced_ml_A_xgboost` | ⚠️ Mutation candidate | L806 commented out — NOT killed, per mutate-before-kill policy |
| `LONG_ONLY` flag | ❌ Active | `quality_gates.py` L534: `SMART_PICKS_CRYPTO_LONG_ONLY = True` |
| C-Tier suspension | ❌ Not done | No `cryptoCTierEnabled` key exists |
| ml_score gate | ❌ Not done | `SMART_PICKS_MIN_ML_SCORE = 0.0` (disabled, L505) |
| Forex/Commodity suspension | ❌ Partial | Per-symbol blacklists exist but no class-level suspension |
| Resolver noise fix | ❌ Not done | Global `PNL_WIN_THRESHOLD = 0.00001` still used |
| UNKNOWN reclassification | ❌ Not done | No reclassification logic |
| Whitelist/kill contradiction audit | ❌ Not done | `core_whitelist.json` + `strategy_kill_list.json` not cross-checked |

---

## Remaining Phase 0 Actions (Priority Order)

### 0.1 — Suspend Crypto C-Tier [P0, 1h]

PF 0.36, WR 28%, −46.59% PnL on n=318. Guaranteed negative EV.

**File:** `alpha_engine/hedge_fund_quality_gate.py` — add C-Tier hard block:
```python
CRYPTO_CTIER_SUSPENDED = os.environ.get("HF_CRYPTO_CTIER_ENABLED", "0") != "1"
# In passes_hedge_fund_gate(), after ac == "CRYPTO":
if CRYPTO_CTIER_SUSPENDED and tier == "C":
    return False, "HF_GATE: Crypto C-Tier suspended"
```

**File:** `config/hf_quality_gates.json` — add `"crypto_ctier_enabled": false`

**Done:** C-Tier output = 0 for 48h.

### 0.2 — Disable LONG_ONLY Flag [P0, 30min]

Shorts have 7.8pp higher WR than longs. Current flag blocks all crypto shorts from Smart Picks.

**File:** `audit_trail/quality_gates.py` L534:
```python
# BEFORE:
SMART_PICKS_CRYPTO_LONG_ONLY = True
# AFTER:
SMART_PICKS_CRYPTO_LONG_ONLY = False  # Phase 0: shorts have +7.8pp WR edge
```

> [!WARNING]
> The existing `_crypto_short_gate_block_reason()` (L658–681) already provides regime-gated SHORT blocking via env flags `CRYPTO_SHORT_DISABLED` and `CRYPTO_SHORT_REGIME_GATE_ENABLED`. Disabling LONG_ONLY still preserves this safety net.

**Done:** Crypto SHORT picks flow through Smart Picks; regime gate remains active.

### 0.3 — Replace elite_score with ml_score Gate [P0, 2h]

elite_score: −0.17 correlation with profitability, 44.1% accuracy. ml_score AUC 0.5785.

**File:** `alpha_engine/hf_quality_gate.py` L100–102 — add dual-path:
```python
use_ml_gate = cfg.get("use_ml_score_gate", False)
if use_ml_gate:
    ml_score = float(scored.get("ml_score", 0))
    if ml_score < float(cfg.get("min_ml_score", 0.82)):
        return "hf_gate_ml_score"
else:
    # Legacy path
    elite = float(scored.get("elite_score") or scored.get("score") or 0)
    if elite < float(cfg.get("min_elite_score", 80)):
        return "hf_gate_elite"
```

**Config:** `"use_ml_score_gate": false, "min_ml_score": 0.82` — start shadow, flip after 14d.

### 0.4 — Outcome Resolver Noise Fix [P0, 8h]

63–67% of FOREX/COMMODITY closures are noise. Global threshold `0.00001` is too small.

**File:** `alpha_engine/outcome_resolver.py` L97 — replace global with per-class:
```python
PNL_WIN_THRESHOLD_BY_CLASS = {
    "CRYPTO": 0.001, "EQUITY": 0.0015, "FOREX": 0.0003,
    "COMMODITY": 0.001, "ETF": 0.0015, "FUTURES": 0.0015, "BOND": 0.0015,
}
```

Also cap `MAX_RESOLVE_RETRIES = 3` to stop ghost pick accumulation (31.8% never resolve).

### 0.5 — UNKNOWN Reclassification [P0, 4h]

410 UNKNOWN picks deliver 45.37% WR — best average PnL. Likely mis-classified equities/ETFs.

**Add to:** `audit_trail/quality_gates.py` or `signal_aggregator/picks_router.py`:
```python
def reclassify_unknown(pick):
    """Reclassify UNKNOWN picks based on symbol patterns."""
    sym = str(pick.get("symbol", "")).upper()
    if sym.endswith("USDT") or sym.endswith("USDC"):
        return "CRYPTO"
    if sym.endswith("=X"):
        return "FOREX"
    if sym.endswith("=F"):
        return "COMMODITY"
    if sym in KNOWN_ETF_SYMBOLS:
        return "ETF"
    if re.match(r'^[A-Z]{1,5}$', sym):  # 1-5 letter ticker = likely equity
        return "EQUITY"
    return "UNKNOWN"  # keep as-is if can't determine
```

### 0.6 — Whitelist/Kill-List Contradiction Audit [P0, 2h]

Strategies in `core_whitelist.json` `protected_strategies` that are simultaneously in `strategy_kill_list.json` or `PERMANENTLY_KILLED_STRATEGIES`.

**Action:** Write a CI test (or extend `test_kill_list_audit.py`) that fails if any strategy appears in both `protected` and `killed` lists. Any strategy with PnL < −20% over last 500 picks auto-ejects from whitelist.

### 0.7 — Wire Adaptive Stops into Pipeline [P1, 4h]

`adaptive_stops.py` (509 lines) already implements ATR-based MFE/MAE calibration with per-strategy optimal SL/TP. But it's **not wired** into the pick generation pipeline.

**Action:** Call `apply_adaptive_stops()` in the production scanner's post-processing step before picks are published. Add per-asset-class ATR multipliers:
- Crypto: SL = 1.5 × ATR, TP = 2.0 × ATR (current static −8% SL is too tight for 3–5% daily ATR)
- Equity: SL = 1.0 × ATR, TP = 1.5 × ATR
- Forex: SL = 2.0 × ATR, TP = 2.5 × ATR (wider for pip-based markets)

---

## Phase 1: Infrastructure (Weeks 3–4)

| Step | Description | File | Hours |
|---|---|---|---|
| 1.1 | Bootstrap CI + PSR/DSR calculators | `alpha_engine/statistical_rigor.py` | 8 |
| 1.2 | Build `track_calculator.py` (forward_wr pipeline) | `alpha_engine/track_calculator.py` [NEW] | 6 |
| 1.3 | Decay tracker + auto-demotion ladder | `alpha_engine/decay_tracker.py` | 4 |
| 1.4 | Vol targeting (already exists as `vol_targeted_sizer.py`) | Wire into production | 2 |
| 1.5 | Strategy consolidation 406→~50 | Audit + merge redundant strategies | 16 |

## Phase 2: Golden Portfolio (Weeks 5–8)

| Asset Class | Weight | Sharpe | PF | Action |
|---|---|---|---|---|
| Equities | 40% | 5.395 | 2.90 | Scale up from ~20% |
| ETFs | 25% | 2.623 | 2.67 | Add sector rotation |
| Bonds | 15% | 0.283 | 1.50 | Lower elite_score floor |
| Crypto S-Tier | 10% | 1.024 | 30.17 | Cap at 10% (n=14 risk) |
| Crypto B-Tier | 5% | 0.269 | 2.04 | Monitor PF > 2.0 |
| Crypto A-Tier | 5% | 0.466 | 1.58 | Kill if PF < 1.3 |

Key deliverables: HRP allocator, crypto perp funding arb, forex carry sleeve, regime + correlation gates.

## Phase 3: Institutional Readiness (Weeks 9–12)

Kill-switch ladder, full PSR/DSR validation, 8 researcher personas, cost gate, go/no-go at Week 12.

---

## Per-Asset Debug & Research Protocols

### CRYPTO
- Wire `adaptive_stops.py` for ATR-based SL/TP (50.9% SL hit rate = too tight)
- Integrate Binance funding rate API (free, `/fapi/v1/fundingRate`)
- HMM regime classifier via `hmmlearn`
- Score-bin recalibration (non-monotonic: bins 0–9 outperform 20–29)

### EQUITY
- PEAD earnings drift (`earnings_calendar_fetcher.py` exists)
- Factor attribution (`factor_attribution.py` exists as sidecar)
- Sector rotation via `yfinance`

### FOREX
- **Blocker:** Fix resolver noise first (Step 0.4)
- True WR is 48.7% with PF 3.59 (not 2.5% — measurement artifact)
- G10 carry trade sleeve, COT positioning data (CFTC, free)

### COMMODITY
- Restricted to HG=F + PL=F (rest blacklisted in `COMMODITY_BLACKLIST`)
- Triple-screen rebuild, seasonal patterns, COT data

### BOND / ETF
- Lower bond elite_score floor via per-AC override
- ETF 10-day hold cap, NAV discount tracking

---

## Recommended Libraries & APIs

| Library | Purpose |
|---|---|
| `riskfolio-lib` | HRP/MVO/CVaR portfolio optimization |
| `quantstats` | Sharpe/Sortino/drawdown reporting |
| `vectorbt` | Vectorized backtesting |
| `empyrical` | PSR, DSR calculations |
| `hmmlearn` | Regime detection |
| `pyfolio` | Portfolio tearsheets |

| Free API | Data |
|---|---|
| Binance Funding Rate | 8h crypto perp funding |
| FRED | Macro: rates, yield curves |
| CFTC COT | Futures positioning |
| CryptoQuant/Glassnode | On-chain flows |
| Yahoo Finance | Already integrated |

---

## Verification

```bash
# Syntax validation
python -c "import py_compile; py_compile.compile('alpha_engine/hedge_fund_quality_gate.py', doraise=True)"
python -c "import py_compile; py_compile.compile('audit_trail/quality_gates.py', doraise=True)"
python -c "import py_compile; py_compile.compile('alpha_engine/outcome_resolver.py', doraise=True)"

# Edge verification
python tools/edge_by_asset_class.py
python tools/wr_posterior.py
python tools/dsr_audit.py
```

## Open Questions

1. **LONG_ONLY:** Disable immediately or shadow-test with `CRYPTO_SHORT_REGIME_GATE_ENABLED=1` first?
2. **enhanced_ml_A_xgboost:** Kill or keep mutating? (L806 mutation candidate, 30.8% WR LONG)
3. **Forex:** Full class suspension or just fix resolver + rely on existing per-symbol blacklists?
4. **Open PRs:** #610/#626/#654 have overlapping infra — build independently or wait for merge?
