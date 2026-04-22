# Account DD Circuit Breaker — Integration Guide

## What this does
`tools/account_dd_circuit_breaker.py` is a standalone, freqtrade-style
account-wide drawdown circuit breaker. It watches a rolling-peak equity
curve and latches into a BLOCKED state when drawdown breaches
`max_dd_pct`. Unlike per-strategy demotion, this is a single account-level
kill switch that gates ALL new picks until equity recovers AND a cooldown
window has elapsed. State is persisted atomically to
`alpha_engine/data/circuit_breaker_state.json` so the latch survives
restarts.

## Recommended `max_dd_pct` per asset class
Freqtrade's `MaxDrawdown` protection defaults to ~20% over a rolling
window; community configs range 10-25% depending on leverage/volatility.

| Asset class | Suggested `max_dd_pct` | Rationale |
|---|---|---|
| CRYPTO (spot/low lev) | 15-20% | Matches freqtrade default band |
| CRYPTO (futures, 3-5x) | 8-12% | Leverage amplifies realized DD |
| EQUITY / ETF | 10-15% | Lower vol regime |
| FOREX majors | 6-10% | Tight DD tolerance |
| Experimental / DNA | 20-25% | More rope while validating edge |

## Wiring into the HC filter (PSEUDO-code, do NOT edit hc_filter.js / dashboard_hc_rules.py)

```python
# conceptual precondition in the HC pipeline:
from tools.account_dd_circuit_breaker import get_breaker_status
status = get_breaker_status()
if status["is_blocked"] and not status["should_unblock"]:
    # short-circuit: emit zero new picks this cycle, log reason
    reason = f"ACCOUNT_DD_BREAKER tripped: dd={status['current_dd_pct']}% > {status['threshold']}%"
    skip_cycle(reason)
```

## Populating `equity_curve`
No canonical `audit_dashboard/data/equity_curve.json` exists today. Options:
1. Aggregate `universal_ledger.json` closed-trade PnL cumulatively per bar.
2. Snapshot TradingView paper equity via the MCP's `data_get_equity`
   (from a session that has MCP access) into a JSON file, then call
   `AccountDDCircuitBreaker(equity_curve=[...]).update(v)` per bar.

## Failure modes
- **Missing state file:** treated as "breaker open" (no block). Safe default.
- **Corrupt state JSON:** `_safe_read_json` returns `{}`, breaker reinitializes.
- **Missing equity curve:** breaker stays at peak=0, never trips — document at deploy time.
- **Clock skew:** `last_tripped_at` uses `time.time()`; cooldown is bar-count based, not wall-clock, so clock skew is irrelevant to unblock logic.
