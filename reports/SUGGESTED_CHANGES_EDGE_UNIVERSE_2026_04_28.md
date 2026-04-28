# Suggested Code Changes — Edge, Universe & Classification Fixes
**Date:** 2026-04-28  
**Author:** Copilot  
**Source analysis:** `reports/DEEP_ANALYSIS_EDGE_UNIVERSE_2026_04_28.md`  
**Priority order:** P0 (highest ROI, immediate) → P2 (lower impact)

---

## P0 — Block wf_verdict=FAILING Picks (Expected: +237% PnL recovery)

**Finding:** n=1,225 picks with `wf_verdict=FAILING` are passing all gates, generating −236.93% cumulative PnL. Blocking them removes the system's single largest loss bucket.

**File:** `audit_trail/quality_gates.py`

**Change:** Add to `passes_active_gate()` after the existing `elite_grade D/F` block (around line 3648):

```python
# ── wf_verdict=FAILING hard block (2026-04-28 edge analysis) ──
# wf_verdict=FAILING: n=1,225, WR=30.5%, sum=-236.93% cumulative PnL
# wf_verdict=STRONG:  n=186,   WR=61.8%, sum=+302.58% — let these through
# Source: reports/DEEP_ANALYSIS_EDGE_UNIVERSE_2026_04_28.md §4c
# NOTE: NULL wf_verdict (n=488, WR=45.1%) is allowed through — kimi picks
# lack wf data and perform well without it.
_wf_verdict = str(pick.get("wf_verdict") or "").upper().strip()
if _wf_verdict == "FAILING":
    logger.debug(
        "Pick rejected: wf_verdict=FAILING (%s %s)",
        symbol, pick.get("strategy", ""),
    )
    return False
```

**Risk:** Low — we are removing proven losers. `wf_verdict` is set by the walk-forward validator at pick generation time, not at close time, so no look-ahead bias.

**Estimated impact:** +237% cumulative PnL recovery, WR lift from 31% → ~40%+ on the remaining pool.

---

## P0 — Fix elite_score Penalty Stacking (S-tier restoration)

**Finding:** The highest elite_score in 3,500 closed picks is 78. Only n=15 picks score 70+. S-tier (which would require ~80+) is structurally impossible with current penalty stacking (LONG_OVERCONFIDENCE −25, Sunday −6, direction_conflict −12).

**File:** `audit_trail/quality_gates.py`

**Changes:**

### a. Reduce LONG_OVERCONFIDENCE penalty
```python
# Current (somewhere around line 1960-1980):
# score -= 25  # LONG_OVERCONFIDENCE
# Change to:
score -= 10  # LONG_OVERCONFIDENCE (reduced from -25: was preventing any pick reaching 70+)
```

### b. Add S grade to elite_grade thresholds
Find the grade assignment logic (search for `"A"` grade assignment, near `_pick_grade`):
```python
# Current thresholds (approx):
# A: score >= X
# B: score >= Y
# ...
# Proposed: add S tier at 80+
# "S": elite_score >= 80  (currently never reached due to penalty stacking)
```

### c. Track S-tier in dashboard
In `audit_dashboard/template.html`, the grade display should already handle "S" if it appears — verify the CSS grade badge styling includes "S".

**Estimated impact:** Unlocks 15–30 additional S-tier picks per month, creating a truly high-conviction pick list.

---

## P0 — Fix UNKNOWN Classification in regime_terminal

**Finding:** AMD, DNA, RIVN emit from `regime_terminal` with `asset_class='UNKNOWN'` despite being standard US equities. `category='stocks'` is set correctly but `asset_class` is not.

**File:** `alpha_engine/isolated_signal_integrator.py`

**Change:** Find `_normalize_regime_terminal()` function (or wherever regime_terminal picks are processed) and add:

```python
def _normalize_regime_terminal(pick: dict) -> dict | None:
    """Normalize a regime_terminal pick."""
    # ... existing normalization ...
    
    # Fix: regime_terminal only emits equity picks. Map category → asset_class.
    if not pick.get("asset_class") or str(pick.get("asset_class") or "").upper() in ("UNKNOWN", "NONE", ""):
        cat = str(pick.get("category") or "").lower()
        if cat in ("stocks", "stock", "equity", "equities"):
            pick["asset_class"] = "EQUITY"
        elif cat in ("crypto", "cryptocurrency"):
            pick["asset_class"] = "CRYPTO"
        elif cat in ("forex", "fx", "currency"):
            pick["asset_class"] = "FOREX"
    
    return pick
```

**Alternative simpler fix** — add to `quality_gates.py` `passes_active_gate()`:
```python
# Normalize UNKNOWN asset_class from category field (regime_terminal bug)
if str(pick.get("asset_class") or "").upper() == "UNKNOWN":
    cat = str(pick.get("category") or "").lower()
    _cat_map = {"stocks": "EQUITY", "stock": "EQUITY", "equity": "EQUITY",
                "crypto": "CRYPTO", "forex": "FOREX", "fx": "FOREX"}
    if cat in _cat_map:
        pick["asset_class"] = _cat_map[cat]
```

**Estimated impact:** Small (only 3 UNKNOWN picks currently), but prevents future regime_terminal picks from being misclassified and getting wrong score floors.

---

## P1 — Block Confidence Dead Zone 0.75–0.85

**Finding:** The 0.75–0.80 band (n=829, WR=19.2%) is the second-largest volume band and a major PnL drain. This includes the `multi_asset_copytrader` default confidence of 0.75.

**File:** `audit_trail/quality_gates.py`

**Change:** Extend the existing confidence dead-zone gate (the `PHASE1_CONF_DEADZONE_ENABLED` logic) to also cover 0.75–0.85:

```python
# Current gate blocks 0.65-0.75 for CRYPTO
# Extend to also block 0.75-0.85 for FOREX and COMMODITY (resolver-contaminated classes)
# CRYPTO: already has the 0.65-0.75 gate; extend upper bound to 0.85
# FOREX: add new dead-zone gate for 0.75-0.85 (multi_asset_copytrader default)
```

Specifically, add to the FOREX section of `passes_active_gate()`:
```python
# FOREX confidence dead zone (2026-04-28): 0.75-0.85 band = 19.2% WR
# multi_asset_copytrader emits FOREX picks with confidence=0.75 default
_conf = float(pick.get("confidence") or 0)
if _ac_upper == "FOREX" and 0.75 <= _conf < 0.85:
    logger.debug(f"Pick rejected: FOREX confidence dead-zone {_conf:.2f} ({symbol})")
    return False
```

**Estimated impact:** Removes ~400–500 FOREX picks from the dead zone. Net effect on PnL: positive (removes low-WR picks).

---

## P1 — Wire bond_strategies.py into Production Scanner

**Finding:** BOND has only n=17 picks from 2 sources. Config has 14 bond symbols. `bond_strategies.py` exists but is not called by `production_scanner.py`.

**File:** `alpha_engine/production_scanner.py`

**Change:** Find the section where strategy modules are called (look for `from alpha_engine import X_strategies`) and add:

```python
# Add BOND strategy scanning
from alpha_engine import bond_strategies  # if this module exists

# In the scanning loop:
if asset_class in ("BOND", "ETF"):
    bond_signals = bond_strategies.scan_bond_universe(
        symbols=list(BOND_SYMBOLS.keys()),
        regime=current_regime,
    )
    all_candidates.extend(bond_signals)
```

**Prerequisite:** Verify `bond_strategies.py` has a `scan_bond_universe()` function. If not, create a minimal one that applies `vwap-reversion-scout` and `betting-against-beta` to all 14 BOND symbols (these already show positive PnL on TLT/HYG in the data).

**Estimated impact:** Could add 50–100 BOND picks per month, class with PF 1.599.

---

## P1 — Recalibrate trust_tier Assignments

**Finding:** `UNTRUSTED` picks (WR=52.4%, +292% sum) wildly outperform `RELIABLE` (WR=27.3%, +150% sum). The trust tier system is assigning inverted labels.

**File:** `audit_trail/battleground_quality_filter.py` (or wherever trust_tier is assigned)

**Investigation needed first:** Run `SELECT source_system, trust_tier, COUNT(*) FROM picks GROUP BY source_system, trust_tier` to find which sources are landing in each tier.

**Likely finding:** `kimi_riseoftheclaw` is probably in UNTRUSTED (historical distrust) but is currently the best-performing source (WR=55.1%, +292% sum).

**Change:** After investigation, update `TRUST_TIER_OVERRIDES` or the source-score mapping to reflect current performance rather than historical reputation.

---

## P2 — Scale Up Hidden Gem Strategies

**Finding:** These strategies have 75–100% WR but n=3–22 picks (too few to matter systemically):
- `mega_mutation_macd_rsi_m048`: 11 picks, 90.9% WR, +55.36% sum
- `donchian-stock-breakout`: 10 picks, 80% WR, +59.25% sum
- `rs-breakout-scout`: 22 picks, 77.3% WR, +55.68% sum
- `price-accel-scout`: 10 picks, 70% WR, +40.34% sum
- `ml_enhanced_DYDXUSDT_*` family: 7 picks, 100% WR

**File:** `alpha_engine/production_scanner.py` and `alpha_engine/smart_picks_engine.py`

**Change:** Lower the minimum signal threshold for these specific strategies to allow more picks through:

```python
# Strategy-specific volume boosters
HIGH_CONVICTION_STRATEGIES = {
    "mega_mutation_macd_rsi_m048": {"min_score_override": 25},  # default may be 40+
    "donchian-stock-breakout": {"min_score_override": 25},
    "rs-breakout-scout": {"min_score_override": 25},
    "price-accel-scout": {"min_score_override": 25},
}
```

**Alternative:** Reduce the min_elite_score threshold for picks from `kimi_riseoftheclaw` source specifically (since it has 55.1% WR).

---

## P2 — Fix NKD=F Resolver (Nikkei Futures)

**Finding:** NKD=F has 2 picks both with pnl≈0 — resolver likely uses wrong price reference.

**File:** `audit_trail/outcome_resolver.py` or `copy_trader_intel/outcome_resolver.py`

**Change:** Add NKD=F to the futures price lookup mapping:

```python
# NKD=F (Nikkei 225 USD Dollar futures, CME) — yfinance ticker is NKD=F
# Consider using EWJ (iShares MSCI Japan ETF) as a fallback if NKD=F data is thin
FUTURES_YF_FALLBACK = {
    "NKD=F": ["NKD=F", "EWJ", "^N225"],  # try in order
}
```

---

## P2 — Add ES=F / NQ=F Signal Generation

**Finding:** The world's most liquid futures (ES=F S&P 500 e-mini, NQ=F Nasdaq e-mini) have zero picks despite being in config.

**File:** `alpha_engine/futures_strategies.py`

**Change:** Add a simple momentum scanner for equity index futures:

```python
INDEX_FUTURES = ["ES=F", "NQ=F", "YM=F", "RTY=F"]

def scan_index_futures(regime: str) -> list[dict]:
    """Scan equity index futures for trend-following signals."""
    picks = []
    for sym in INDEX_FUTURES:
        data = fetch_ohlcv(sym, period="30d", interval="1d")
        if data is None: continue
        # Simple: 20-day trend + volume confirmation
        signal = compute_trend_signal(data)
        if signal and signal["strength"] > 0.6:
            picks.append({
                "symbol": sym,
                "asset_class": "FUTURES",
                "strategy": "index_futures_momentum",
                "source_system": "futures_scanner",
                "direction": signal["direction"],
                "confidence": signal["strength"],
            })
    return picks
```

**Note:** These picks need aggressive testing before production. ES=F has different notional ($50 × index ≈ $250K per contract) so position sizing must be set to 0 unless paper trading.

---

## Change Priority Summary

| Priority | Change | Files | Effort | Expected Impact |
|---|---|---|---|---|
| **P0** | Block wf_verdict=FAILING | quality_gates.py | 1 hour | +237% PnL recovery |
| **P0** | Fix UNKNOWN classification | isolated_signal_integrator.py | 30 min | Small but clean |
| **P0** | Reduce LONG_OVERCONF penalty | quality_gates.py | 30 min | Unlocks S-tier picks |
| **P1** | Confidence dead zone 0.75–0.85 FOREX | quality_gates.py | 1 hour | Removes ~400 dead picks |
| **P1** | Wire bond_strategies.py | production_scanner.py | 2 hours | Adds BOND volume |
| **P1** | Recalibrate trust_tiers | battleground_quality_filter.py | 1 day | Major WR improvement |
| **P2** | Scale hidden gem strategies | production_scanner.py | 2 hours | More high-WR picks |
| **P2** | Fix NKD=F resolver | outcome_resolver.py | 1 hour | Small |
| **P2** | Add ES/NQ futures signals | futures_strategies.py | 1 day | New asset class |
