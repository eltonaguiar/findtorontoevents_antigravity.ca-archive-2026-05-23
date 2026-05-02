# MIMO Per-Asset-Class Metrics Checklist — 2026-05-02

**Author:** Xiao Mi MIMO peer agent (relayed via orchestrator)
**Companion to:** `reports/MIMO_STRUCTURAL_INVESTIGATION_FOLLOWUP_2026_05_02.md` (PR #649)
**Status:** Theoretical checklist + audit-readiness map. Empirical verification pending (subagent).

---

## Premise

> "Dead fields are worse than no fields — they create false confidence that a metric is being tracked when it isn't."

The premise: audit what's actually populated in the JSON vs what's just a field name. Use this checklist to triage which metrics matter per asset class and which dead fields to delete.

---

## Universal metrics (all asset classes)

| Metric | Why It Matters | Check If Populated |
|---|---|---|
| **Win Rate (WR)** | Basic signal quality | ✅ Likely exists |
| **Profit Factor (PF)** | Risk-adjusted edge (avg win / avg loss) | ✅ Likely exists |
| **Forward WR** | Out-of-sample validation | ⚠️ Check fill rate — comments suggest sparse |
| **Forward Trades (n)** | Statistical significance | ⚠️ Need n>=30 for any WR claim |
| **Average PnL %** | Magnitude of edge | ✅ Likely exists |
| **Max Drawdown** | Downside risk | ⚠️ May only exist at portfolio level, not per-pick |
| **Sharpe Ratio** | Risk-adjusted return | ⚠️ Check if computed per-strategy or only portfolio |
| **Sortino Ratio** | Downside-only risk (more honest than Sharpe) | ❓ Probably missing |
| **Calmar Ratio** | Return / max drawdown | ❓ Probably missing |
| **Average Hold Time** | Capital efficiency | ⚠️ Check if entry_time is populated (14/37 missing) |
| **Slippage (realized vs signal)** | Execution quality | ❓ Almost certainly missing |
| **Liquidity (avg daily volume)** | Can you actually exit? | ❓ Almost certainly missing |

---

## CRYPTO-specific

| Metric | Why | Check |
|---|---|---|
| **Funding rate at entry** | Core carry edge signal | ❓ Check if `funding_rate_carry` strategies log this |
| **Exchange** | Venue risk, liquidity | ⚠️ `BLACKLISTED_EXCHANGES` exists but is exchange tracked per-pick? |
| **Market cap tier** | Majors vs mid vs micro behave differently | ⚠️ `SECTOR_MAP` has tiers but is it on every pick? |
| **BTC correlation at entry** | Regime filter | ❓ Missing — this is a big gap |
| **Volatility regime (ATR vs historical)** | High-vol vs low-vol behavior | ❓ Missing |
| **Time-of-day** | Crypto 24/7 but liquidity varies | ⚠️ `entry_time` sometimes missing |

---

## EQUITY-specific

| Metric | Why | Check |
|---|---|---|
| **Sector** | Concentration risk | ⚠️ `SECTOR_ETFS` exists but is sector tagged per-pick? |
| **Earnings proximity** | Binary event risk | ❓ Almost certainly missing |
| **Market cap** | Large vs small/mid behaves differently | ❓ Probably missing |
| **Beta to SPY** | Systematic risk exposure | ❓ Missing |
| **Dividend yield** | Relevant for income strategies | ❓ Check if `DIVIDEND_ARISTOCRATS` is used |
| **VIX at entry** | Regime filter | ⚠️ `MACRO_TICKERS["VIX"]` exists but is it logged per-pick? |

---

## FOREX-specific

| Metric | Why | Check |
|---|---|---|
| **Pair type (major/cross/exotic)** | Spread and liquidity vary hugely | ❓ Probably missing |
| **Carry (interest rate differential)** | Structural edge in FX | ❓ Missing |
| **Spread at entry** | Execution cost in FX is spread | ❓ Missing |
| **Session (London/NY/Asia)** | FX behavior is session-dependent | ❓ Missing |
| **DXY trend at entry** | Dollar regime filter | ❓ Missing |
| **PnL unit (decimal vs percent)** | Normalization needed | ⚠️ Fix exists in `feed_hygiene` but historical data may be dirty |

---

## COMMODITY / FUTURES-specific

| Metric | Why | Check |
|---|---|---|
| **Term structure (contango/backwardation)** | Roll yield is real edge | ❓ Missing |
| **COT positioning** | Commercial hedger signals | ❓ `bond_strategies.py` references COT but is it tracked per-pick? |
| **Seasonal pattern** | Agricultural/energy have strong seasonality | ❓ Missing |
| **Dollar correlation** | Commodities inverse to USD | ❓ Missing |
| **Roll date proximity** | Futures roll creates noise | ❓ Missing |

---

## ETF / BOND-specific

| Metric | Why | Check |
|---|---|---|
| **Underlying index** | ETF is a wrapper, what's inside? | ❓ Missing |
| **Duration (for bonds)** | Interest rate sensitivity | ❓ Check `bond_data_fred.py` |
| **Yield curve state** | Inverted vs normal changes bond behavior | ❓ Missing |
| **Tracking error** | ETF vs underlying divergence | ❓ Missing |

---

## The "0% Fill Rate" Fields You Should Kill or Fix

From the dashboard generator, these fields are tracked but **never populated**:

| Field | Status | Action |
|---|---|---|
| `ml_score` | 0% fill | Either wire from `ml_crypto_predictor` or delete the field |
| `hf_conviction_tier` | 0% fill | Compute from `trust_score` + `forward_wr`, or delete |
| `va_cohort_id` | 0% fill | Generate from strategy+asset_class hash, or delete |
| `entry_time` | 14/37 missing | `ensure_entry_time()` exists — enforce it in ALL writers |

**Dead fields are worse than no fields** — they create false confidence that a metric is being tracked when it isn't.

---

## The One Metric That Matters Most

If you had to pick **one metric per asset class** that would tell you if you have hedge-fund quality:

| Asset Class | The One Metric | Hedge-Fund Standard |
|---|---|---|
| **CRYPTO** | Forward WR on n>=50 | >= 55% |
| **EQUITY** | Information Ratio vs SPY | >= 0.5 |
| **FOREX** | Realized Sharpe (post-spread) | >= 1.5 |
| **COMMODITY/FUTURES** | Sortino Ratio | >= 2.0 |
| **ETF** | Tracking-error-adjusted return | >= benchmark + 1% |
| **BOND** | Duration-adjusted Sharpe | >= 1.0 |

If any asset class can't hit these numbers after Phase 1 fixes, that asset class doesn't have edge and should be deprioritized until a real edge is found. **Better to have 3 asset classes with proven edge than 6 asset classes with mediocre performance.**

---

## Companion docs

- `reports/MIMO_STRUCTURAL_INVESTIGATION_FOLLOWUP_2026_05_02.md` (PR #649) — the framework
- `reports/STRATEGY_DECAY_AUDIT_2026_05_02.md` (PR #650) — actioned MIMO P0
- `reports/SIGNAL_SOURCE_DISTRIBUTION_AUDIT_2026_05_02.md` (pending) — actioning MIMO P1
- `audit_trail/forward_degradation_tracker.py` — existing infra MIMO flagged

---

**Saved by:** Opus orchestrator, 2026-05-02
**Source:** MIMO peer agent (Xiao Mi) via operator chat relay
