# Asset Class Active Picks Gate Diagnosis — 2026-04-27

## Problem

The audit dashboard at `/audit/` showed **0 active picks** for FOREX, ETF, BOND and near-0 for
EQUITY, while these same asset classes had large closed-pick histories. The user reported:

- **FUTURES**: only 2 closed picks (same symbol), history appearing "lost"
- **BONDS**: 178 closed, 0 active
- **ETFs**: 83 closed, 0 active
- **FOREX**: 873 closed, 0 active
- **STOCKS**: 374 closed, 0 active

## Root Cause Analysis

The `passes_active_gate()` function in `audit_trail/quality_gates.py` applies two layered score
floors to non-crypto picks:

1. **Non-crypto 55-point floor** (`ACTIVE_DISPLAY_NON_CRYPTO_MIN_RAW_SCORE = 55`) — applies unless
   source is in `_NC_SCORE_EXEMPT_SOURCES`.
2. **Universal 40-point floor** — applies unless source is in `_SCORE_FLOOR_EXEMPT_SOURCES`.

### Why each asset class showed 0 active

| Asset Class | Picks in pool | Reason filtered |
|-------------|---------------|-----------------|
| FOREX | 19 | `non_crypto_consensus` scores 27–52 (below 55 floor); `regime_terminal` fwd WR 41.3% on 46 trades < 45% floor (correct); others score too low |
| ETF | 4 | `kimi_riseoftheclaw` trust_tier=UNTRUSTED (hard-blocked); `riseoftheclaw` SPY elite_grade=D (hard-blocked); `super_signals` score=29 |
| EQUITY | 12 | `kimi_riseoftheclaw` all UNTRUSTED; `regime_terminal` IONQ already status=TP_HIT; `smart_money` scores 46–51 |
| FUTURES | 1 | `futures_connors_rsi2` matches `connors_rsi2` in BLOCKED_STRATEGIES for FUTURES (strat_fwd_wr=22%) |
| BOND | 0 | No BOND picks being generated — 17 closed are from historical resolution only |

### The False Positive: `non_crypto_consensus` FOREX

`non_crypto_consensus` is a consensus engine with its own internal scoring scale (27–52 is normal
output). Its closed-book performance is proven:

- **52.3% WR on 111 forward trades** — statistically significant sample
- **55.7% WR on 101 recent_closed picks**
- All picks have `elite_grade=C`, `trust_tier=WATCH`, valid entry prices

These were being filtered purely by the score floor, which was calibrated for differently-scored
systems. Same pattern as `multi_asset_copytrader` (already exempt).

### What was NOT a bug

- `regime_terminal` FOREX filtered: fwd WR 41.3% on 46 trades is correctly below the 45% floor
- `kimi_riseoftheclaw` UNTRUSTED: intentional block added 2026-04-04 (picks were leaking with score=120)
- `connors_rsi2` FUTURES blocked: `strat_fwd_wr=22.2%` on 9 trades (correctly blocked)
- Futures thin history: only 2 closed picks total — not history loss, just sparse generation

## Fix Applied

**`audit_trail/quality_gates.py`** — added `non_crypto_consensus` to both local exempt sets inside
`passes_active_gate()`:

```python
# _NC_SCORE_EXEMPT_SOURCES (bypasses the 55-point non-crypto floor)
"non_crypto_consensus",  # 52.3% WR on 111 forward trades; consensus scale 27-52 is normal

# _SCORE_FLOOR_EXEMPT_SOURCES (bypasses the universal 40-point floor)
"non_crypto_consensus",  # same rationale; lowest picks score 27 which is below 40
```

## Verification

After the fix, all 13 `non_crypto_consensus` picks pass `passes_active_gate()`:
- 9 FOREX pairs (EURJPY, GBPUSD, EURUSD, EURGBP, CADJPY, GBPJPY, AUDJPY, AUDUSD, USDCAD)
- 4 COMMODITY futures (ZS=F, ZW=F, CT=F, ZC=F)

The other gate checks still protect against bad picks:
- `elite_grade D/F` hard-block still in effect
- `trust_tier BANNED/AVOID/UNTRUSTED` still blocked
- `forward_wr` floor still applies for systems with 20+ forward trades
- All entry-price and trade-geometry checks still run

## Re-block Trigger

If `non_crypto_consensus` WR drops below 40% on n≥50 forward-test trades, remove it from both
exempt sets and restore the score floor protection.
