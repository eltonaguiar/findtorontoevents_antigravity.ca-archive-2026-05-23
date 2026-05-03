# FOREX, Commodity/Futures, ETF & Bond: Underperformance Analysis & Remediation Plan

> **Date**: 2026-05-03  
> **Author**: Automated Analysis (based on 2026-04-22 diagnosis, n≈3500 closed picks)  
> **Status**: DRAFT — Pending review  
> **Severity**: 🔴 Critical — 4 of 7 asset classes effectively dead or bleeding

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Per-Class Deep Dive](#2-per-class-deep-dive)
   - [2.1 FOREX](#21-forex)
   - [2.2 COMMODITY / FUTURES](#22-commodity--futures)
   - [2.3 ETF](#23-etf)
   - [2.4 BOND](#24-bond)
3. [Remediation Plan](#3-remediation-plan)
   - [Phase 1: Quick Wins (1–2 days)](#phase-1-quick-wins-12-days)
   - [Phase 2: Emitter Pipeline (1–2 weeks)](#phase-2-emitter-pipeline-12-weeks)
   - [Phase 3: Quality & Calibration (2–4 weeks)](#phase-3-quality--calibration-24-weeks)
   - [Phase 4: Risk & Monitoring (ongoing)](#phase-4-risk--monitoring-ongoing)
4. [Implementation Details](#4-implementation-details)
5. [Risk Considerations](#5-risk-considerations)
6. [Appendix](#6-appendix)

---

## 1. Executive Summary

**Problem**: Four of seven tracked asset classes — FOREX, COMMODITY/FUTURES, ETF, and BOND — are either bleeding capital, producing negligible pick volume, or completely dead in the active book. The system is effectively a **single-asset (CRYPTO) strategy runner** with nominal but non-functional multi-asset support.

### Impact Summary

| Class | Status | Active Picks/Week | Historical WR | Root Cause Category |
|-------|--------|-------------------|---------------|---------------------|
| FOREX | ⚠️ Throttled | Low single digits | Moderate | Gate stack overcalibration |
| COMMODITY/FUTURES | 🔴 Near-zero | ~0 | — | Score floor unreachable |
| ETF | 🔴 Dead | 0 | 41.7% (n=12) | Emitter not wired |
| BOND | 🔴 Dead | 0 | — (n=12) | Emitter not wired |
| CRYPTO | ✅ Active | Dominant | 38% all / 68% last 50 | N/A |

**Key finding**: The strategies and data pipelines for ETF and BOND **already exist** in code (`etf_strategies.py`, `bond_strategies.py`, `bond_data_fred.py`) but are never scheduled into `active_picks.json`. FOREX and COMMODITY strategies emit signals but are killed by a gate stack calibrated for CRYPTO — the score booster enrichment system is crypto-only, making non-crypto score floors unreachable.

---

## 2. Per-Class Deep Dive

### 2.1 FOREX

#### Current State
- **Win Rate**: Moderate (data sparse, gate-blocked before meaningful sample)
- **Mean PnL%**: Not determinable — insufficient resolved picks post-gate
- **Profit Factor**: —
- **Active Pick Count**: Low single digits per week
- **Symbol Universe**: EURUSD, GBPUSD, USDJPY, AUDUSD, USDCAD, NZDUSD, USDCHF, EURGBP, EURJPY, GBPJPY, XAUUSD

#### Root Cause Analysis

```
Signal Generated → Score (30-45) → Score Floor (55) → KILLED
                     ↑ achievable     ↑ threshold
                     (no crypto       (raised from 40)
                      boosters)
```

**1. Score Floor Mismatch** (`audit_trail/quality_gates.py`)
- `SMART_PICKS_MIN_SCORE_FOREX = 55` (raised from 40)
- Proven strategies `forex_rsi2_mean_reversion` and `myfxbook_retail_contrarian` naturally score **30–45**
- Gap: strategies need 10–25 points they can't earn

**2. Crypto-Only Score Boosters** (`alpha_engine/` — MTF, ensemble modules)
- Multi-timeframe (MTF) confluence boosters: **guarded for crypto pairs only**
- Ensemble agreement boosters: **crypto-only symbol checks**
- Forex signals enter scoring with base score only — no enrichment path

**3. Forward WR Gate** (`audit_trail/quality_gates.py`)
- Smart layer adds forward WR ≥ 50% requirement
- Combined with trust gate + score gate = triple-kill for marginal signals
- Forward WR threshold for FOREX: 0.45 (same as crypto — too aggressive for lower-vol pairs)

**4. Copy-Trader / CTA Path Issues**
- Copy-trader sourced FOREX signals have additional trust gates
- CTA-path signals pass through commodity scoring which has even higher floors

#### Code References
| File | Function/Constant | Issue |
|------|-------------------|-------|
| `audit_trail/quality_gates.py` | `SMART_PICKS_MIN_SCORE_FOREX` | Floor=55, unreachable without boosters |
| `audit_trail/quality_gates.py` | Forward WR floor (0.45) | Too aggressive for FX |
| `alpha_engine/` (MTF module) | MTF confluence scoring | Crypto-only symbol guards |
| `alpha_engine/` (ensemble) | Ensemble agreement | Crypto-only checks |

---

### 2.2 COMMODITY / FUTURES

#### Current State
- **Win Rate**: — (effectively zero picks survive gates)
- **Mean PnL%**: —
- **Profit Factor**: —
- **Active Pick Count**: ~0
- **Sources**: CTA, multi-asset, COT (Commitment of Traders)

#### Root Cause Analysis

```
Signal Generated → Score (30-55) → Score Floor (60) → KILLED
                     ↑ achievable     ↑ threshold
                     (no crypto       (raised from 40)
                      boosters)
```

**1. Unreachable Score Floor** (`audit_trail/quality_gates.py`)
- `SMART_PICKS_MIN_SCORE_COMMODITY = 60` (raised from 40)
- `SMART_PICKS_MIN_SCORE_FUTURES = 65` (raised from 40)
- Achievable score range for commodity strategies: **30–55**
- Floor of 60 = **absolute zero** — no signal can pass
- Futures floor of 65 is even more extreme

**2. Crypto-Only Booster Contamination**
- Same issue as FOREX: MTF and ensemble boosters are crypto-guarded
- Commodity signals get zero enrichment
- Score booster architecture assumes crypto market microstructure (24/7, high vol)

**3. Symbol Blocks**
- Some commodity symbols have additional matrix blocks
- Sector concentration limits may interact with commodity sub-sectors

**4. COT Data Lag**
- COT (Commitment of Traders) data is weekly with ~3 day lag
- Signals derived from COT data are stale by the time they hit gates
- No freshness penalty or decay model for lagged inputs

#### Code References
| File | Function/Constant | Issue |
|------|-------------------|-------|
| `audit_trail/quality_gates.py` | `SMART_PICKS_MIN_SCORE_COMMODITY` | Floor=60, unreachable |
| `audit_trail/quality_gates.py` | `SMART_PICKS_MIN_SCORE_FUTURES` | Floor=65, unreachable |
| `audit_trail/quality_gates.py` | Symbol/matrix blocks | Commodity symbols blocked |
| `alpha_engine/` (MTF) | Booster enrichment | Crypto-only guards |

---

### 2.3 ETF

#### Current State
- **Win Rate**: 41.7% (5W / 7L)
- **Mean PnL%**: -11.41%
- **Profit Factor**: —
- **Active Pick Count**: **0** (dead)
- **Total Historical Trades**: 12

#### Root Cause Analysis

```
etf_strategies.py → [outputs signals] → ??? → active_picks.json
                         ↑                    ↑
                    EXISTS & WORKS        NO CRON PATH
                                          NO SCANNER HOOK
                                          NEVER MERGED
```

**1. Emitter Not Wired (Primary)**
- `alpha_engine/etf_strategies.py` contains 4 fully-implemented, academically-backed strategies:
  - **Dual Momentum** (Antonacci 2014) — absolute + relative momentum
  - **Sector Momentum** (Faber 2007) — sector rotation
  - **Risk-On/Off** — regime-based allocation
  - **Trend Following** (Kirby & Ostdiek 2012) — SMA crossover
- **None** of these have a cron job that feeds output into `active_picks.json`
- No scanner hook exists to trigger ETF signal generation

**2. Misclassification**
- SPY and QQQ were classified as stocks, not ETFs
- This means ETF-specific strategies couldn't target the most liquid ETF symbols
- Classification logic likely in data ingestion or symbol registry

**3. Score Floor** (`audit_trail/quality_gates.py`)
- `SMART_PICKS_MIN_SCORE_ETF = 60` (raised from 40)
- Forward WR floor: 0.40 (reasonable but academic strategies may not clear)
- Even if wired, strategies might still be gate-blocked

**4. Sample Size**
- n=12 historical trades is statistically meaningless
- 41.7% WR and -11.41% PnL are noise, not signal
- Cannot draw conclusions about strategy quality from this sample

#### Code References
| File | Function/Constant | Issue |
|------|-------------------|-------|
| `alpha_engine/etf_strategies.py` | `dual_momentum()`, `sector_momentum()`, `risk_on_off()`, `trend_following()` | Implemented but never called by cron |
| `audit_trail/quality_gates.py` | `SMART_PICKS_MIN_SCORE_ETF` | Floor=60 |
| Symbol registry | SPY, QQQ classification | Misclassified as stocks |
| Cron config | (missing) | No ETF scanner job |

---

### 2.4 BOND

#### Current State
- **Win Rate**: — (insufficient data)
- **Mean PnL%**: —
- **Profit Factor**: —
- **Active Pick Count**: **0** (dead)
- **Total Historical Trades**: 12

#### Root Cause Analysis

```
bond_strategies.py ──→ [signals] ──→ ??? ──→ active_picks.json
bond_data_fred.py  ──→ [FRED data] ──→ bond_strategies.py
     ↑                                    ↑
  3-tier failover                    NO CRON PATH
  10 FRED series                     NO SCANNER HOOK
  24h cache                          NEVER MERGED
```

**1. Emitter Not Wired (Primary)**
- `alpha_engine/bond_strategies.py` contains 3 strategies:
  - **Yield Momentum** — SMA20/50 + RSI on Treasury yields
  - **Duration Rotation** — TLT regime-based allocation
  - **Mean Reversion** — Bollinger + volume on bond ETFs
- `alpha_engine/bond_data_fred.py` provides robust data infrastructure:
  - 10 curated FRED series (DGS2, DGS10, DGS30, T10Y2Y, T10Y3M, inflation breakevens, credit spreads)
  - 3-tier failover: `fredapi` → `pandas_datareader` → `fredgraph` CSV scrape
  - 24-hour disk cache
- **None** of this is scheduled or merged into active picks

**2. Score Floor** (`audit_trail/quality_gates.py`)
- `SMART_PICKS_MIN_SCORE_BOND = 60` (raised from 40)
- Forward WR floor: 0.35 (lowest of all classes — already relaxed)
- Even if wired, bond strategies (typically lower vol) may struggle with 60-point floor

**3. No Historical Baseline**
- n=12 trades — can't evaluate strategy efficacy
- No backtest results documented for bond strategies
- FRED data quality is good but untested in production pipeline

#### Code References
| File | Function/Constant | Issue |
|------|-------------------|-------|
| `alpha_engine/bond_strategies.py` | `yield_momentum()`, `duration_rotation()`, `mean_reversion()` | Never called by cron |
| `alpha_engine/bond_data_fred.py` | `BondDataFetcher`, FRED series | Data exists, never consumed |
| `audit_trail/quality_gates.py` | `SMART_PICKS_MIN_SCORE_BOND` | Floor=60 |
| Cron config | (missing) | No bond scanner job |

---

## 3. Remediation Plan

### Phase Overview

```mermaid
gantt
    title Remediation Timeline
    dateFormat  YYYY-MM-DD
    section Phase 1 - Quick Wins
    Gate recalibration          :a1, 2026-05-04, 1d
    Classification fixes        :a2, after a1, 1d
    section Phase 2 - Emitter Pipeline
    Wire ETF strategies to JSON :b1, 2026-05-06, 5d
    Wire BOND strategies to JSON :b2, after b1, 5d
    Cron job creation           :b3, after b2, 2d
    section Phase 3 - Quality & Calibration
    Non-crypto score boosters   :c1, 2026-05-20, 10d
    Forward WR recalibration    :c2, after c1, 5d
    Strategy-specific gates     :c3, after c2, 5d
    section Phase 4 - Risk & Monitoring
    Banner metrics dashboard    :d1, 2026-06-05, 7d
    Regime-aware thresholds     :d2, after d1, 14d
```

---

### Phase 1: Quick Wins (1–2 days)

**Goal**: Remove silent-zero conditions. Get signals flowing to start collecting data.

#### 1.1 — Lower Score Floors

| Asset Class | Current Floor | Proposed Floor | Rationale |
|-------------|---------------|----------------|-----------|
| FOREX | 55 | 40 | Match achievable range (30–45) until boosters exist |
| COMMODITY | 60 | 40 | Same — restore original floor |
| FUTURES | 65 | 45 | Slightly above commodity (thinner market) |
| BOND | 60 | 35 | Lower vol = lower natural scores; WR floor already 0.35 |
| ETF | 60 | 40 | Match original; academic strategies need room |

**File**: `audit_trail/quality_gates.py`

```python
# BEFORE
SMART_PICKS_MIN_SCORE_FOREX = 55
SMART_PICKS_MIN_SCORE_COMMODITY = 60
SMART_PICKS_MIN_SCORE_BOND = 60
SMART_PICKS_MIN_SCORE_ETF = 60
SMART_PICKS_MIN_SCORE_FUTURES = 65

# AFTER — Phase 1: restore to achievable levels
SMART_PICKS_MIN_SCORE_FOREX = 40
SMART_PICKS_MIN_SCORE_COMMODITY = 40
SMART_PICKS_MIN_SCORE_BOND = 35
SMART_PICKS_MIN_SCORE_ETF = 40
SMART_PICKS_MIN_SCORE_FUTURES = 45
```

**Rationale**: The 40→60+ raises were premature — they were applied before non-crypto boosters existed. Restore originals, collect data, then raise based on observed score distributions.

**Tests**: Assert that known good signals (score 35–55) now pass gate for each class.

**Success Criteria**: Non-zero picks appearing in `active_picks.json` for FOREX, COMMODITY within 48 hours.

#### 1.2 — Lower Forward WR Floor for Non-Crypto

**File**: `audit_trail/quality_gates.py`

```python
# BEFORE
FORWARD_WR_FLOOR_FOREX = 0.45
FORWARD_WR_FLOOR_COMMODITY = 0.45
FORWARD_WR_FLOOR_FUTURES = 0.45

# AFTER — Phase 1: match BOND's relaxed floor
FORWARD_WR_FLOOR_FOREX = 0.38
FORWARD_WR_FLOOR_COMMODITY = 0.35
FORWARD_WR_FLOOR_FUTURES = 0.35
```

**Rationale**: Non-crypto markets are lower-volatility; a 45% forward WR is too aggressive for mean-reversion FX and commodity strategies. BOND already has 0.35 — align others.

**Tests**: Integration test with historical signals showing forward WR between 0.35–0.45 now passing.

#### 1.3 — Fix ETF Symbol Misclassification

**File**: Symbol registry / data ingestion module

```python
# Ensure these are classified as ETF, not stock
ETF_SYMBOLS = [
    "SPY", "QQQ", "IWM", "DIA",        # Broad market
    "TLT", "IEF", "SHY", "BND", "AGG",  # Bonds
    "GLD", "SLV", "USO", "DBA",         # Commodities
    "XLF", "XLE", "XLK", "XLV", "XLI", # Sectors
    "VTI", "VXUS", "EFA", "EEM",        # International
    "ARKK", "ARKG", "ARKW",             # Thematic
]

def classify_symbol(symbol: str) -> str:
    if symbol in ETF_SYMBOLS:
        return "ETF"
    # ... rest of classification
```

**Tests**: Assert `classify_symbol("SPY") == "ETF"`, `classify_symbol("QQQ") == "ETF"`.

**Success Criteria**: SPY/QQQ picks appear under ETF class, not EQUITY.

---

### Phase 2: Emitter Pipeline (1–2 weeks)

**Goal**: Wire existing strategy code into the active pick pipeline.

#### 2.1 — Create ETF Scanner Hook

**New file**: `alpha_engine/etf_scanner.py`

```python
"""
ETF Signal Scanner
Runs ETF strategies and emits picks to active_picks.json
"""
import json
from datetime import datetime
from alpha_engine.etf_strategies import (
    dual_momentum,
    sector_momentum,
    risk_on_off,
    trend_following,
)
from alpha_engine.config import (
    MAX_PICKS_PER_STRATEGY,
    ACTIVE_PICKS_PATH,
)

ETF_STRATEGIES = [
    ("etf_dual_momentum", dual_momentum),
    ("etf_sector_momentum", sector_momentum),
    ("etf_risk_on_off", risk_on_off),
    ("etf_trend_following", trend_following),
]

def run_etf_scanner():
    """Generate ETF signals and merge into active picks."""
    all_signals = []
    
    for strategy_name, strategy_fn in ETF_STRATEGIES:
        try:
            signals = strategy_fn()
            for sig in signals[:MAX_PICKS_PER_STRATEGY]:
                sig["asset_class"] = "ETF"
                sig["strategy"] = strategy_name
                sig["timestamp"] = datetime.utcnow().isoformat()
                all_signals.append(sig)
        except Exception as e:
            log.error(f"ETF strategy {strategy_name} failed: {e}")
    
    # Merge into active_picks.json
    merge_into_active_picks(all_signals, source="etf_scanner")
    
    return all_signals

if __name__ == "__main__":
    run_etf_scanner()
```

**Tests**:
- Unit: mock each strategy function, verify signals are emitted with correct fields
- Integration: run scanner, verify `active_picks.json` contains ETF-class picks

#### 2.2 — Create BOND Scanner Hook

**New file**: `alpha_engine/bond_scanner.py`

```python
"""
Bond Signal Scanner
Runs bond strategies (using FRED data) and emits picks to active_picks.json
"""
from alpha_engine.bond_strategies import (
    yield_momentum,
    duration_rotation,
    mean_reversion,
)
from alpha_engine.bond_data_fred import BondDataFetcher

BOND_STRATEGIES = [
    ("bond_yield_momentum", yield_momentum),
    ("bond_duration_rotation", duration_rotation),
    ("bond_mean_reversion", mean_reversion),
]

def run_bond_scanner():
    """Generate bond signals and merge into active picks."""
    # Pre-fetch FRED data (shared across strategies)
    fetcher = BondDataFetcher()
    fred_data = fetcher.fetch_all()
    
    all_signals = []
    for strategy_name, strategy_fn in BOND_STRATEGIES:
        try:
            signals = strategy_fn(fred_data=fred_data)
            for sig in signals[:MAX_PICKS_PER_STRATEGY]:
                sig["asset_class"] = "BOND"
                sig["strategy"] = strategy_name
                sig["timestamp"] = datetime.utcnow().isoformat()
                all_signals.append(sig)
        except Exception as e:
            log.error(f"Bond strategy {strategy_name} failed: {e}")
    
    merge_into_active_picks(all_signals, source="bond_scanner")
    return all_signals

if __name__ == "__main__":
    run_bond_scanner()
```

#### 2.3 — Cron Job Registration

**File**: Cron configuration (e.g., `crontab`, systemd timer, or scheduler config)

```bash
# ETF scanner — run daily at market open (9:35 AM ET = 13:35 UTC)
5 13 * * 1-5  cd /path/to/project && python -m alpha_engine.etf_scanner >> logs/etf_scanner.log 2>&1

# Bond scanner — run daily at 10:00 AM ET (14:00 UTC) after FRED updates
0 14 * * 1-5  cd /path/to/project && python -m alpha_engine.bond_scanner >> logs/bond_scanner.log 2>&1

# FOREX scanner — if not already scheduled, add:
30 * * * *  cd /path/to/project && python -m alpha_engine.forex_scanner >> logs/forex_scanner.log 2>&1
```

**Note**: Confirm existing FOREX scanner cron — the strategy code exists but may lack a cron trigger.

**Tests**: Verify cron jobs registered (`crontab -l`), manual run produces non-empty output.

**Success Criteria**:
- ETF: ≥5 picks/week in `active_picks.json`
- BOND: ≥3 picks/week in `active_picks.json`
- Both classes showing in audit dashboard

#### 2.4 — Direction Naming Standardization

**File**: All strategy files, quality gates

```python
# Standardize to LONG/SHORT (not BUY/SELL)
DIRECTION_LONG = "LONG"
DIRECTION_SHORT = "SHORT"

# In quality_gates.py filter logic:
VALID_DIRECTIONS = {"LONG", "SHORT"}  # NOT {"BUY", "SELL"}
```

**Rationale**: Code review (2026-04-13) found BUY vs LONG inconsistency breaking filters. Fix centrally.

---

### Phase 3: Quality & Calibration (2–4 weeks)

**Goal**: Make non-crypto asset classes self-sustaining with proper scoring.

#### 3.1 — Extend Score Boosters to Non-Crypto

**Problem**: MTF confluence and ensemble agreement boosters only work for crypto symbols. Non-crypto signals enter scoring with base score only.

**File**: `alpha_engine/` (MTF module, ensemble module)

```python
# BEFORE (crypto-only guard)
def calculate_mtf_boost(symbol, timeframe_data):
    if not is_crypto_symbol(symbol):  # ← BLOCKS ALL NON-CRYPTO
        return 0
    # ... boost calculation

# AFTER — asset-class-aware boosting
def calculate_mtf_boost(symbol, timeframe_data, asset_class):
    if asset_class == "CRYPTO":
        # Existing crypto boost logic (24/7, high-vol specific)
        return crypto_mtf_boost(symbol, timeframe_data)
    elif asset_class in ("FOREX", "COMMODITY"):
        # Session-aware boost (Asian/London/NY overlap)
        return session_aware_boost(symbol, timeframe_data)
    elif asset_class in ("ETF", "BOND"):
        # Market-hours-only boost (daily/weekly timeframes)
        return market_hours_boost(symbol, timeframe_data)
    else:
        return 0
```

**Booster Targets by Asset Class**:

| Class | Booster Type | Max Boost | Source |
|-------|-------------|-----------|--------|
| CRYPTO | MTF confluence + Ensemble | +25 pts | Existing |
| FOREX | Session overlap + Carry | +15 pts | New |
| COMMODITY | COT sentiment + Seasonal | +15 pts | New |
| ETF | Momentum alignment + Regime | +10 pts | New |
| BOND | Yield curve + Credit spread | +10 pts | New |

**Tests**: Unit tests for each booster path. Integration test showing non-crypto scores increase by expected range.

**Success Criteria**: Average score for FOREX signals increases from ~37 to ~50+. Average for BOND from ~30 to ~40+.

#### 3.2 — Forward WR Calibration Per Class

**Problem**: Forward WR threshold is one-size-fits-all (or crypto-centric).

**File**: `audit_trail/quality_gates.py`

```python
# Class-specific forward WR thresholds based on observed distributions
FORWARD_WR_THRESHOLDS = {
    "CRYPTO":     0.45,  # High vol, higher bar
    "FOREX":      0.38,  # Lower vol, mean-reversion friendly
    "COMMODITY":  0.35,  # Cyclical, COT-lagged
    "FUTURES":    0.35,
    "ETF":        0.40,  # Trend-following, moderate bar
    "BOND":       0.35,  # Already relaxed
    "EQUITY":     0.40,  # Existing
}
```

**Calibration method**: After Phase 2 produces 50+ resolved picks per class, compute empirical WR distribution and set threshold at 25th percentile.

#### 3.3 — Strategy-Specific Gate Overrides

**Problem**: All strategies within a class share the same score floor. But a proven RSI mean-reversion strategy and a nascent ML strategy have different score profiles.

**File**: `audit_trail/quality_gates.py`

```python
# Strategy-specific overrides (strategy_name → min_score)
STRATEGY_SCORE_OVERRIDES = {
    "forex_rsi2_mean_reversion": 35,       # Proven, lower floor
    "myfxbook_retail_contrarian": 35,      # Proven, lower floor
    "etf_dual_momentum": 35,               # Academic, proven
    "bond_yield_momentum": 30,             # Conservative, lower bar
    "bond_mean_reversion": 30,             # Conservative
    # New/unproven strategies use class default
}

def get_effective_min_score(strategy_name: str, asset_class: str) -> int:
    if strategy_name in STRATEGY_SCORE_OVERRIDES:
        return STRATEGY_SCORE_OVERRIDES[strategy_name]
    return CLASS_MIN_SCORES.get(asset_class, 50)
```

**Tests**: Assert proven strategies pass with scores 30–40 while unproven strategies are held to class floor.

#### 3.4 — Universal Data Validation Module

**Problem**: Code review found no universal data validation.

**New file**: `alpha_engine/data_validator.py`

```python
"""
Universal data validation for all asset classes.
Validates OHLCV, FRED data, and signal structure before scoring.
"""
from dataclasses import dataclass
from typing import Optional

@dataclass
class ValidationResult:
    valid: bool
    errors: list[str]
    warnings: list[str]

def validate_signal(signal: dict) -> ValidationResult:
    """Validate a trading signal has all required fields."""
    errors = []
    required = ["symbol", "direction", "entry_price", "stop_loss", "take_profit", "strategy"]
    for field in required:
        if field not in signal or signal[field] is None:
            errors.append(f"Missing required field: {field}")
    
    # Direction normalization
    if signal.get("direction") in ("BUY", "LONG"):
        signal["direction"] = "LONG"  # Normalize
    elif signal.get("direction") in ("SELL", "SHORT"):
        signal["direction"] = "SHORT"
    else:
        errors.append(f"Invalid direction: {signal.get('direction')}")
    
    # Price sanity
    if signal.get("stop_loss") and signal.get("entry_price"):
        if signal["direction"] == "LONG" and signal["stop_loss"] >= signal["entry_price"]:
            errors.append("LONG signal with stop_loss >= entry_price")
        if signal["direction"] == "SHORT" and signal["stop_loss"] <= signal["entry_price"]:
            errors.append("SHORT signal with stop_loss <= entry_price")
    
    return ValidationResult(valid=len(errors) == 0, errors=errors, warnings=[])

def validate_fred_data(series_id: str, data) -> ValidationResult:
    """Validate FRED data freshness and completeness."""
    errors = []
    if data is None or data.empty:
        errors.append(f"FRED series {series_id}: empty data")
    # Check staleness
    # ...
    return ValidationResult(valid=len(errors) == 0, errors=errors, warnings=[])
```

---

### Phase 4: Risk & Monitoring (ongoing)

**Goal**: Prevent regression. Surface health metrics.

#### 4.1 — Banner Metrics Dashboard

Add per-class health indicators to the audit dashboard:

| Metric | Calculation | Alert Threshold |
|--------|------------|-----------------|
| Pick Volume (7d) | Count picks per class, last 7 days | < 3 picks/class |
| Gate Pass Rate | signals_passing / signals_generated | < 10% |
| Score Distribution | Histogram of scores per class | Median < floor - 10 |
| WR (30d rolling) | Wins / Total, 30-day window | < 30% |
| PF (30d rolling) | Gross profit / Gross loss | < 1.0 |
| Regime Indicator | VIX / DXY / Yield curve state | — (display only) |

#### 4.2 — Centralized Risk Service

**Problem**: Code review found risk logic duplicated per scanner.

**New file**: `alpha_engine/risk_service.py`

```python
"""
Centralized risk management service.
Single source of truth for position sizing, exposure limits, correlation checks.
"""
from alpha_engine.config import (
    MAX_RISK_PER_TRADE,
    MAX_ALLOCATION_PER_PICK,
    MAX_TOTAL_EXPOSURE,
    MAX_CORRELATED_EXPOSURE,
    MAX_OPEN_PICKS,
    MAX_PICKS_PER_STRATEGY,
    MAX_PICKS_PER_SYMBOL,
)

class RiskService:
    def __init__(self, current_positions: list[dict]):
        self.positions = current_positions
    
    def can_open_pick(self, signal: dict) -> tuple[bool, str]:
        """Check if a new pick is allowed under risk constraints."""
        # Check total open picks
        if len(self.positions) >= MAX_OPEN_PICKS:
            return False, f"Max open picks ({MAX_OPEN_PICKS}) reached"
        
        # Check per-strategy cap
        strategy_count = sum(1 for p in self.positions 
                           if p["strategy"] == signal["strategy"])
        if strategy_count >= MAX_PICKS_PER_STRATEGY:
            return False, f"Max picks for strategy {signal['strategy']} reached"
        
        # Check per-symbol cap
        symbol_count = sum(1 for p in self.positions 
                         if p["symbol"] == signal["symbol"])
        if symbol_count >= MAX_PICKS_PER_SYMBOL:
            return False, f"Max picks for symbol {signal['symbol']} reached"
        
        # Check correlated exposure
        class_exposure = sum(p["allocation"] for p in self.positions 
                          if p["asset_class"] == signal["asset_class"])
        if class_exposure + signal.get("allocation", 0) > MAX_CORRELATED_EXPOSURE:
            return False, f"Max correlated exposure ({MAX_CORRELATED_EXPOSURE}%) for {signal['asset_class']}"
        
        return True, "OK"
```

#### 4.3 — Regime-Aware Thresholds

Adjust gates based on market regime:

```python
REGIME_MULTIPLIERS = {
    "risk_on":  {"score_floor": 0.9, "wr_floor": 0.95},   # Looser in risk-on
    "risk_off": {"score_floor": 1.1, "wr_floor": 1.05},   # Tighter in risk-off
    "neutral":  {"score_floor": 1.0, "wr_floor": 1.0},    # Baseline
}

def get_regime_adjusted_floor(base_floor: int, regime: str) -> int:
    multiplier = REGIME_MULTIPLIERS.get(regime, REGIME_MULTIPLIERS["neutral"])
    return int(base_floor * multiplier["score_floor"])
```

**Regime signals**: VIX > 25 = risk_off, DXY trend, yield curve inversion.

---

## 4. Implementation Details

### Priority Matrix

| # | Item | Phase | Effort | Impact | Files |
|---|------|-------|--------|--------|-------|
| 1 | Lower score floors | 1 | 30 min | 🔴 Critical | `quality_gates.py` |
| 2 | Fix symbol classification | 1 | 2 hrs | 🟡 High | Symbol registry |
| 3 | Lower forward WR floors | 1 | 30 min | 🟡 High | `quality_gates.py` |
| 4 | ETF scanner + cron | 2 | 1 day | 🔴 Critical | New `etf_scanner.py`, cron |
| 5 | BOND scanner + cron | 2 | 1 day | 🔴 Critical | New `bond_scanner.py`, cron |
| 6 | Direction standardization | 2 | 2 hrs | 🟡 High | All strategy files |
| 7 | Non-crypto boosters | 3 | 1 week | 🟡 High | MTF/ensemble modules |
| 8 | Strategy-specific gates | 3 | 2 days | 🟢 Medium | `quality_gates.py` |
| 9 | Data validation module | 3 | 3 days | 🟢 Medium | New `data_validator.py` |
| 10 | Risk service | 4 | 1 week | 🟢 Medium | New `risk_service.py` |
| 11 | Dashboard metrics | 4 | 1 week | 🟢 Medium | Dashboard code |
| 12 | Regime thresholds | 4 | 2 weeks | 🟢 Low | `quality_gates.py` |

### Dependency Graph

```mermaid
graph TD
    A[Phase 1: Lower Score Floors] --> D[Phase 2: ETF Scanner]
    A --> E[Phase 2: BOND Scanner]
    B[Phase 1: Fix Classification] --> D
    C[Phase 1: Lower Forward WR] --> D
    C --> E
    D --> G[Phase 3: Non-Crypto Boosters]
    E --> G
    F[Phase 2: Direction Standardization] --> G
    G --> H[Phase 3: Strategy-Specific Gates]
    G --> I[Phase 3: Data Validation]
    H --> J[Phase 4: Risk Service]
    I --> J
    J --> K[Phase 4: Dashboard Metrics]
    K --> L[Phase 4: Regime Thresholds]
```

### Cost Model Standardization

**Problem**: Slippage/commission model not uniform across backtests.

**Solution**: Add to `alpha_engine/config.py`:

```python
# Standardized cost model
COST_MODEL = {
    "CRYPTO":     {"slippage_bps": 10, "commission_bps": 10},
    "FOREX":      {"slippage_bps": 2,  "commission_bps": 0},   # Spread-based
    "COMMODITY":  {"slippage_bps": 5,  "commission_bps": 2},
    "FUTURES":    {"slippage_bps": 3,  "commission_bps": 1.5},
    "ETF":        {"slippage_bps": 1,  "commission_bps": 0},   # Commission-free brokers
    "BOND":       {"slippage_bps": 3,  "commission_bps": 1},
    "EQUITY":     {"slippage_bps": 2,  "commission_bps": 0},
}

def apply_cost_model(gross_pnl_pct: float, asset_class: str) -> float:
    costs = COST_MODEL.get(asset_class, COST_MODEL["EQUITY"])
    total_cost_bps = costs["slippage_bps"] + costs["commission_bps"]
    return gross_pnl_pct - (total_cost_bps / 10000 * 2)  # Round-trip
```

---

## 5. Risk Considerations

### What Could Go Wrong

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Lowered floors admit junk signals | Medium | Medium | Monitor WR closely; set auto-rollback if WR < 25% after 50 picks |
| ETF/BOND strategies perform poorly live | Medium | Low | Paper-trade first 2 weeks; kill switch per class |
| FRED data outage | Low | Medium | 3-tier failover already built; add alerting on cache staleness > 48h |
| Score booster gaming | Low | High | Cap total boost per signal; monitor boost distribution |
| Correlation spike across classes | Medium | High | Risk service enforces MAX_CORRELATED_EXPOSURE; regime detection tightens floors |
| Direction naming fix breaks existing picks | Low | Medium | Migration script to normalize existing DB records |

### Guardrails

1. **Auto-rollback**: If any class WR drops below 25% after 50+ resolved picks, automatically revert to previous floor
2. **Paper-trade period**: ETF and BOND classes run in paper mode for 2 weeks before real capital
3. **Exposure caps remain**: MAX_TOTAL_EXPOSURE=80%, MAX_CORRELATED_EXPOSURE=40% per class — these don't change
4. **Per-class kill switch**: Ability to disable any asset class independently via config flag
5. **Stale data alert**: If FRED cache > 48h old, halt bond signal generation and alert

### Regression Prevention

- **Unit tests** for each gate change (assert known-good signals pass)
- **Integration tests** for scanner → active_picks.json pipeline
- **Monitoring**: Daily automated check of pick volume per class, alert if any class produces 0 picks for 3+ consecutive days

---

## 6. Appendix

### A. FRED Series for Bond Strategies

| Series ID | Description | Frequency | Used By |
|-----------|-------------|-----------|---------|
| DGS2 | 2-Year Treasury Constant Maturity Rate | Daily | Yield Momentum |
| DGS10 | 10-Year Treasury Constant Maturity Rate | Daily | Yield Momentum, Duration Rotation |
| DGS30 | 30-Year Treasury Constant Maturity Rate | Daily | Yield Momentum |
| T10Y2Y | 10Y-2Y Spread (Yield Curve) | Daily | Duration Rotation, Regime |
| T10Y3M | 10Y-3M Spread | Daily | Regime detection |
| DFII10 | 10-Year TIPS (Real Yield) | Daily | Inflation expectations |
| T5YIE | 5-Year Breakeven Inflation Rate | Daily | Inflation regime |
| T10YIE | 10-Year Breakeven Inflation Rate | Daily | Inflation regime |
| BAMLC0A0CM | ICE BofA US Corp Index OAS (Credit Spread) | Daily | Credit regime |
| DCOILWTICO | WTI Crude Oil | Daily | Macro context |

**Data fetcher**: `alpha_engine/bond_data_fred.py` — `BondDataFetcher` class  
**Failover**: `fredapi` → `pandas_datareader` → `fredgraph` CSV scrape  
**Cache**: 24-hour disk cache at `~/.cache/fred/`

### B. ETF Symbol Universe

#### Core (High Liquidity)
| Symbol | Category | AUM (approx) |
|--------|----------|---------------|
| SPY | S&P 500 | $500B+ |
| QQQ | Nasdaq 100 | $250B+ |
| IWM | Russell 2000 | $60B+ |
| DIA | Dow 30 | $30B+ |
| VTI | Total US Market | $350B+ |

#### Fixed Income
| Symbol | Category |
|--------|----------|
| TLT | 20+ Year Treasury |
| IEF | 7-10 Year Treasury |
| SHY | 1-3 Year Treasury |
| BND | Total Bond Market |
| AGG | US Aggregate Bond |
| LQD | Investment Grade Corp |
| HYG | High Yield Corp |
| TIP | TIPS |

#### Commodities
| Symbol | Category |
|--------|----------|
| GLD | Gold |
| SLV | Silver |
| USO | Oil |
| DBA | Agriculture |
| PDBC | Commodities Broad |

#### Sectors (SPDR)
| Symbol | Sector |
|--------|--------|
| XLF | Financials |
| XLE | Energy |
| XLK | Technology |
| XLV | Healthcare |
| XLI | Industrials |
| XLP | Consumer Staples |
| XLY | Consumer Discretionary |
| XLU | Utilities |
| XLB | Materials |
| XLRE | Real Estate |
| XLC | Communication Services |

#### International
| Symbol | Category |
|--------|----------|
| VXUS | Total International |
| EFA | Developed ex-US |
| EEM | Emerging Markets |
| VWO | Emerging Markets |
| FXI | China Large Cap |

### C. FOREX Pair Exception Registry

| Pair | Spread Category | Session Sensitivity | Notes |
|------|-----------------|---------------------|-------|
| EURUSD | Tight | All sessions | Most liquid, lowest cost |
| GBPUSD | Tight | London/NY | Brexit event risk |
| USDJPY | Tight | Asian/London | BOJ intervention risk |
| AUDUSD | Medium | Asian | Commodity-linked |
| USDCAD | Medium | NY | Oil correlation |
| NZDUSD | Medium | Asian | Dairy commodity link |
| USDCHF | Tight | London | Safe-haven flows |
| EURGBP | Medium | London | Low volatility, range-bound |
| EURJPY | Wide | Asian/London | Cross-pair, higher vol |
| GBPJPY | Wide | London | "Dragon" — highest vol G7 |
| XAUUSD | Wide | London/NY | Gold — commodity-forex hybrid |

**Special handling for XAUUSD**: Classify as FOREX for signal generation but apply COMMODITY cost model. Use commodity session awareness (London AM/PM fix).

### D. Score Distribution Targets (Post-Remediation)

| Class | Current Median | Target Median | Target P25 | Target P75 |
|-------|---------------|---------------|------------|------------|
| CRYPTO | ~55 | 55 | 45 | 70 |
| FOREX | ~37 | 48 | 38 | 58 |
| COMMODITY | ~35 | 45 | 35 | 55 |
| FUTURES | ~32 | 42 | 32 | 52 |
| ETF | N/A | 45 | 35 | 55 |
| BOND | N/A | 40 | 30 | 50 |

### E. Testing Checklist

- [ ] Unit: `quality_gates.py` — assert new floors applied correctly
- [ ] Unit: `data_validator.py` — assert direction normalization BUY→LONG, SELL→SHORT
- [ ] Unit: `etf_scanner.py` — mock strategies, verify output structure
- [ ] Unit: `bond_scanner.py` — mock strategies + FRED data, verify output
- [ ] Integration: ETF scanner → `active_picks.json` → quality gates pass
- [ ] Integration: BOND scanner → `active_picks.json` → quality gates pass
- [ ] Integration: FOREX signals with score 40–55 now pass gates
- [ ] Integration: COMMODITY signals with score 40–55 now pass gates
- [ ] Regression: CRYPTO picks unaffected by gate changes
- [ ] Regression: Existing active picks not corrupted by direction normalization
- [ ] E2E: Full pipeline from signal → scoring → JSON → dashboard for each class

---

## Change Log

| Date | Author | Change |
|------|--------|--------|
| 2026-05-03 | Analysis | Initial draft |

---

*This document should be reviewed and updated after each phase completion. Target: full remediation by 2026-06-15.*
