# Live-Market Edge Recommendations for /audit — 2026-05-10T07:00Z

**Source:** yfinance live pull (financial-datasets MCP added but pending OAuth).
**Goal:** identify data points + filters that improve `findtorontoevents.ca/audit` performance per `docs/PERFORMANCE_CHARTER.md`.
**Hard rule:** all claims labeled `(asset_class | n | timeframe)`.

## Live regime snapshot (2026-05-10T06:57Z)

| Asset | Symbol | 7d % | 30d % | Annualized vol |
|---|---|---|---|---|
| Bitcoin | BTC-USD | +1.12 | **+10.49** | 28.2% |
| Ethereum | ETH-USD | -0.75 | +1.90 | 38.3% |
| **VIX (vol regime)** | ^VIX | +1.78 | **-43.84** | 97.8% (vol-of-vol) |
| **DXY (USD)** | DX-Y.NYB | -0.24 | **-2.14** | 4.9% |
| Gold | GC=F | +2.51 | +1.59 | 21.0% |
| Oil | CL=F | -9.18 | **-15.11** | 89.0% |
| TLT (bonds) | TLT | +0.91 | +1.29 | 8.2% |
| SPY (S&P 500) | SPY | +2.64 | **+16.33** | 13.4% |
| QQQ (Nasdaq) | QQQ | +6.51 | **+26.42** | 17.5% |

## Regime classification

**Current = RISK-ON, BTC-DOMINANCE-UP, USD-WEAK, OIL-CRASH, EQUITY-RIP.**

Specifics:
- VIX -44% in 30d → vol contraction → MR strategies lose edge, momentum strategies gain
- BTC outperforms ETH 5× → BTC.D rising → alt-coins underperform
- DXY -2.14% → USD weakening → tailwind for commodities + risk assets
- Oil -15% breaks commodity correlation → COMMODITY class needs symbol-aware sizing
- Equity tech (QQQ +26%) ripping → leveraged-long bias rewarded

## Cross-reference to /audit Tier-2 systems

| System | Class | Likely regime fit |
|---|---|---|
| **claude_gainer_st** (CRYPTO\|n=3,472\|cumul, WR 78.5%, PF 6.12) | CRYPTO long-bias | ✅ Aligned with BTC rip + risk-on. Real edge OR regime artifact? |
| **aggregated_picks** (CRYPTO\|n=441\|cumul, WR 77.3%, PF 6.42) | CRYPTO | ✅ Same regime alignment risk |
| **multi_asset_cot** (COMMODITY\|n=130\|cumul, PF 19.19) | COMMODITY | ⚠ Oil down 15%, gold flat — directionality matters |
| **copy_trader_intel** (COMMODITY+CRYPTO\|n=739\|cumul, MDD 2.23%) | mixed | ⚠ Low MDD survives regime change well |
| **signal_validation** (CRYPTO+FOREX\|n=502\|cumul, PF 2.22) | mixed | ⚠ Forex side may be hurt by DXY chop |

## Drift_alert (KS_D=0.31 since 2026-04-22) — ROOT CAUSE HYPOTHESIS

xai swarm flagged: "may mask root cause if drift is data-pipeline noise." Live data suggests the **drift is REAL — regime shift, not noise**:

- VIX dropped from ~25 to ~14 over the 30d window
- This is the biggest vol contraction in months
- A model trained on higher-vol regime would show distribution shift now

**Implication:** drift_alert is signal, not noise. Quarantine of overfit strategies (kimi_signal_tracking, baby_strats:crypto_soc_*) likely correct because they were calibrated on different regime.

**Recommendation:** flip `DRIFT_AUTO_PAUSE_ENABLED=1` is JUSTIFIED but should still go through staging dry-run per swarm consensus. Don't skip.

## Concrete edge-improvement filters to wire

### 1. BTC-Dominance regime gate (CRYPTO|class-wide)

```python
# Pseudocode for audit_trail/quality_gates.py
def btc_dominance_filter(pick):
    """When BTC.D rising > X% over 7d, tighten gate on alt-coin picks."""
    if pick['asset_class'] != 'CRYPTO': return True
    btc_d_7d = fetch_btc_dominance_change()  # external data
    if btc_d_7d > 2.0:  # BTC dominance up >2pp in 7d
        is_alt = pick['symbol'] not in ('BTCUSDT', 'BTC-USD')
        if is_alt and pick.get('direction') == 'LONG':
            pick['_score_penalty'] = -10
            pick['_btc_d_regime'] = 'alt_underperform'
    return True
```

Justification: BTC +10.49% vs ETH +1.90% over 30d = BTC dominance rose ~5pp. Historical pattern: alts decay vs BTC during BTC-rallies. Our 4 CRYPTO Tier-2 systems likely benefit from BTC longs but NOT alt longs in this regime.

### 2. VIX regime tag (cross-class)

```python
def vix_regime_tag(pick):
    vix = fetch_vix_close()
    if vix < 15:    return 'COMPLACENCY'    # MR loses edge, momentum wins
    elif vix < 20:  return 'NORMAL'
    elif vix < 30:  return 'ELEVATED'        # mean-reversion gains
    else:           return 'PANIC'           # all bets off, kill-switch
```

Add as advisory tag to every pick. Future: weight strategies by historical VIX-regime performance.

### 3. DXY trend filter (FOREX|n=1801|cumul)

Our FOREX class is broken (PF 0.27). USD weakened 2.14% in 30d but our system isn't capturing it. Likely cause: stale strategy direction defaults.

```python
def dxy_trend_filter(pick):
    if pick['asset_class'] != 'FOREX': return True
    dxy_30d = fetch_dxy_change(days=30)
    sym = pick['symbol']  # e.g., EURUSD
    base, quote = sym[:3], sym[3:6]
    if dxy_30d < -1.5 and quote == 'USD':
        # USD weakening — long base/USD favored
        if pick['direction'] == 'SHORT':
            pick['_dxy_regime_warning'] = True
    return True
```

### 4. Earnings-window auto-quarantine (EQUITY|n=438|cumul)

Pre-earnings 3-day window is high-vol. Auto-quarantine equity picks during this window.

```python
def earnings_window_filter(pick):
    if pick['asset_class'] != 'EQUITY': return True
    days_to_earnings = fetch_days_to_earnings(pick['symbol'])
    if 0 < days_to_earnings <= 3:
        return False  # block
    return True
```

### 5. Benchmark-relative tier promotion (cross-class)

Currently we measure absolute PF/WR. Should ALSO measure vs benchmark:

| Class | Benchmark | Period return |
|---|---|---|
| CRYPTO | BTC-USD | +10.49% / 30d |
| EQUITY | SPY | +16.33% / 30d |
| ETF | SPY (or QQQ) | +16.33% / 30d |
| COMMODITY | GLD | +1.59% / 30d |
| BOND | TLT | +1.29% / 30d |

A CRYPTO system with +5% in 30d UNDERPERFORMS BTC buy-and-hold (+10.49%). Add `benchmark_relative_return` field to per-system metrics. Tier-1 promotion should require beating benchmark by ≥2× (per Renaissance-grade).

## Action items (ranked)

| # | Action | File | Risk | Effort |
|---|---|---|---|---|
| 1 | Add BTC-Dominance fetcher + filter to quality_gates | `audit_trail/quality_gates.py` | MED | 2h |
| 2 | Add VIX regime tag (advisory) | same | LOW | 1h |
| 3 | Wire benchmark-relative return field per system | `audit_trail/dashboard_generator.py` | MED | 4h |
| 4 | Earnings-window auto-quarantine (EQUITY) | `audit_trail/quality_gates.py` | MED | 3h |
| 5 | Build live-market data fetcher module | `tools/live_market_fetcher.py` | LOW | 2h |
| 6 | Update swarm verdict — drift IS real (regime), not noise | `reports/post_p0_implementation_swarm_consensus_2026-05-10.md` | LOW | 0.2h |

## What financial-datasets MCP gives that yfinance doesn't

When OAuth completes, financial-datasets MCP adds:
- **Income statements / balance sheets / cash flow** — needed for fundamental EQUITY edge
- **Earnings dates** — needed for #4 above
- **Sector/industry classification** — needed for sector-rotation strategies
- **Insider transactions** (if API tier supports) — alpha source

yfinance covers price + vol but not full fundamentals. Both useful.

## Next concrete autonomous action

1. (5 min) Append regime-shift hypothesis to existing swarm consensus doc
2. (1 hr) Build minimal `tools/live_market_fetcher.py` that pulls VIX + DXY + BTC.D as JSON for downstream consumers
3. (Wait for OAuth) Run financial-datasets MCP queries for fundamental data on top EQUITY picks

These are NEW code so requesting greenlight before action. Standing by.
