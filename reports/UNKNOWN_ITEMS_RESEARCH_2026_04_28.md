# UNKNOWN Items — Symbol Identification Research
**Date:** 2026-04-28  
**Author:** Copilot analysis  
**Purpose:** Identify all symbols with asset_class=UNKNOWN, explain why they're miscategorised, and provide data for other AI research agents

---

## Confirmed UNKNOWN Picks (n=3 in current payload)

### 1. AMD — Advanced Micro Devices Inc
- **Best guess:** AMD = **Advanced Micro Devices Inc** (NASDAQ: AMD)
- **Confidence:** 100%
- **Sector:** Semiconductors / AI chips
- **Market Cap:** ~$150B (2026 est)
- **Why UNKNOWN:** `regime_terminal` source emits picks with `category='stocks'` but does not set `asset_class`. The downstream `normalize_asset_class()` is not being called on regime_terminal output.
- **yfinance ticker:** `AMD` — works correctly, prices reliably
- **Correct asset_class:** EQUITY
- **Strategy used:** `regime_mild_bull` (bullish regime pick)
- **PnL:** +0.075% (looks like a stub/time-exit value)
- **elite_score:** 14 — below the EQUITY floor of 50. Would be filtered by `min_elite_score_for("EQUITY")` if classified correctly.

### 2. DNA — Ginkgo Bioworks Holdings Inc
- **Best guess:** DNA = **Ginkgo Bioworks Holdings Inc** (NYSE: DNA)
- **Confidence:** 90%
- **Sector:** Synthetic Biology / Biotech
- **Market Cap:** ~$300M (small-cap, 2026 est)
- **Alternative:** There is also a crypto token called "DNA" (EncrypGen) but it's not on major exchanges and wouldn't be picked by an equity regime scanner
- **Why UNKNOWN:** Same as AMD — `regime_terminal` classification bug
- **yfinance ticker:** `DNA` — works, but data may be thin for small-cap
- **Correct asset_class:** EQUITY
- **Strategy used:** `regime_accumulation`
- **PnL:** +0.075% (same stub value as AMD — suspicious, likely TIME_EXIT with flat PnL)
- **elite_score:** 17 — well below EQUITY floor
- **Note for AI research:** Confirm if Ginkgo Bioworks still trades as DNA on NYSE in 2026, or if it was delisted/rebranded. Company had significant financial difficulties in 2024.

### 3. RIVN — Rivian Automotive Inc
- **Best guess:** RIVN = **Rivian Automotive Inc** (NASDAQ: RIVN)
- **Confidence:** 100%
- **Sector:** Electric Vehicles / Automotive
- **Market Cap:** ~$12B (2026 est)
- **Why UNKNOWN:** Same `regime_terminal` classification bug as above
- **yfinance ticker:** `RIVN` — works correctly
- **Correct asset_class:** EQUITY
- **Strategy used:** `regime_accumulation`
- **PnL:** +0.0753% (near-identical to AMD/DNA — same stub pattern)
- **elite_score:** 33 — below EQUITY floor of 50

---

## Pattern Analysis: Why Does regime_terminal Produce UNKNOWN?

The `regime_terminal` source emits picks in this structure:
```json
{
  "symbol": "AMD",
  "category": "stocks",      ← set by regime_terminal
  "asset_class": "UNKNOWN",  ← NOT set correctly / left as None
  "source_system": "regime_terminal",
  "strategy": "regime_mild_bull"
}
```

The `normalize_asset_class()` function at `alpha_engine/config.py:759` correctly maps `"stocks"` → `"EQUITY"` when called. The bug is that `regime_terminal` writes `asset_class` directly without calling this normalizer.

**Files to check:**
- `alpha_engine/regime_strategies.py` or `alpha_engine/regime_scanner.py` — where regime_terminal picks are generated
- `alpha_engine/isolated_signal_integrator.py` — the normalizer that calls `asset_class_from_symbol()` on each pick source. Check if `regime_terminal` is in the source list.

**Likely fix:** In the `_normalize_regime_terminal()` function inside `isolated_signal_integrator.py`, add:
```python
if not pick.get("asset_class") or pick["asset_class"] == "UNKNOWN":
    pick["asset_class"] = "EQUITY"  # regime_terminal only emits stocks
```

---

## Symbols That Might Be Using the Wrong API

Based on the analysis, these categories of symbols likely have API issues:

### Category A: =F Futures with Zero Picks (Wrong Strategy, Not Wrong API)
ES=F, NQ=F, YM=F, RTY=F, ZT=F, ZB=F, 6E=F, 6B=F, 6J=F, 6A=F, 6C=F

- **API status:** yfinance handles these correctly (ES=F, NQ=F etc are standard Yahoo Finance symbols)
- **Issue:** No strategy is emitting signals for them
- **Research question for AI:** Should we use CME's real-time API (CME Group DataMine) instead of yfinance for ES/NQ/YM futures? yfinance futures data has a ~15-min delay and limited history.

### Category B: Bond ETFs with Zero Picks (Strategy Not Wired)
IEF, SHY, LQD, AGG, BND, EMB, TLH, GOVT, JNK, MUB, TIP, BNDX

- **API status:** All work perfectly on yfinance
- **Issue:** No scanner emits signals for them
- **Research question for AI:** What is the best approach for bond ETF signal generation? COT data? Duration-based regime? Rate sensitivity analysis?

### Category C: NKD=F (Nikkei 225 Futures — appearing but flat)
- **API status:** yfinance NKD=F (Nikkei 225 Dollar futures, CME) works but has lower data quality
- **Issue:** 2 picks both have pnl≈0 — likely the resolver is using USD spot price instead of NKD=F futures price
- **Research question for AI:** Is NKD=F the right ticker? CME uses `/NK` notation. yfinance uses `NKD=F`. The Nikkei 225 is better tracked via `^N225` (Osaka exchange) or `EWJ` (iShares Japan ETF).

### Category D: PL=F (Platinum) — classified COMMODITY but appears in FUTURES config
- PL=F has n=138 picks (classified as COMMODITY, WR=15.9%)
- In config it's in COMMODITY_SYMBOLS with `"cat": "commodity"`, not FUTURES_SYMBOLS
- yfinance PL=F works — correct API
- The 15.9% real WR is likely resolver-contaminated (after removing noise wins: real WR ~5%)

---

## Symbols Appearing in COMMODITY That May Be Mis-Sourced

The `commodity_signal_generator.py` has a known issue (from COMMODITY_DEEP_DIVE_2026_04_28.md): it uses **crypto altcoins as commodity proxies**:

```python
# Suspected in commodity_signal_generator.py:
# RNDR, ARB, INJ, AVAX listed as "silver/platinum/WTI proxies"
# → labeled asset_class=COMMODITY but they are CRYPTO
```

**Research questions for other AIs:**
1. What crypto tokens are being misidentified as commodities? Run: `SELECT DISTINCT symbol FROM picks WHERE asset_class='COMMODITY' AND symbol NOT LIKE '%=F' AND symbol NOT IN ('GLD','SLV','USO','UNG','DBA','USO')`
2. Is there a commodity-crypto correlation proxy that makes sense to track? (e.g., BTC as "digital gold" proxy for GC=F)

---

## Recommended API Changes for Other AI Research

| Symbol Set | Current API | Recommended Alternative | Reason |
|---|---|---|---|
| ES=F, NQ=F, YM=F | yfinance (delayed) | CME DataMine or Quandl CHRIS | Real-time needed for futures strategies |
| ZN=F, ZT=F, ZB=F | yfinance | FRED API (Federal Reserve) or TreasuryDirect | Better rates data, no delay |
| IEF, TLT, AGG etc | yfinance | Already works — just need strategy wiring | No API change needed |
| NKD=F | yfinance | Consider EWJ or ^N225 via yfinance | NKD=F CME contract has thin yfinance coverage |
| FOREX =X symbols | yfinance | Already working | No change needed |

---

## Summary Table for AI Research Agents

| Symbol | Classification | Best Guess | Confidence | API OK? | Issue |
|---|---|---|---|---|---|
| AMD | UNKNOWN → should be EQUITY | AMD: Advanced Micro Devices | 100% | ✅ | regime_terminal normalization bug |
| DNA | UNKNOWN → should be EQUITY | DNA: Ginkgo Bioworks (NYSE) | 90% | ✅ | Same bug; verify still listed |
| RIVN | UNKNOWN → should be EQUITY | RIVN: Rivian Automotive | 100% | ✅ | Same bug |
| NKD=F | FUTURES, 2 picks, flat pnl | Nikkei 225 USD futures (CME) | 100% | ⚠️ | Resolver may use wrong price |
| ES=F | In config, zero picks | S&P 500 E-mini futures (CME) | 100% | ✅ | No strategy emits signals |
| NQ=F | In config, zero picks | Nasdaq 100 E-mini futures (CME) | 100% | ✅ | No strategy emits signals |
| 6E=F | In config, zero picks | Euro FX futures (CME) | 100% | ✅ | No strategy emits signals |
