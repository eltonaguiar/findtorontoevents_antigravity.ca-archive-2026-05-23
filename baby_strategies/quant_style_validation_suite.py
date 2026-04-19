"""
Quant-style validation for baby strategies (industry-style diagnostics)
======================================================================

Runs after initial backtests. For each (strategy, symbol) on Yahoo daily data:

- Trade-return **t-test** vs zero mean (H0: no edge).
- **Sortino** (downside deviation vs MAR=0).
- Trade-scaled **annualized Sharpe** (IID approximation: SR ≈ (μ/σ)·√(trades/year)).
- **Skew / kurtosis** (Pearson) of trade P&L.
- **Bootstrap** 95% CI for mean trade return and for annualized Sharpe.
- **Probabilistic Sharpe Ratio (PSR)** — Lo (2014): P(true Sharpe > 0) using Bailey–López de Prado
  standard error of the Sharpe estimator.
- **Deflated Sharpe** — Bailey & López de Prado (2014): compare observed Sharpe to expected
  maximum under multiple-testing; reports z-stat and one-sided p-value vs “lucky best of N”.
- **Benjamini–Hochberg FDR** across all (strategy, symbol) tests in this run.
- **Regime split**: fraction of trades entered with close > SMA200 (“risk-on”) vs not.

References (standard in systematic trading):
- Bailey, López de Prado, Borwein — “The Probability of Backtest Overfitting” (2014, 2015).
- López de Prado — *Advances in Financial Machine Learning* (2018) — PSR, DSR, combinatorial purging.
- Benjamini & Hochberg — FDR control (1995).

Outputs:
- baby_strategies/quant_validation_results.json

Run from `baby_strategies/`:

    python quant_style_validation_suite.py
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

try:
    import yfinance as yf
except ImportError as exc:
    raise SystemExit("yfinance required: pip install yfinance") from exc

try:
    from scipy import stats
except ImportError as exc:
    raise SystemExit("scipy required: pip install scipy") from exc

from commodity_breakout_failure_reversal import CommodityBreakoutFailureReversalStrategy
from commodity_mom12_1_trend_dip import CommodityMom121TrendDipStrategy
from commodity_vol_compression_trend_pullback import CommodityVolCompressionTrendPullbackStrategy
from crypto_bb_squeeze_breakout_momentum import CryptoBbSqueezeBreakoutMomentumStrategy
from crypto_liquidity_trap_reversion import CryptoLiquidityTrapReversionStrategy
from crypto_realized_skew_contrarian import CryptoRealizedSkewContrarianStrategy
from equity_atr_gap_reclaim import EquityAtrGapReclaimStrategy
from equity_52w_high_pullback_momentum import Equity52wHighPullbackMomentumStrategy
from equity_low_vol_momentum_pullback import EquityLowVolMomentumPullbackStrategy
from forex_connors_rsi2_regime import ForexConnorsRsi2RegimeStrategy
from forex_range_reset_reversion import ForexRangeResetReversionStrategy
from forex_trend_breakout_atr_confirm import ForexTrendBreakoutAtrConfirmStrategy


def _to_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = [str(c[0]).lower() for c in out.columns]
    else:
        out.columns = [str(c).lower() for c in out.columns]
    out = out[[c for c in ["open", "high", "low", "close", "volume"] if c in out.columns]]
    return out.dropna()


def _download(symbol: str, years: str = "10y") -> pd.DataFrame:
    df = yf.download(symbol, period=years, interval="1d", auto_adjust=False, progress=False)
    if df is None or len(df) < 300:
        return pd.DataFrame()
    return _to_ohlcv(df)


def simulate_trade_returns(df: pd.DataFrame, signals: list[dict]) -> tuple[list[float], list[int], list[int]]:
    """Returns (simple_returns, entry_bar_indices, exit_bar_indices)."""
    if not signals:
        return [], [], []

    close = df["close"].astype(float).to_numpy()
    high = df["high"].astype(float).to_numpy()
    low = df["low"].astype(float).to_numpy()
    n = len(df)

    rets: list[float] = []
    entries: list[int] = []
    exits: list[int] = []
    next_allowed = 0

    for sig in sorted(signals, key=lambda x: int(x.get("bar_index", 0))):
        i = int(sig.get("bar_index", 0))
        if i >= n - 2 or i < next_allowed:
            continue

        side = str(sig.get("side", "LONG")).upper()
        entry = float(sig["entry_price"])
        tp = float(sig["take_profit"])
        sl = float(sig["stop_loss"])
        max_hold = int(sig.get("max_hold_days", 10))

        exit_px = float(close[min(i + max_hold, n - 1)])
        exit_idx = min(i + max_hold, n - 1)

        for j in range(i + 1, min(i + max_hold + 1, n)):
            if side == "LONG":
                if high[j] >= tp:
                    exit_px = tp
                    exit_idx = j
                    break
                if low[j] <= sl:
                    exit_px = sl
                    exit_idx = j
                    break
            else:
                if low[j] <= tp:
                    exit_px = tp
                    exit_idx = j
                    break
                if high[j] >= sl:
                    exit_px = sl
                    exit_idx = j
                    break

        if side == "LONG":
            ret = (exit_px - entry) / max(1e-9, entry)
        else:
            ret = (entry - exit_px) / max(1e-9, entry)

        rets.append(float(ret))
        entries.append(i)
        exits.append(exit_idx)
        next_allowed = exit_idx + 1

    return rets, entries, exits


def _years_span(df: pd.DataFrame) -> float:
    if len(df.index) < 2:
        return 1.0
    try:
        delta = df.index[-1] - df.index[0]
        return max(delta.days / 365.25, 0.25)
    except Exception:
        return max(len(df) / 252.0, 0.25)


def _sortino(returns: np.ndarray, mar: float = 0.0) -> float:
    x = returns.astype(float) - mar
    downside = x[x < 0]
    if len(downside) == 0:
        return float("inf") if np.mean(returns) > mar else 0.0
    dsd = float(np.sqrt(np.mean(downside**2)))
    if dsd <= 1e-12:
        return 0.0
    return float((np.mean(returns) - mar) / dsd)


def _sharpe_se_lopez_de_prado(sharpe: float, n: int, skewness: float, kurt_pearson: float) -> float:
    """SE(SR) from Bailey & López de Prado (Pearson kurtosis = 3 for Gaussian)."""
    if n < 2:
        return float("nan")
    excess_kurt = kurt_pearson - 3.0
    inner = (
        1.0
        + 0.5 * sharpe**2
        - skewness * sharpe
        + (excess_kurt / 4.0) * sharpe**2
    ) / max(1, n - 1)
    return float(np.sqrt(max(inner, 0.0)))


def _probabilistic_sharpe_ratio(sharpe: float, se_sr: float, benchmark_sr: float = 0.0) -> float:
    """Lo (2014) PSR = Phi((SR_hat - SR*) / SE(SR))."""
    if se_sr <= 0 or np.isnan(se_sr):
        return float("nan")
    z = (sharpe - benchmark_sr) / se_sr
    return float(stats.norm.cdf(z))


def _deflated_sharpe_z(
    sharpe: float,
    n_trials: int,
    n_obs: int,
    skewness: float,
    kurt_pearson: float,
) -> tuple[float, float]:
    """
    Bailey–López de Prado style comparison to E[max SR] under multiple testing.
    Returns (z_statistic, one_sided_p_value_vs_luck).
    """
    if n_obs < 2 or n_trials < 1:
        return float("nan"), 1.0
    euler = 0.5772156649015329
    ln_n = np.log(max(float(n_trials), 2.0))
    expected_max = np.sqrt(2.0 * ln_n) - (np.log(np.pi) + euler) / (2.0 * np.sqrt(2.0 * ln_n))
    se = _sharpe_se_lopez_de_prado(sharpe, n_obs, skewness, kurt_pearson)
    if se <= 0 or np.isnan(se):
        return float("nan"), 1.0
    z = (sharpe - expected_max) / se
    p = float(1.0 - stats.norm.cdf(z))
    return float(z), max(0.0, min(1.0, p))


def _benjamini_hochberg(p_values: list[float]) -> list[float]:
    n = len(p_values)
    if n == 0:
        return []
    order = np.argsort(p_values)
    ranked = np.array(p_values, dtype=float)[order]
    q_vals = np.zeros(n)
    prev = 1.0
    for i in range(n - 1, -1, -1):
        rank = i + 1
        candidate = ranked[i] * n / rank
        prev = min(prev, candidate)
        q_vals[i] = prev
    out = np.zeros(n)
    out[order] = q_vals
    return out.tolist()


def _bootstrap_trade_metrics(
    returns: np.ndarray,
    years: float,
    n_sims: int = 8000,
    seed: int = 42,
) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    n = len(returns)
    if n < 2:
        return {"n": n, "mean_ci95": None, "sharpe_annual_ci95": None}
    means = np.empty(n_sims)
    sharpes = np.empty(n_sims)
    tpy = n / max(years, 0.25)
    for s in range(n_sims):
        sample = returns[rng.integers(0, n, size=n)]
        means[s] = float(np.mean(sample))
        std = float(np.std(sample, ddof=1))
        sr = (float(np.mean(sample)) / std * np.sqrt(tpy)) if std > 1e-12 else 0.0
        sharpes[s] = sr
    return {
        "n": n,
        "mean_trade_return_ci95_low": float(np.percentile(means, 2.5)),
        "mean_trade_return_ci95_high": float(np.percentile(means, 97.5)),
        "annualized_sharpe_trade_scaled_ci95_low": float(np.percentile(sharpes, 2.5)),
        "annualized_sharpe_trade_scaled_ci95_high": float(np.percentile(sharpes, 97.5)),
    }


def _max_consecutive_losses(returns: list[float]) -> int:
    m = 0
    cur = 0
    for r in returns:
        if r <= 0:
            cur += 1
            m = max(m, cur)
        else:
            cur = 0
    return m


def _bull_regime_fraction(df: pd.DataFrame, entry_indices: list[int]) -> float | None:
    if not entry_indices or "close" not in df.columns:
        return None
    close = df["close"].astype(float)
    sma200 = close.rolling(200, min_periods=200).mean()
    ok = 0
    for i in entry_indices:
        if i >= len(df) or pd.isna(sma200.iloc[i]):
            continue
        if float(close.iloc[i]) > float(sma200.iloc[i]):
            ok += 1
    return round(100.0 * ok / len(entry_indices), 2)


def run(
    *,
    bootstrap_sims: int = 8000,
) -> dict[str, Any]:
    """
    Deflated Sharpe uses the count of simultaneous (strategy × symbol) rows in this run as N trials.
    """
    universe: list[tuple[str, str, list[str], Any]] = [
        ("CRYPTO", "crypto_lane", ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD"], None),
        ("FOREX", "forex_lane", ["EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X"], None),
        ("EQUITY", "equity_lane", ["SPY", "QQQ", "NVDA", "MSFT"], None),
        ("COMMODITY", "commodity_lane", ["GLD", "SLV", "USO", "DBC"], None),
    ]

    strategies: list[tuple[str, Any]] = [
        ("crypto_liquidity_trap_reversion", CryptoLiquidityTrapReversionStrategy()),
        ("crypto_realized_skew_contrarian", CryptoRealizedSkewContrarianStrategy()),
        ("crypto_bb_squeeze_breakout_momentum", CryptoBbSqueezeBreakoutMomentumStrategy()),
        ("forex_range_reset_reversion", ForexRangeResetReversionStrategy()),
        ("forex_connors_rsi2_regime", ForexConnorsRsi2RegimeStrategy()),
        ("forex_trend_breakout_atr_confirm", ForexTrendBreakoutAtrConfirmStrategy()),
        ("equity_atr_gap_reclaim", EquityAtrGapReclaimStrategy()),
        ("equity_52w_high_pullback_momentum", Equity52wHighPullbackMomentumStrategy()),
        ("equity_low_vol_momentum_pullback", EquityLowVolMomentumPullbackStrategy()),
        ("commodity_breakout_failure_reversal", CommodityBreakoutFailureReversalStrategy()),
        ("commodity_vol_compression_trend_pullback", CommodityVolCompressionTrendPullbackStrategy()),
        ("commodity_mom12_1_trend_dip", CommodityMom121TrendDipStrategy()),
    ]

    lane_map = {
        "CRYPTO": [s for s in strategies if s[0].startswith("crypto_")],
        "FOREX": [s for s in strategies if s[0].startswith("forex_")],
        "EQUITY": [s for s in strategies if s[0].startswith("equity_")],
        "COMMODITY": [s for s in strategies if s[0].startswith("commodity_")],
    }

    raw_rows: list[dict[str, Any]] = []
    pvals: list[float] = []

    for asset_class, _, symbols, _ in universe:
        for strat_name, strat in lane_map[asset_class]:
            for symbol in symbols:
                df = _download(symbol)
                if df.empty:
                    continue
                signals = strat.generate_signals(df, symbol)
                rets, entries, exits = simulate_trade_returns(df, signals)
                if len(rets) < 5:
                    continue

                arr = np.asarray(rets, dtype=float)
                years = _years_span(df)
                tpy = len(rets) / max(years, 0.25)
                std = float(np.std(arr, ddof=1))
                mean_r = float(np.mean(arr))
                sharpe_ann = (mean_r / std * np.sqrt(tpy)) if std > 1e-12 else 0.0
                sk = float(stats.skew(arr, bias=False))
                kt = float(stats.kurtosis(arr, fisher=False, bias=False))

                tt = stats.ttest_1samp(arr, 0.0, alternative="two-sided")
                t_stat = float(tt.statistic)
                p_two = float(tt.pvalue)
                pvals.append(p_two)

                se_sr = _sharpe_se_lopez_de_prado(sharpe_ann, len(arr), sk, kt)
                psr = _probabilistic_sharpe_ratio(sharpe_ann, se_sr, 0.0)

                raw_rows.append(
                    {
                        "asset_class": asset_class,
                        "symbol": symbol,
                        "strategy_id": strat.NAME,
                        "n_trades": len(rets),
                        "years_sample": round(years, 3),
                        "mean_trade_return_pct": round(mean_r * 100.0, 4),
                        "std_trade_return_pct": round(std * 100.0, 4),
                        "skew_trade_returns": round(sk, 4),
                        "kurtosis_pearson": round(kt, 4),
                        "sortino_mar0": round(_sortino(arr, 0.0), 4)
                        if np.isfinite(_sortino(arr, 0.0))
                        else None,
                        "annualized_sharpe_trade_scaled": round(sharpe_ann, 4),
                        "_sharpe_ann_raw": sharpe_ann,
                        "_skew_raw": sk,
                        "_kurt_raw": kt,
                        "sharpe_se_lopez_de_prado": round(se_sr, 6) if np.isfinite(se_sr) else None,
                        "probabilistic_sharpe_ratio_vs0": round(psr, 4) if np.isfinite(psr) else None,
                        "ttest_mean_return_tstat": round(t_stat, 4),
                        "ttest_mean_return_pvalue_two_sided": round(p_two, 6),
                        "max_consecutive_losing_trades": _max_consecutive_losses(rets),
                        "pct_entries_bull_sma200": _bull_regime_fraction(df, entries),
                        "bootstrap": _bootstrap_trade_metrics(arr, years, n_sims=bootstrap_sims),
                    }
                )

    n_simultaneous = max(1, len(raw_rows))
    for row in raw_rows:
        dsr_z, dsr_p = _deflated_sharpe_z(
            float(row["_sharpe_ann_raw"]),
            n_simultaneous,
            int(row["n_trades"]),
            float(row["_skew_raw"]),
            float(row["_kurt_raw"]),
        )
        row["deflated_sharpe_z_vs_multiple_trials"] = round(dsr_z, 4) if np.isfinite(dsr_z) else None
        row["deflated_sharpe_pvalue"] = round(dsr_p, 6) if np.isfinite(dsr_p) else None
        row["n_multiple_tests_in_suite"] = n_simultaneous
        del row["_sharpe_ann_raw"]
        del row["_skew_raw"]
        del row["_kurt_raw"]

    bh = _benjamini_hochberg(pvals)
    for i, row in enumerate(raw_rows):
        row["ttest_bh_q_value"] = round(bh[i], 6) if i < len(bh) else None
        row["ttest_significant_5pct_fdr"] = bool(bh[i] < 0.05) if i < len(bh) else False

    fdr_summary = {
        "n_hypothesis_tests": len(bh),
        "min_bh_q_value": round(min(bh), 6) if bh else None,
        "n_significant_at_fdr_5pct": int(sum(1 for q in bh if q < 0.05)),
        "interpretation": (
            "Under simultaneous tests across all strategy×symbol rows in this suite, expect q-values > raw p-values. "
            "No individual mean-return t-test surviving BH FDR 5% is common — combine with OOS, "
            "walk-forward, and economic priors (TESTING_PROTOCOL.MD)."
        ),
    }

    # Summary: best by PSR and by FDR-significant mean
    top_psr = sorted(
        [r for r in raw_rows if r.get("probabilistic_sharpe_ratio_vs0") is not None],
        key=lambda x: float(x["probabilistic_sharpe_ratio_vs0"] or 0),
        reverse=True,
    )[:12]

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "fdr_multiple_testing_summary": fdr_summary,
        "methodology": {
            "deflated_sharpe_n_trials": n_simultaneous,
            "note_trade_sharpe": (
                "Annualized Sharpe uses IID trade scaling SR ≈ (μ/σ)·√(trades/year). "
                "Overlapping calendar risk and autocorrelation are not fully captured; "
                "use for relative ranking alongside t-test and FDR."
            ),
            "references": [
                "Bailey & López de Prado — Sharpe ratio estimation under non-IID returns",
                "Lo — Probabilistic Sharpe Ratio",
                "Benjamini & Hochberg — FDR control",
            ],
        },
        "results": raw_rows,
        "summary_top_psr": [
            {
                "strategy_id": r["strategy_id"],
                "symbol": r["symbol"],
                "probabilistic_sharpe_ratio_vs0": r.get("probabilistic_sharpe_ratio_vs0"),
                "annualized_sharpe_trade_scaled": r.get("annualized_sharpe_trade_scaled"),
                "ttest_bh_q_value": r.get("ttest_bh_q_value"),
                "n_trades": r.get("n_trades"),
            }
            for r in top_psr
        ],
    }

    out = Path(__file__).resolve().parent / "quant_validation_results.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload["summary_top_psr"], indent=2))
    print(f"\nFull report: {out} ({len(raw_rows)} validated series)")
    return payload


if __name__ == "__main__":
    run()
