"""
FOREX Carry-Factor Research Scaffold

G10 currency carry: long top-3 high-yield currencies, short bottom-3.
Monthly rebalance, LIBOR/SOFR proxied from yfinance treasury pairs.

This is a RESEARCH scaffold only — not wired to production until:
  PF >= 1.5, WR >= 50%, n >= 100 (FOREX cohort, post-noise filter)

## Wiring Plan
NOT wired to production.
Wire condition: backtest on FOREX cohort clears PF>=1.5, WR>=50%, n>=100.
Wire target: alpha_engine/production_scanner.py (new _run_forex_carry_scanner block)
             alpha_engine/config.py — remove FOREX_HARD_DISABLE block once edge proven.
Kill-switch: FOREX_CARRY_ENABLED=0 (default 0; FOREX_HARD_DISABLE=1 blocks class-wide).
Context: FOREX was halted class-wide 2026-05-15 (PF 0.27, WR 46.1%, n=1355).
         Carry factor is the most academically robust FOREX edge (Burnside et al. 2011,
         Lustig et al. 2007). Run this backtest to prove/disprove whether carry
         survives our execution model before reopening the class.

Output: reports/forex_carry_backtest_{date}.json
"""
from __future__ import annotations

import json
import logging
import os
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

log = logging.getLogger(__name__)

# ── G10 universe ───────────────────────────────────────────────────────────────
# yfinance tickers for FX pairs vs USD (base=USD, quote=foreign)
G10_PAIRS: List[str] = [
    "EURUSD=X",   # EUR — ECB rate
    "GBPUSD=X",   # GBP — BoE rate
    "AUDUSD=X",   # AUD — RBA rate (historically high carry)
    "NZDUSD=X",   # NZD — RBNZ rate (historically high carry)
    "CADUSD=X",   # CAD — BoC rate
    "CHFUSD=X",   # CHF — SNB rate (historically low = funding currency)
    "JPYUSD=X",   # JPY — BoJ rate (historically lowest = funding currency)
    "NOKUSD=X",   # NOK — Norges Bank
    "SEKUSD=X",   # SEK — Riksbank
    "DKKUSD=X",   # DKK — Danmarks Nationalbank
]

# Proxy short-term interest rates via 3-month treasury yields
RATE_PROXIES: Dict[str, str] = {
    "EURUSD=X": "^IRX",   # fallback to USD 3M (ECB data unavailable on yfinance)
    "GBPUSD=X": "^IRX",
    "AUDUSD=X": "^IRX",
    "NZDUSD=X": "^IRX",
    "CADUSD=X": "^IRX",
    "CHFUSD=X": "^IRX",
    "JPYUSD=X": "^IRX",
    "NOKUSD=X": "^IRX",
    "SEKUSD=X": "^IRX",
    "DKKUSD=X": "^IRX",
}

# External rate data (OECDstat / BIS API not available offline)
# Approximated static spreads vs USD FF rate (annual %, rough 2024 level)
# Update this dict when running live — source: OECDstat.org → short-term rates
STATIC_RATE_APPROX: Dict[str, float] = {
    "EURUSD=X": 3.90,
    "GBPUSD=X": 5.10,
    "AUDUSD=X": 4.35,
    "NZDUSD=X": 5.50,
    "CADUSD=X": 4.75,
    "CHFUSD=X": 1.75,
    "JPYUSD=X": 0.10,
    "NOKUSD=X": 4.50,
    "SEKUSD=X": 3.75,
    "DKKUSD=X": 3.60,
}

USD_RATE_APPROX: float = 5.33  # Fed Funds approximate 2024 level

# Portfolio construction
LONG_K = 3   # top-3 high yield = long
SHORT_K = 3  # bottom-3 low yield = short
REBALANCE_FREQ = "monthly"

# ── Data fetch ─────────────────────────────────────────────────────────────────


def _fetch_fx_prices(
    pairs: List[str],
    start: str,
    end: str,
) -> Dict[str, Any]:
    """Fetch daily FX prices via yfinance. Returns {ticker: pd.Series}."""
    try:
        import yfinance as yf
    except ImportError:
        log.error("yfinance not installed — run: pip install yfinance")
        return {}

    prices: Dict[str, Any] = {}
    for pair in pairs:
        try:
            ticker = yf.Ticker(pair)
            hist = ticker.history(start=start, end=end, interval="1d")
            if not hist.empty:
                prices[pair] = hist["Close"]
                log.debug("Fetched %d rows for %s", len(hist), pair)
            else:
                log.warning("No data for %s in %s→%s", pair, start, end)
        except Exception as exc:
            log.warning("yfinance error %s: %s", pair, exc)
    return prices


def _rank_carry(
    rates: Dict[str, float],
    usd_rate: float,
) -> List[Tuple[str, float]]:
    """Rank pairs by interest rate differential vs USD.

    Returns list of (pair, differential) sorted desc (highest carry first).
    Positive differential = long that currency (earns carry vs USD).
    Negative differential = short that currency (USD earns carry vs that ccy).
    """
    diffs = [(pair, rate - usd_rate) for pair, rate in rates.items()]
    return sorted(diffs, key=lambda x: x[1], reverse=True)


def _compute_monthly_returns(
    prices: Dict[str, Any],
    start: str,
    end: str,
) -> Dict[str, Any]:
    """Resample daily prices to month-end returns."""
    try:
        import pandas as pd
    except ImportError:
        log.error("pandas not installed")
        return {}

    monthly: Dict[str, Any] = {}
    for pair, series in prices.items():
        try:
            s = series.resample("ME").last()  # month-end
            monthly[pair] = s.pct_change().dropna()
        except Exception as exc:
            log.warning("Resample error %s: %s", pair, exc)
    return monthly


# ── Core backtest ──────────────────────────────────────────────────────────────


def run_carry_backtest(
    start_date: str = "2018-01-01",
    end_date: Optional[str] = None,
    rates: Optional[Dict[str, float]] = None,
    usd_rate: float = USD_RATE_APPROX,
    output_path: Optional[str] = None,
    verbose: bool = False,
) -> Dict[str, Any]:
    """Run G10 carry factor backtest.

    Args:
        start_date: ISO date string for backtest start (default 2018).
        end_date: ISO date string for backtest end (default today).
        rates: Dict of {yfinance_ticker: short_rate_%} (default: STATIC_RATE_APPROX).
        usd_rate: USD short-term rate (default: 5.33% = 2024 level).
        output_path: Where to write JSON report (default: reports/forex_carry_backtest_{date}.json).
        verbose: Extra logging.

    Returns:
        Dict with keys: pf, wr, n, sharpe, trades, production_eligible.
    """
    if rates is None:
        rates = STATIC_RATE_APPROX
    if end_date is None:
        end_date = date.today().isoformat()
    if output_path is None:
        report_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            "reports",
        )
        os.makedirs(report_dir, exist_ok=True)
        output_path = os.path.join(
            report_dir, f"forex_carry_backtest_{date.today().strftime('%Y%m%d')}.json"
        )

    log.info("G10 carry backtest: %s → %s", start_date, end_date)

    # Rank by carry
    ranked = _rank_carry(rates, usd_rate)
    longs = [p for p, _ in ranked[:LONG_K]]
    shorts = [p for p, _ in ranked[-SHORT_K:]]
    log.info("Long portfolio (high carry): %s", longs)
    log.info("Short portfolio (low carry / funding): %s", shorts)

    # Fetch prices
    all_pairs = list(rates.keys())
    prices = _fetch_fx_prices(all_pairs, start=start_date, end=end_date)
    if not prices:
        log.error("No price data fetched — backtest aborted")
        return {"error": "no_price_data", "pf": 0, "wr": 0, "n": 0, "production_eligible": False}

    monthly = _compute_monthly_returns(prices, start_date, end_date)

    # Build portfolio monthly returns
    trades: List[Dict[str, Any]] = []
    wins, losses, total = 0, 0, 0

    # Align dates across all pairs
    try:
        import pandas as pd
        all_dates = None
        for pair in longs + shorts:
            if pair in monthly:
                if all_dates is None:
                    all_dates = monthly[pair].index
                else:
                    all_dates = all_dates.intersection(monthly[pair].index)

        if all_dates is None or len(all_dates) == 0:
            log.warning("No overlapping monthly dates")
            return {"error": "no_overlap", "pf": 0, "wr": 0, "n": 0, "production_eligible": False}

        for dt in all_dates:
            dt_str = str(dt)[:10]
            port_ret = 0.0
            components = {}
            valid = True
            for pair in longs:
                if pair not in monthly:
                    valid = False
                    break
                ret = float(monthly[pair].get(dt, float("nan")))
                if ret != ret:  # NaN
                    valid = False
                    break
                port_ret += ret / LONG_K
                components[f"long_{pair}"] = round(ret, 5)
            if not valid:
                continue
            for pair in shorts:
                if pair not in monthly:
                    valid = False
                    break
                ret = float(monthly[pair].get(dt, float("nan")))
                if ret != ret:
                    valid = False
                    break
                port_ret -= ret / SHORT_K  # short = negative return contribution
                components[f"short_{pair}"] = round(-ret, 5)
            if not valid:
                continue

            won = port_ret > 0
            if won:
                wins += 1
            else:
                losses += 1
            total += 1
            trades.append({
                "date": dt_str,
                "pnl_pct": round(port_ret * 100, 3),
                "won": won,
                "components": components,
            })
            if verbose:
                log.info("Month %s carry pnl=%.2f%%", dt_str, port_ret * 100)

    except Exception as exc:
        log.error("Backtest loop error: %s", exc, exc_info=True)
        return {"error": str(exc), "pf": 0, "wr": 0, "n": 0, "production_eligible": False}

    wr = wins / total if total > 0 else 0.0
    avg_win = (
        sum(t["pnl_pct"] for t in trades if t["won"]) / wins if wins > 0 else 0
    )
    avg_loss = (
        abs(sum(t["pnl_pct"] for t in trades if not t["won"])) / losses if losses > 0 else 1
    )
    pf = (avg_win * wins) / (avg_loss * losses) if losses > 0 else float("inf")

    # Sharpe (monthly, annualized)
    try:
        import pandas as pd
        import numpy as np
        rets = pd.Series([t["pnl_pct"] / 100 for t in trades])
        sharpe = float((rets.mean() / rets.std()) * (12 ** 0.5)) if rets.std() > 0 else 0.0
    except Exception:
        sharpe = 0.0

    production_eligible = pf >= 1.5 and wr >= 0.50 and total >= 100

    result = {
        "strategy": "forex_carry_g10",
        "rebalance": REBALANCE_FREQ,
        "long_pairs": longs,
        "short_pairs": shorts,
        "start_date": start_date,
        "end_date": end_date,
        "pf": round(pf, 3),
        "wr": round(wr, 4),
        "n": total,
        "wins": wins,
        "losses": losses,
        "avg_win_pct": round(avg_win, 3),
        "avg_loss_pct": round(avg_loss, 3),
        "sharpe": round(sharpe, 3),
        "production_eligible": production_eligible,
        "production_thresholds": {"min_pf": 1.5, "min_wr": 0.50, "min_n": 100},
        "note": "FOREX_HARD_DISABLE=1 must be cleared before any production wiring. Run 30-day paper pilot first.",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "trades": trades,
    }

    # Write report
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, default=str)
        log.info("Report written: %s", output_path)
    except Exception as exc:
        log.warning("Report write failed: %s", exc)

    log.info(
        "G10 carry backtest done: PF=%.2f WR=%.1f%% n=%d Sharpe=%.2f eligible=%s",
        pf, wr * 100, total, sharpe, production_eligible,
    )
    return result


# ── Carry signal generator (future wiring, currently dry_run=True only) ──────


def generate_carry_signals(
    rates: Optional[Dict[str, float]] = None,
    usd_rate: float = USD_RATE_APPROX,
    dry_run: bool = True,
) -> List[Dict[str, Any]]:
    """Generate G10 carry signals (long top-3, short bottom-3).

    dry_run=True always (default). Override only after:
    1. FOREX_HARD_DISABLE=0 set in env
    2. Backtest clears production_eligible=True
    3. production_scanner.py wired

    Returns list of pick dicts — NOT admitted to production_scanner yet.
    """
    if os.environ.get("FOREX_HARD_DISABLE", "1") not in ("0", "false", "FALSE", "False"):
        log.debug("FOREX_HARD_DISABLE=1 active — carry signals suppressed")
        return []

    if rates is None:
        rates = STATIC_RATE_APPROX

    ranked = _rank_carry(rates, usd_rate)
    signals: List[Dict[str, Any]] = []
    now = datetime.now(timezone.utc).isoformat()

    for pair, diff in ranked[:LONG_K]:
        signals.append({
            "symbol": pair.replace("=X", "").replace("USD", "/USD"),
            "asset_class": "FOREX",
            "strategy": "forex_carry_g10",
            "direction": "LONG",
            "signal_type": "LONG",
            "score": 45 + min(10, int(diff)),
            "confidence": 0.60,
            "carry_differential_pct": round(diff, 2),
            "created_at": now,
            "_dry_run": dry_run,
            "_wired_to_production": False,
        })

    for pair, diff in ranked[-SHORT_K:]:
        signals.append({
            "symbol": pair.replace("=X", "").replace("USD", "/USD"),
            "asset_class": "FOREX",
            "strategy": "forex_carry_g10",
            "direction": "SHORT",
            "signal_type": "SHORT",
            "score": 45 + min(10, int(abs(diff))),
            "confidence": 0.60,
            "carry_differential_pct": round(diff, 2),
            "created_at": now,
            "_dry_run": dry_run,
            "_wired_to_production": False,
        })

    log.info(
        "Carry signals: %d (dry_run=%s) — NOT admitted to production_scanner",
        len(signals), dry_run,
    )
    return signals


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)
    verbose_flag = "--verbose" in sys.argv
    log.info("Running G10 carry backtest (research mode)...")
    result = run_carry_backtest(verbose=verbose_flag)
    log.info(
        "Result: PF=%.2f WR=%.1f%% n=%d Sharpe=%.2f eligible=%s",
        result.get("pf", 0),
        result.get("wr", 0) * 100,
        result.get("n", 0),
        result.get("sharpe", 0),
        result.get("production_eligible", False),
    )
