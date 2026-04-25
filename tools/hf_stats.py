"""High-frequency performance statistics helpers.

This module provides lightweight, dependency-minimal implementations for
risk/quality metrics used by tests and reporting utilities.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from math import erf, exp, isfinite, sqrt
from statistics import mean, pstdev
from typing import Iterable


def _to_float_list(values: Iterable[float]) -> list[float]:
    out: list[float] = []
    for v in values:
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if isfinite(f):
            out.append(f)
    return out


def _std_sample(xs: list[float]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    mu = sum(xs) / n
    var = sum((x - mu) ** 2 for x in xs) / (n - 1)
    return sqrt(max(0.0, var))


def _normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + erf(x / sqrt(2.0)))


def _inv_normal_cdf(p: float) -> float:
    # Acklam approximation.
    if not 0.0 < p < 1.0:
        if p == 0.0:
            return float("-inf")
        if p == 1.0:
            return float("inf")
        raise ValueError("p must be in [0,1]")

    a = [
        -3.969683028665376e01,
        2.209460984245205e02,
        -2.759285104469687e02,
        1.383577518672690e02,
        -3.066479806614716e01,
        2.506628277459239e00,
    ]
    b = [
        -5.447609879822406e01,
        1.615858368580409e02,
        -1.556989798598866e02,
        6.680131188771972e01,
        -1.328068155288572e01,
    ]
    c = [
        -7.784894002430293e-03,
        -3.223964580411365e-01,
        -2.400758277161838e00,
        -2.549732539343734e00,
        4.374664141464968e00,
        2.938163982698783e00,
    ]
    d = [
        7.784695709041462e-03,
        3.224671290700398e-01,
        2.445134137142996e00,
        3.754408661907416e00,
    ]

    plow = 0.02425
    phigh = 1 - plow

    if p < plow:
        q = sqrt(-2 * __import__("math").log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1
        )
    if p > phigh:
        q = sqrt(-2 * __import__("math").log(1 - p))
        return -(
            ((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]
        ) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)

    q = p - 0.5
    r = q * q
    return (
        (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5])
        * q
        / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)
    )


def _z_quantile(p: float) -> float:
    return _inv_normal_cdf(p)


def _t_quantile(df: int, p: float) -> float:
    if df <= 0:
        raise ValueError("df must be positive")
    z = _z_quantile(p)
    g1 = (z**3 + z) / (4.0 * df)
    g2 = (5 * z**5 + 16 * z**3 + 3 * z) / (96.0 * (df**2))
    return z + g1 + g2


def _max_drawdown(pnls: Iterable[float]) -> tuple[float | None, list[float]]:
    xs = _to_float_list(pnls)
    if not xs:
        return (None, [])
    equity: list[float] = []
    running = 0.0
    peak = 0.0
    max_dd = 0.0
    for x in xs:
        running += x
        equity.append(running)
        if running > peak:
            peak = running
        dd = peak - running
        if dd > max_dd:
            max_dd = dd
    return (max_dd, equity)


def _ulcer_index(pnls: Iterable[float]) -> float | None:
    xs = _to_float_list(pnls)
    if not xs:
        return None
    running = 0.0
    peak = float("-inf")
    sq: list[float] = []
    for x in xs:
        running += x
        if running > peak:
            peak = running
        dd = max(0.0, peak - running)
        sq.append(dd * dd)
    return sqrt(sum(sq) / len(sq)) if sq else 0.0


def _ks_two_sample(a: Iterable[float], b: Iterable[float]) -> float:
    x = sorted(_to_float_list(a))
    y = sorted(_to_float_list(b))
    if not x or not y:
        return 0.0

    n, m = len(x), len(y)
    i = j = 0
    d_max = 0.0

    for v in sorted(set(x + y)):
        while i < n and x[i] <= v:
            i += 1
        while j < m and y[j] <= v:
            j += 1
        d_max = max(d_max, abs(i / n - j / m))

    return d_max


@dataclass
class HfMetrics:
    n: int
    win_rate: float | None
    profit_factor: float | None
    sharpe: float | None
    net_sharpe: float | None
    var_95: float | None
    cvar_95: float | None
    psr: float | None
    max_drawdown: float | None
    max_drawdown_pct: float | None
    ulcer_index: float | None


def compute_hf_metrics(pnls: Iterable[float], fee_bps: float = 0.0) -> HfMetrics:
    xs = _to_float_list(pnls)
    n = len(xs)
    if n == 0:
        return HfMetrics(0, None, None, None, None, None, None, None, None, None, None)

    wins = [x for x in xs if x > 0]
    losses = [x for x in xs if x < 0]
    win_rate = len(wins) / n

    gross_pos = sum(wins)
    gross_neg = -sum(losses)
    if gross_neg == 0:
        profit_factor = float("inf") if gross_pos > 0 else None
    else:
        profit_factor = gross_pos / gross_neg

    sigma = _std_sample(xs)
    mu = mean(xs)
    sharpe = (mu / sigma * sqrt(n)) if n >= 2 and sigma > 0 else None

    fee_per_trade = abs(fee_bps) / 100.0
    net = [x - fee_per_trade for x in xs]
    sigma_net = _std_sample(net)
    mu_net = mean(net)
    net_sharpe = (mu_net / sigma_net * sqrt(n)) if n >= 2 and sigma_net > 0 else None

    if n >= 2:
        srt = sorted(xs)
        idx = max(0, min(n - 1, int(0.05 * n)))
        var_95 = srt[idx]
        tail = [x for x in xs if x <= var_95]
        cvar_95 = mean(tail) if tail else var_95
    else:
        var_95 = None
        cvar_95 = None

    dd, _equity = _max_drawdown(xs)
    denom = max(1.0, sum(abs(x) for x in xs if x > 0))
    max_drawdown_pct = (dd / denom * 100.0) if dd is not None else None

    psr = None
    if sharpe is not None and n > 1:
        psr = _normal_cdf(sharpe)

    return HfMetrics(
        n=n,
        win_rate=win_rate,
        profit_factor=profit_factor,
        sharpe=sharpe,
        net_sharpe=net_sharpe,
        var_95=var_95,
        cvar_95=cvar_95,
        psr=psr,
        max_drawdown=dd,
        max_drawdown_pct=max_drawdown_pct,
        ulcer_index=_ulcer_index(xs),
    )


@dataclass
class ConceptDrift:
    ks_D: float
    distribution_shift: bool
    drift_alert: bool


def compute_concept_drift(
    dated_pnls: list[tuple[float, float]], split: str = "half"
) -> ConceptDrift:
    if len(dated_pnls) < 20:
        return ConceptDrift(ks_D=0.0, distribution_shift=False, drift_alert=False)
    ordered = sorted(dated_pnls, key=lambda x: x[0])
    if split == "half":
        cut = len(ordered) // 2
    else:
        cut = len(ordered) // 2
    a = [p for _, p in ordered[:cut]]
    b = [p for _, p in ordered[cut:]]
    d = _ks_two_sample(a, b)
    shift = d >= 0.35
    return ConceptDrift(ks_D=d, distribution_shift=shift, drift_alert=shift)


def compute_rolling_metrics(
    dated_pnls: list[tuple[float, float]], window_days: int = 30
) -> list[dict]:
    if len(dated_pnls) < 3:
        return []
    ordered = sorted(dated_pnls, key=lambda x: x[0])
    sec = max(1, int(window_days)) * 86400
    out: list[dict] = []
    for i, (ts, _p) in enumerate(ordered):
        start = ts - sec
        window = [p for t, p in ordered if start <= t <= ts]
        if len(window) < 3:
            continue
        m = compute_hf_metrics(window)
        out.append(
            {
                "ts": ts,
                "n_trades": m.n,
                "win_rate": m.win_rate,
                "sharpe": m.sharpe,
                "profit_factor": m.profit_factor,
                "max_drawdown_pct": m.max_drawdown_pct,
            }
        )
    return out


def compute_ac_metrics(picks: list[dict]) -> dict:
    buckets: dict[str, list[float]] = {}
    for p in picks:
        ac = str(p.get("asset_class", "")).upper()
        if ac in {"UNKNOWN", "", "NONE", "NULL"}:
            continue
        try:
            pnl = float(p.get("pnl_pct", 0.0))
        except (TypeError, ValueError):
            continue
        buckets.setdefault(ac, []).append(pnl)

    out: dict = {}
    for ac, pnls in buckets.items():
        m = compute_hf_metrics(pnls)
        d = asdict(m)
        out[ac] = d
    return out


def _parse_ts(v) -> float | None:
    if isinstance(v, (int, float)):
        return float(v)
    if not v:
        return None
    s = str(v).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(s).astimezone(timezone.utc).timestamp()
    except ValueError:
        return None


def compute_metrics(
    picks: list[dict], window_days: int = 30, fee_bps: float = 0.0
) -> dict:
    pnls = _to_float_list([p.get("pnl_pct", 0.0) for p in picks])
    dated: list[tuple[float, float]] = []
    for p in picks:
        ts = _parse_ts(p.get("closed_at"))
        if ts is None:
            continue
        try:
            pnl = float(p.get("pnl_pct", 0.0))
        except (TypeError, ValueError):
            continue
        dated.append((ts, pnl))

    hf = compute_hf_metrics(pnls, fee_bps=fee_bps)
    rolling = compute_rolling_metrics(dated, window_days=window_days)
    drift = compute_concept_drift(dated, split="half")

    return {
        "hf_metrics": asdict(hf),
        "rolling_metrics": rolling,
        "rolling_current": rolling[-1] if rolling else {"n_trades": 0},
        "concept_drift": asdict(drift),
        "by_asset_class": compute_ac_metrics(picks),
    }
