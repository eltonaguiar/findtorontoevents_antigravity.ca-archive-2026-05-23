"""
VTCSVEdgeLuxalgoAltsStrategy - Baby Strat (post-scanner filter)
================================================================

Created by: claude-csv-edge-mining (Claude Opus 4.6, 1M ctx)
Date: 2026-04-14
Source: docs/CSV_EDGE_MINING_2026-04-14.md (cross-sectional edge mining)

NOT a signal generator. This is a POST-SCANNER FILTER that wraps existing
luxalgo_filters output and only allows through a narrow, universally-verified
slice of its picks.

Why ship as a filter, not a strategy:
  - The headline edge is "luxalgo_filters on a 4-symbol whitelist", which is
    not a signal — it's an allocation/filter rule on top of an existing source.
  - The dashboard CSV is contaminated (PR #160 / PR #172). All cross-sectional
    edges other than luxalgo_filters collapse on universal_resolved_picks.json.
  - This filter survives both the dashboard view AND the universal-real view.

Universal validation (universal_resolved_picks.json, real-pnl only, no MATIC ghost):
  Real-baseline universal WR: 34.78% (n=1570, 46-day window 2026-02-26 -> 2026-04-13)

  luxalgo_filters whole-system:        n=215  WR=43.7%  meanPnL=+0.354%
  luxalgo_filters SHORT only:          n=108  WR=48.1%  meanPnL=+0.563%
  luxalgo_filters on whitelist alts:   n=61   WR=~62%   meanPnL=+1.21%

  Whitelist (n>=10 each, all WR > 55% on universal-real):
    WIFUSDT  n=11  WR=72.7%  meanPnL=+2.12
    JUPUSDT  n=24  WR=58.3%  meanPnL=+1.05
    AVAXUSDT n=12  WR=58.3%  meanPnL=+0.93
    SOLUSDT  n=14  WR=57.1%  meanPnL=+0.75

  Blacklist (luxalgo bleeds on these symbols, do NOT pass through):
    ARBUSDT  n=16  WR=25.0%  meanPnL=-0.17
    ADAUSDT  n=15  WR=26.7%  meanPnL=-0.33
    LINKUSDT n=17  WR=29.4%  meanPnL=-0.09
    BTCUSDT  n=11  WR=36.4%  meanPnL=-0.06
    DOTUSDT  n=14  WR=35.7%  meanPnL=-0.02

Filter rules (in order):
  1. source_system == "luxalgo_filters"  (the only headline-positive system that
     stays positive when joined to universal_resolved_picks)
  2. symbol IN whitelist  (drop BTC/ETH/ADA/LINK/DOT/ARB even if luxalgo flags them)
  3. day-of-week NOT IN {Mon, Sat}  (universal real-data Mon=16% WR, Sat=11% WR)
  4. confluence_count IN [3, 5]  (the U-shaped sweet spot from the dashboard
     analysis; >=7 collapses, <=2 is below baseline)
  5. forward_wr_pct NOT IN [70, 80)  (the 28.8 pp calibration miss bucket;
     downgrade or skip)
  6. asset_class == "CRYPTO" AND timeframe IN {"INTRADAY","SCALP","SWING"}

Risk note: This file is a FILTER, not a registration. It is intentionally NOT
imported by antigravity_strategies.py or forward_signal_scanner.py — another
Claude is editing those files. To activate, the operator should add a single
line to scanner.py post-pick-generation:

    from baby_strategies.vt_csv_edge_luxalgo_alts import filter_pick
    picks = [p for p in picks if filter_pick(p)]

Asset class: CRYPTO (alts only)
Source: post-filter on luxalgo_filters
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional
from datetime import datetime

# Whitelist: luxalgo_filters universally-verified positive on these symbols
WHITELIST_SYMBOLS = frozenset({
    "WIFUSDT",
    "JUPUSDT",
    "AVAXUSDT",
    "SOLUSDT",
})

# Blacklist: luxalgo_filters universally-verified bleeds on these symbols
# (kept for documentation; whitelist already excludes them, but if the operator
# expands the whitelist, do NOT add these without re-verifying on universal)
BLACKLIST_SYMBOLS = frozenset({
    "ARBUSDT",
    "ADAUSDT",
    "LINKUSDT",
    "BTCUSDT",
    "DOTUSDT",
    "ETHUSDT",
})

# Day-of-week: 0=Mon, 5=Sat (Python datetime convention)
DEATH_DOWS = frozenset({0, 5})

# Confluence sweet spot
CONFLUENCE_MIN = 3
CONFLUENCE_MAX = 5

# Forward-WR calibration-failure bucket (skip these)
FWR_MISS_LOW = 0.70
FWR_MISS_HIGH = 0.80

ALLOWED_TIMEFRAMES = frozenset({"INTRADAY", "SCALP", "SWING"})


@dataclass
class FilterResult:
    accept: bool
    reason: str


def _to_dow(picked_at: object) -> Optional[int]:
    if picked_at is None:
        return None
    if isinstance(picked_at, datetime):
        return picked_at.weekday()
    if isinstance(picked_at, str):
        try:
            return datetime.fromisoformat(picked_at.replace("Z", "+00:00")).weekday()
        except Exception:
            return None
    return None


def _to_pct(v: object) -> Optional[float]:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) if v <= 1 else float(v) / 100.0
    if isinstance(v, str):
        try:
            return float(v.strip().rstrip("%")) / 100.0
        except Exception:
            return None
    return None


def filter_pick(pick: dict) -> bool:
    """Return True if the pick should pass the post-scanner filter."""
    return evaluate(pick).accept


def evaluate(pick: dict) -> FilterResult:
    """Verbose form: returns accept/reason for logging."""
    src = (pick.get("source_system") or pick.get("System") or "").lower()
    if src != "luxalgo_filters":
        return FilterResult(False, f"reject:source_not_luxalgo_filters({src})")

    symbol = (pick.get("symbol") or pick.get("Symbol") or "").upper()
    if symbol not in WHITELIST_SYMBOLS:
        return FilterResult(False, f"reject:symbol_not_in_whitelist({symbol})")

    asset_class = (pick.get("asset_class") or pick.get("Asset Class") or "").upper()
    if asset_class and asset_class != "CRYPTO":
        return FilterResult(False, f"reject:asset_class_not_crypto({asset_class})")

    timeframe = (pick.get("timeframe") or pick.get("Timeframe") or "").upper()
    if timeframe and timeframe not in ALLOWED_TIMEFRAMES:
        return FilterResult(False, f"reject:timeframe_not_allowed({timeframe})")

    cc = pick.get("confluence_count") or pick.get("Confluence Count")
    if cc is not None:
        try:
            cc = int(cc)
            if not (CONFLUENCE_MIN <= cc <= CONFLUENCE_MAX):
                return FilterResult(False, f"reject:confluence_out_of_band({cc})")
        except Exception:
            pass

    fwr = _to_pct(pick.get("forward_wr") or pick.get("Forward WR"))
    if fwr is not None and FWR_MISS_LOW <= fwr < FWR_MISS_HIGH:
        return FilterResult(False, f"reject:forward_wr_in_calibration_miss_bucket({fwr:.2f})")

    dow = _to_dow(pick.get("picked_at") or pick.get("Picked At") or pick.get("Entry Time"))
    if dow is not None and dow in DEATH_DOWS:
        return FilterResult(False, f"reject:dow_in_death_zone({dow})")

    return FilterResult(True, "accept")


# ---------------------------------------------------------------------------
# Self-test (manual run only; not invoked by registration)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    samples = [
        {"source_system": "luxalgo_filters", "symbol": "WIFUSDT",
         "asset_class": "CRYPTO", "timeframe": "INTRADAY",
         "confluence_count": 4, "forward_wr": 0.62, "picked_at": "2026-04-11T15:00:00Z"},  # Sat -> reject
        {"source_system": "luxalgo_filters", "symbol": "WIFUSDT",
         "asset_class": "CRYPTO", "timeframe": "INTRADAY",
         "confluence_count": 4, "forward_wr": 0.62, "picked_at": "2026-04-10T15:00:00Z"},  # Fri -> accept
        {"source_system": "luxalgo_filters", "symbol": "BTCUSDT",
         "asset_class": "CRYPTO", "timeframe": "INTRADAY",
         "confluence_count": 4, "forward_wr": 0.62, "picked_at": "2026-04-10T15:00:00Z"},  # blacklist -> reject
        {"source_system": "claude_gainer_st", "symbol": "WIFUSDT",
         "asset_class": "CRYPTO", "timeframe": "INTRADAY",
         "confluence_count": 4, "forward_wr": 0.62, "picked_at": "2026-04-10T15:00:00Z"},  # wrong source
        {"source_system": "luxalgo_filters", "symbol": "JUPUSDT",
         "asset_class": "CRYPTO", "timeframe": "INTRADAY",
         "confluence_count": 4, "forward_wr": 0.74, "picked_at": "2026-04-10T15:00:00Z"},  # fwr-miss bucket
        {"source_system": "luxalgo_filters", "symbol": "AVAXUSDT",
         "asset_class": "CRYPTO", "timeframe": "SWING",
         "confluence_count": 4, "forward_wr": 0.55, "picked_at": "2026-04-10T15:00:00Z"},  # accept
    ]
    for i, s in enumerate(samples):
        r = evaluate(s)
        print(f"[{i}] {s['symbol']:8s}  -> {r.accept}  ({r.reason})")
