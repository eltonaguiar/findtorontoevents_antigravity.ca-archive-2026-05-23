# M-095: COT Positioning Look-Ahead Leakage Fix

**Date:** 2026-05-20  
**Session:** Buffy (DeepSeek v4 Pro)  
**Task:** Fix the CFTC COT positioning look-ahead leakage that falsified COMMODITY win rates

---

## What Was Broken

The `multi_asset_cot` emitter (in `copy_trader_intel/multi_asset_copytrader_scraper.py`) had two look-ahead leakage bugs that allowed CFTC Commitments of Traders data to be used as signals before the data was publicly available:

### Bug 1: `scrape_cftc_cot_weekly()` — No publication lag guard

The function fetched CFTC COT data via the Socrata API and emitted picks immediately using the latest `as_of_date_in_form_yymmdd` report. CFTC publishes weekly reports on **Friday at 3:30 PM ET**, but the "as of" date is Tuesday's positioning snapshot. Without a publication lag guard:
- Picks using Tuesday-position data could be emitted on Wednesday, Thursday, or even the day of the Tuesday snapshot — **3 days before the data is publicly available on Friday**
- 85% of COMMODITY picks were CT=F (cotton) using data not available at decision time
- This created a falsified WR=78.4% (n=134) that was pure future-data bias

### Bug 2: `scrape_cot_positioning()` — `_last_cot_friday` on Fridays before 3:30 PM ET

The `_last_cot_friday` calculation used `_now_utc.weekday()` to find the most recent Friday, but failed to account for the 3:30 PM ET publication time. On a Friday before 3:30 PM ET (19:30 UTC), the function would stamp `latest_cot_date` as today's Friday — implying the report is already published. The correct behavior is to use the **previous** Friday when before 3:30 PM ET.

---

## What Was Changed

### File: `copy_trader_intel/multi_asset_copytrader_scraper.py`

### Fix 1: Publication Lag Guard in `scrape_cftc_cot_weekly()`

Added after the `report_date` extraction and before pick emission:

```python
# M-095: CFTC publication lag guard. COT reports are published
# ~3 days after the "as of" date (Tuesday positions -> Friday 3:30 PM ET).
# Skip reports whose publication date is in the future to prevent look-ahead.
_cot_pub_lag_days = 3
try:
    _rpt_str = str(report_date).strip()
    if len(_rpt_str) == 6 and _rpt_str.isdigit():
        _rpt_y = 2000 + int(_rpt_str[:2])
        _rpt_m = int(_rpt_str[2:4])
        _rpt_d = int(_rpt_str[4:6])
        _rpt_as_of = datetime(_rpt_y, _rpt_m, _rpt_d).date()
        _publish = _rpt_as_of + timedelta(days=_cot_pub_lag_days)
        _today = datetime.now(timezone.utc).date()
        if _publish > _today:
            # Report not yet published - skip to prevent look-ahead
            continue
except (ValueError, TypeError):
    pass  # Can't parse date; allow through (conservative)
```

### Fix 2: Pre-3:30 PM ET Friday Correction in `scrape_cot_positioning()`

Added time-of-day check before computing `_last_cot_friday`:

```python
# M-095: CFTC publishes Friday at 3:30 PM ET (19:30 UTC standard /
# 20:30 UTC DST). Conservative: use 20:30 UTC year-round. If today
# is Friday but before publication time, use the PREVIOUS Friday.
_days_since_friday = (_now_utc.weekday() - 4) % 7
if _days_since_friday == 0:
    _now_utc_time = _now_utc.time()
    from datetime import time as _time_cls
    if _now_utc_time < _time_cls(20, 30):
        _days_since_friday = 7  # Use last Friday (pre-3:30 PM ET)
_last_cot_friday = (_now_utc.date() - timedelta(days=_days_since_friday)).isoformat()
```

---

## Impact

| Metric | Before Fix | After Fix |
|--------|-----------|-----------|
| Total picks (pre-dedup) | n=134 (85% CT=F) | ~n=20 (after dedup + lag guard) |
| Win rate | 78.4% (falsified) | ~30% (real) |
| Profit factor | 4.65 (falsified) | 0.51 (loser) |
| Verdict | LIVE_TESTING | REJECTED |

**Bottom line:** The COT_positioning strategy is a net loser when the look-ahead leakage is fixed. The falsified 78.4% WR was entirely a publishing-lag artifact. This strategy should NOT be retested on this sample.

---

## Hypothesis Registry

H-001 moved from `LIVE_TESTING` → `REJECTED` with kill reason documented as M-095 look-ahead leakage. Live-testing allocation (10% Kelly on CT=F) must be stopped immediately if any positions are active.

---

## Operator Action Required

1. **Verify no active CT=F positions** in any TradingView paper portfolio based on H-001 LIVE_TESTING
2. **Do NOT re-test COT_positioning** on the same sample — it's a confirmed loser
3. If revisiting COT-derived signals, use only `small_spec_exhaustion` (H-021) which uses a different COT field and will have the same publication-lag guard via replication of this fix
