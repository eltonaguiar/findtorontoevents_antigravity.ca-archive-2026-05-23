# OpenBB Integration: Earnings Catalyst Filter

## What it does
`alpha_engine/catalyst_filter.py` flags equity symbols whose next earnings
announcement is within a configurable window (default 72h). Intended as a gate
so HC (high-conviction) picks avoid opening positions into an imminent print.

Public API:
- `get_next_earnings_dt(symbol) -> datetime | None`
- `hours_to_earnings(symbol) -> float | None`
- `filter_imminent_earnings(symbols, threshold_hours=72) -> {symbol: hours}`

## Endpoints used
1. **Primary — OpenBB Platform:** `obb.equity.calendar.earnings(start_date, end_date, provider="fmp")`
   OpenBB 4.7.x only exposes the **FMP** provider for this endpoint (not yfinance,
   despite the `openbb-yfinance` extension being installed).
2. **Fallback — yfinance direct:** `yfinance.Ticker(sym).calendar["Earnings Date"]`.
   Used when OpenBB import fails, no FMP key is configured, or FMP rate-limits us.

Results are cached per-symbol for 24h in `alpha_engine/data/catalyst_cache.json`.

## Install
```
py -3.14 -m pip install openbb yfinance
```
(Not added to `requirements.txt` yet — confirm on staging first.)

## Cost / rate limits
- **FMP free tier:** 250 req/day, 429s after that. Smoke test hit this on the 5th symbol.
- **yfinance:** unofficial, ~2000 req/hr soft ceiling; our 24h cache stays well under.
- **No API key required** for the yfinance fallback; OpenBB also works anonymously
  against FMP until the daily cap trips.

## HC wiring (suggestion only — not applied)
In the HC filter, after symbol normalization and before final selection:
```python
from alpha_engine.catalyst_filter import filter_imminent_earnings
flagged = filter_imminent_earnings(equity_symbols, threshold_hours=72)
picks = [p for p in picks if p["symbol"] not in flagged]
```
Log `flagged` so we can audit blocked picks. Crypto/FX symbols are safely ignored
(yfinance returns `None`, module returns empty dict on error — never crashes).
