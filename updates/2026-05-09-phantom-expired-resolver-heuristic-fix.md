# Phantom-Expired Resolver Fix — Heuristic Symbol Detection

**Date:** 2026-05-09  
**Severity:** P0 (blocks non-crypto audit metrics)  
**Author:** Buffy (Codebuff)

---

## What Was Broken

The audit dashboard showed **96.21% no_resolve** on non-crypto picks (FOREX, EQUITY, COMMODITY, ETF, FUTURES). The root cause was in the `_is_non_crypto_symbol()` / `_is_non_crypto()` functions:

- **Before:** A hardcoded ~60-64 symbol whitelist (`_EQUITY_ETF_TICKERS` / `_EQUITY_SYMBOLS`) was the ONLY gate for classifying a symbol as non-crypto. Any symbol NOT in the whitelist returned `False` → treated as crypto → routed to Binance/Bybit APIs → fails for non-USDT symbols → no price data → phantom expired with `no_resolve`.

- **Impact:** Symbols like SOFI, IONQ, PLTR, HOOD, RIVN, LCID, NIO, DKNG, RBLX — all perfectly valid equities — were classified as crypto and never got a price lookup.

---

## What Was Changed

### 1. `audit_trail/universal_pick_resolver.py` — `_is_non_crypto_symbol()`

**New logic (top-to-bottom):**
1. Empty symbol → `False`
2. Yahoo Finance suffixes (=X, =F, etc.) → `True` (fast path)
3. Crypto patterns → `False`:
   - USDT/BUSD/USDC suffix
   - k-prefix + USDT/BUSD suffix (kPEPEUSDT, kBONKUSDT)
   - Numeric-prefix regex (1000PEPEUSDT, 10000LADYSUSDT)
   - CoinGecko-mapped symbols (BTCUSDT, ETHUSDT, ...)
4. Known equity whitelist → `True` (fast-path optimization)
5. **Catch-all → `True`** (non-crypto) — yfinance handles graceful failure

Also: Moved `import re` to module level + pre-compiled `_NUMERIC_CRYPTO_RE` regex (perf).

### 2. `alpha_engine/outcome_resolver.py` — `_is_non_crypto()`

Same heuristic treatment applied — mirrors the universal resolver's logic except without the `_CG_MAP` check (already covered by USDT suffix check).

Also: Moved `import re` to module level + pre-compiled `_NUMERIC_CRYPTO_RE` regex (perf).

---

## Verification

- ✅ Both files compile without syntax errors
- ✅ All 7 smoke test categories pass (crypto, known equities, NEW equities, ETFs, forex, futures, regex edge cases)
- ✅ 10 NEW equities (SOFI, IONQ, PLTR, HOOD, RIVN, LCID, NIO, DKNG, RBLX, U) now correctly classified as non-crypto
- ✅ No regression on crypto classification (BTCUSDT, ETHUSDT, kPEPEUSDT, 1000PEPEUSDT, etc.)
- ✅ No regression on fast-path whitelist lookups (AAPL, TSLA, MSFT, etc.)

---

## Risk Assessment

**False positive risk (crypto misclassified as non-crypto):** Very low. Crypto symbols consistently use USDT/BUSD suffix in this codebase. If a symbol like "BTC" (no suffix) appeared in the picks table, it would route to yfinance — which handles it gracefully (falls back to None, same as before).

**Recommendation:** After the next audit dashboard hourly run, check `db_health.json` → `phantom_expired.no_resolve_pct` to confirm the fix reduced the rate from 96.21%.

---

## Related

- `tools/db_health_check.py` → `check_phantom_expired()` — monitors the no_resolve rate
- `alpha_engine/quality_gates.py` — had multiple FOREX strategies gated behind "re-evaluate after phantom_expired < 10%" comments
- Priority queue item T1.1 from `docs/session_summary_2026-05-09.md`
