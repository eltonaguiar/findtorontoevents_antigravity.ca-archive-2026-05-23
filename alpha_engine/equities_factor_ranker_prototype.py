"""
Cross-sectional multi-factor ranker prototype for US equities.

STANDALONE prototype — NOT wired into any live scanner.
Computes 6 factors on a 25-name liquid US universe, runs IC/IR analysis
per factor, combines them (IC-weighted) into a composite score, and runs
a TopN=5 long-only backtest against equal-weight universe benchmark.

Usage:
    python alpha_engine/equities_factor_ranker_prototype.py

Design notes:
- Follows vibe-trading skills: multi-factor, factor-research, fundamental-filter
- Factor/return panels are date x symbol DataFrames, perfectly aligned
- Forward returns are T+1..T+21 to avoid look-ahead bias
- Factors evaluated on 21-day forward horizon (monthly rebalance cadence)
- Fundamental snapshots (PE/PB/ROE) are point-in-time via yfinance Ticker.info,
  then broadcast constant across the panel. This is a known limitation — see
  equities_factor_ranker.md "Honest caveats" section.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import yfinance as yf
from scipy.stats import spearmanr


# ---------------------------------------------------------------------------
# Universe: 25 liquid US names across sectors
# ---------------------------------------------------------------------------
UNIVERSE: List[str] = [
    # Tech / comms (7)
    "AAPL", "MSFT", "NVDA", "GOOGL", "META", "AVGO", "ORCL",
    # Finance (4)
    "JPM", "GS", "BAC", "MS",
    # Energy (3)
    "XOM", "CVX", "COP",
    # Healthcare (3)
    "UNH", "LLY", "JNJ",
    # Consumer (5)
    "AMZN", "WMT", "COST", "HD", "MCD",
    # Industrials / mid-caps (3)
    "CAT", "GE", "UBER",
]

START = "2023-01-01"
END = "2025-10-31"
FWD_HORIZON = 21          # ~1 trading month
REBALANCE = 21            # rebalance every 21 trading days
TOP_N = 5


# ---------------------------------------------------------------------------
# Data loaders
# ---------------------------------------------------------------------------
def fetch_prices(tickers: List[str], start: str, end: str) -> pd.DataFrame:
    """Return close-price DataFrame indexed by date, columns=tickers."""
    data = yf.download(
        tickers,
        start=start,
        end=end,
        auto_adjust=True,
        progress=False,
        group_by="column",
    )
    # yf.download returns MultiIndex columns when multiple tickers
    if isinstance(data.columns, pd.MultiIndex):
        close = data["Close"].copy()
    else:
        close = data[["Close"]].copy()
        close.columns = tickers
    close = close.dropna(how="all").ffill(limit=2)
    return close[tickers]


def fetch_fundamentals(tickers: List[str]) -> pd.DataFrame:
    """Point-in-time snapshot of PE / PB / ROE / marketCap via yfinance."""
    rows = []
    for t in tickers:
        try:
            info = yf.Ticker(t).info or {}
        except Exception:
            info = {}
        rows.append({
            "symbol": t,
            "pe": info.get("trailingPE"),
            "pb": info.get("priceToBook"),
            "roe": info.get("returnOnEquity"),
            "mcap": info.get("marketCap"),
        })
    df = pd.DataFrame(rows).set_index("symbol")
    return df


# ---------------------------------------------------------------------------
# Factor construction
# ---------------------------------------------------------------------------
def build_factor_panel(close: pd.DataFrame, fund: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """
    Build 6 factor DataFrames, each date x symbol, aligned to close index.
    Direction convention (higher = better, after sign flip if needed):
      momentum_63  — 3m price return                   (+)
      momentum_126 — 6m price return                   (+)
      reversal_5   — negative of 5d return (contrarian) (+)
      vol_21_inv   — negative of 21d realized vol      (+)  (low-vol anomaly)
      value_ep     — 1/PE (earnings yield)             (+)
      quality_roe  — ROE                               (+)
    """
    rets = close.pct_change()

    mom63 = close.pct_change(63)
    mom126 = close.pct_change(126)
    rev5 = -close.pct_change(5)
    vol21_inv = -rets.rolling(21).std()

    # Fundamental factors: point-in-time snapshot broadcast to every date.
    # Honest limitation: no PE/PB history; treat as slow-moving anchors.
    ep = 1.0 / fund["pe"].where(fund["pe"] > 0)        # earnings yield
    roe = fund["roe"]                                   # decimal, e.g. 0.25

    value_ep = pd.DataFrame(
        np.tile(ep.reindex(close.columns).values, (len(close.index), 1)),
        index=close.index, columns=close.columns,
    )
    quality_roe = pd.DataFrame(
        np.tile(roe.reindex(close.columns).values, (len(close.index), 1)),
        index=close.index, columns=close.columns,
    )

    return {
        "momentum_63":  mom63,
        "momentum_126": mom126,
        "reversal_5":   rev5,
        "vol_21_inv":   vol21_inv,
        "value_ep":     value_ep,
        "quality_roe":  quality_roe,
    }


def zscore_cross_section(df: pd.DataFrame) -> pd.DataFrame:
    """Cross-sectional z-score row by row, NaN-safe."""
    mu = df.mean(axis=1)
    sd = df.std(axis=1).replace(0, np.nan)
    return df.sub(mu, axis=0).div(sd, axis=0)


# ---------------------------------------------------------------------------
# IC / IR analysis
# ---------------------------------------------------------------------------
def forward_returns(close: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Forward return from T to T+horizon (closes), shifted so T is the
    observation date — value[T] = close[T+h]/close[T] - 1."""
    return close.shift(-horizon) / close - 1.0


@dataclass
class FactorStats:
    name: str
    ic_mean: float
    ic_std: float
    ir: float
    hit_rate: float
    n_obs: int


def compute_ic_series(factor: pd.DataFrame, fwd: pd.DataFrame) -> pd.Series:
    """Daily Spearman rank IC between factor[T] and fwd_return[T]."""
    common_idx = factor.index.intersection(fwd.index)
    out = {}
    for dt in common_idx:
        f = factor.loc[dt]
        r = fwd.loc[dt]
        mask = f.notna() & r.notna()
        if mask.sum() < 5:
            continue
        rho, _ = spearmanr(f[mask].values, r[mask].values)
        if not math.isnan(rho):
            out[dt] = rho
    return pd.Series(out).sort_index()


def summarize(name: str, ic: pd.Series) -> FactorStats:
    if len(ic) == 0:
        return FactorStats(name, 0.0, 0.0, 0.0, 0.0, 0)
    mu = float(ic.mean())
    sd = float(ic.std())
    ir = mu / sd if sd > 0 else 0.0
    hit = float((ic > 0).mean())
    return FactorStats(name, mu, sd, ir, hit, len(ic))


# ---------------------------------------------------------------------------
# Composite factor (IC-weighted)
# ---------------------------------------------------------------------------
def build_composite(
    factors: Dict[str, pd.DataFrame],
    stats: Dict[str, FactorStats],
) -> pd.DataFrame:
    """Z-score each factor cross-sectionally, then weight by |IC_mean|.
    Respect factor direction: multiply by sign(IC) so we always go long the
    positive side of the combined signal."""
    z_panels = []
    weights = []
    for name, df in factors.items():
        st = stats[name]
        if abs(st.ic_mean) < 1e-6:
            continue
        z = zscore_cross_section(df) * np.sign(st.ic_mean)
        w = abs(st.ic_mean)
        z_panels.append(z * w)
        weights.append(w)
    if not z_panels:
        return pd.DataFrame()
    total = sum(z_panels)
    total = total / sum(weights)
    return total


# ---------------------------------------------------------------------------
# TopN backtest
# ---------------------------------------------------------------------------
def topn_backtest(
    composite: pd.DataFrame,
    close: pd.DataFrame,
    top_n: int,
    rebalance: int,
) -> Tuple[pd.Series, pd.Series]:
    """Long-only TopN, equal weight, rebalance every `rebalance` days.
    Benchmark = equal-weight universe with same rebalance."""
    daily_ret = close.pct_change().fillna(0.0)
    dates = composite.index

    # Rebalance dates: every Nth observation date where composite has enough names
    rebal_dates = []
    for i, dt in enumerate(dates):
        if i % rebalance == 0 and composite.loc[dt].notna().sum() >= top_n:
            rebal_dates.append(dt)

    # Long weights: 1/top_n on the top-N symbols, 0 elsewhere, held until next rebal
    weights = pd.DataFrame(0.0, index=daily_ret.index, columns=close.columns)
    current = pd.Series(0.0, index=close.columns)
    rebal_set = set(rebal_dates)
    for dt in daily_ret.index:
        if dt in rebal_set and dt in composite.index:
            row = composite.loc[dt].dropna()
            picks = row.sort_values(ascending=False).head(top_n).index.tolist()
            current = pd.Series(0.0, index=close.columns)
            current.loc[picks] = 1.0 / top_n
        weights.loc[dt] = current

    # Shift weights by 1 day so today's signal trades tomorrow's return
    weights = weights.shift(1).fillna(0.0)
    strat_ret = (weights * daily_ret).sum(axis=1)
    bench_ret = daily_ret.mean(axis=1)
    return strat_ret, bench_ret


def perf_stats(daily_ret: pd.Series) -> Dict[str, float]:
    dr = daily_ret.dropna()
    if len(dr) < 2 or dr.std() == 0:
        return {"CAGR": 0.0, "Sharpe": 0.0, "MaxDD": 0.0, "TotalRet": 0.0}
    ann = 252
    total = float((1 + dr).prod() - 1)
    years = len(dr) / ann
    cagr = (1 + total) ** (1 / years) - 1 if years > 0 else 0.0
    sharpe = float(dr.mean() / dr.std() * math.sqrt(ann))
    equity = (1 + dr).cumprod()
    dd = float((equity / equity.cummax() - 1).min())
    return {"CAGR": cagr, "Sharpe": sharpe, "MaxDD": dd, "TotalRet": total}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    print(f"[1/5] Fetching prices for {len(UNIVERSE)} tickers ({START} -> {END})")
    close = fetch_prices(UNIVERSE, START, END)
    print(f"      shape={close.shape}  first={close.index[0].date()}  last={close.index[-1].date()}")

    print("[2/5] Fetching fundamentals (PE / PB / ROE / mcap)")
    fund = fetch_fundamentals(UNIVERSE)
    print(fund.round(3).to_string())

    print("[3/5] Building factor panels (6 factors)")
    factors = build_factor_panel(close, fund)
    fwd = forward_returns(close, FWD_HORIZON)

    print(f"[4/5] IC / IR analysis (fwd horizon = {FWD_HORIZON} days)")
    stats: Dict[str, FactorStats] = {}
    header = f"{'factor':<14} {'IC_mean':>9} {'IC_std':>9} {'IR':>8} {'hit%':>7} {'N':>6}"
    print(header)
    print("-" * len(header))
    for name, df in factors.items():
        ic = compute_ic_series(df, fwd)
        st = summarize(name, ic)
        stats[name] = st
        print(f"{st.name:<14} {st.ic_mean:>9.4f} {st.ic_std:>9.4f} "
              f"{st.ir:>8.3f} {st.hit_rate*100:>6.1f}% {st.n_obs:>6d}")

    composite = build_composite(factors, stats)
    ic_comp = compute_ic_series(composite, fwd)
    st_comp = summarize("COMPOSITE", ic_comp)
    print("-" * len(header))
    print(f"{st_comp.name:<14} {st_comp.ic_mean:>9.4f} {st_comp.ic_std:>9.4f} "
          f"{st_comp.ir:>8.3f} {st_comp.hit_rate*100:>6.1f}% {st_comp.n_obs:>6d}")

    print(f"[5/5] TopN={TOP_N} long-only backtest vs equal-weight benchmark")
    strat, bench = topn_backtest(composite, close, TOP_N, REBALANCE)
    sp = perf_stats(strat)
    bp = perf_stats(bench)
    alpha = sp["CAGR"] - bp["CAGR"]
    print(f"  Strategy  CAGR={sp['CAGR']*100:6.2f}%  Sharpe={sp['Sharpe']:.3f}  "
          f"MaxDD={sp['MaxDD']*100:6.2f}%  Total={sp['TotalRet']*100:6.2f}%")
    print(f"  Benchmark CAGR={bp['CAGR']*100:6.2f}%  Sharpe={bp['Sharpe']:.3f}  "
          f"MaxDD={bp['MaxDD']*100:6.2f}%  Total={bp['TotalRet']*100:6.2f}%")
    print(f"  Annualized alpha (CAGR spread): {alpha*100:+.2f}%")

    # Latest picks
    last_row = composite.dropna(how="all").iloc[-1].dropna()
    latest_picks = last_row.sort_values(ascending=False).head(TOP_N)
    print("\nLatest composite TopN picks (as of {}):".format(last_row.name.date()))
    for sym, score in latest_picks.items():
        print(f"  {sym:<6} z={score:+.3f}")


if __name__ == "__main__":
    main()
