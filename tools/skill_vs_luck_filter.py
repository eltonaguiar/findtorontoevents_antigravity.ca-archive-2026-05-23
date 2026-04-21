"""Skill-vs-luck filter for trader/strategy performance.

Input: any iterable of "traders" where each trader has a sequence of per-trade
returns. Output: a ranking with statistical confidence that each trader's edge
is not random.

Statistical test layered on three checks (all must pass):

  1. Sample-size floor       n_trades >= min_n (default 30)
  2. Bonferroni-corrected    z-score of mean return / (sigma/sqrt(n))
     significance            with alpha adjusted for multiple testing:
                             p_threshold = alpha / n_traders_tested
  3. Deflated Sharpe         Bailey-Prado deflated Sharpe ratio accounting
                             (DSR, optional)            for skew, kurtosis, sample size, and the number of
                             trials. DSR > 0.95 -> edge likely real.

Why this exists
---------------
Our cycles 3-9 perf-reviews repeatedly flagged strategies with seemingly-positive
stats that turned out to be noise. Bonferroni/DSR is the standard answer in
quantitative finance. Applying it here lets us separate "strategies with real
edge" from "strategies that got lucky in the rolling window."

Polymarket wallet use case
--------------------------
The same math works on prediction-market traders. Per-trader data shape for
Polymarket: a list of {market_id, outcome_price_at_entry, size, realized_outcome}
becomes a list of per-trade returns = (realized_outcome - outcome_price_at_entry) /
outcome_price_at_entry. Feed that into score_trader(). See
tools/polymarket_wallet_fetcher.py for the fetcher skeleton.
"""
from __future__ import annotations

import math
import statistics
from typing import Iterable


def _safe_stdev(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    try:
        return statistics.stdev(xs)
    except statistics.StatisticsError:
        return 0.0


def _z_score(returns: list[float]) -> float:
    """Standard z-score on the mean: sqrt(n) * mean / stdev."""
    n = len(returns)
    if n < 2:
        return 0.0
    mu = sum(returns) / n
    sd = _safe_stdev(returns)
    if sd == 0.0:
        return 0.0
    return math.sqrt(n) * mu / sd


def _normal_cdf(z: float) -> float:
    """Standard normal CDF via erf (no scipy dependency)."""
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def _p_from_z(z: float) -> float:
    """Two-sided p-value for a z-score."""
    return 2.0 * (1.0 - _normal_cdf(abs(z)))


def _skew_kurtosis(returns: list[float]) -> tuple[float, float]:
    """Sample skew (gamma1) and excess kurtosis (gamma2)."""
    n = len(returns)
    if n < 4:
        return 0.0, 0.0
    mu = sum(returns) / n
    sd = _safe_stdev(returns)
    if sd == 0.0:
        return 0.0, 0.0
    m3 = sum((x - mu) ** 3 for x in returns) / n
    m4 = sum((x - mu) ** 4 for x in returns) / n
    skew = m3 / (sd ** 3)
    kurt_excess = m4 / (sd ** 4) - 3.0
    return skew, kurt_excess


def _deflated_sharpe_ratio(returns: list[float], n_trials: int = 1) -> float:
    """Bailey-Prado (2014) Deflated Sharpe Ratio.

    Returns probability that the true SR is > 0, given observed SR, sample
    skew/kurtosis, sample size, and the number of trials (strategies tested).

    Reference: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551
    """
    n = len(returns)
    if n < 4 or n_trials < 1:
        return 0.0
    sd = _safe_stdev(returns)
    if sd == 0.0:
        return 0.0
    mu = sum(returns) / n
    sr = mu / sd  # Sharpe per trade
    skew, kurt = _skew_kurtosis(returns)

    # Expected max of N Sharpes drawn from a null (SR=0) distribution,
    # approximation from Bailey-Prado eq. (7):
    #   sr_max_null ~ sqrt(2*ln(N)) - (ln(ln(N)) + ln(4*pi)) / (2*sqrt(2*ln(N)))
    # For N >= 2.
    if n_trials >= 2:
        ln_n = math.log(n_trials)
        root = math.sqrt(2.0 * ln_n)
        gamma = 0.5772156649  # Euler-Mascheroni
        sr_max_null = root - (math.log(ln_n) + math.log(4.0 * math.pi)) / (2.0 * root) + gamma / root
    else:
        sr_max_null = 0.0

    # Denominator of DSR test stat (variance of the SR estimator):
    #   var(SR) = (1 - skew*SR + (kurt-1)/4 * SR^2) / (n-1)
    # This formula can go NEGATIVE when excess kurtosis < 1 and SR is large
    # (a known pathology with low-kurtosis return series). Fall back to the
    # i.i.d. Gaussian approximation var(SR) = (1 + SR^2/2) / (n-1) in that case.
    var_sr_raw = (1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr ** 2) / max(n - 1, 1)
    if var_sr_raw <= 0:
        var_sr = (1.0 + 0.5 * sr ** 2) / max(n - 1, 1)
    else:
        var_sr = var_sr_raw
    dsr_stat = (sr - sr_max_null) / math.sqrt(var_sr)
    return _normal_cdf(dsr_stat)


def score_trader(
    trader_id: str,
    returns: Iterable[float],
    n_trials: int = 1,
    min_n: int = 30,
    alpha: float = 0.05,
) -> dict:
    """Score a single trader. Returns a dict with all computed metrics."""
    rs = [float(r) for r in returns if r is not None]
    n = len(rs)
    if n == 0:
        return {
            "trader_id": trader_id,
            "n": 0,
            "skill_verified": False,
            "fail_reasons": ["no_returns"],
            "checks": {"sample_size": False, "bonferroni_p": False, "deflated_sharpe": False},
        }

    mu = sum(rs) / n
    sd = _safe_stdev(rs)
    sr = (mu / sd) if sd > 0 else 0.0
    cum_return = sum(rs)
    z = _z_score(rs)
    p = _p_from_z(z)
    p_threshold = alpha / max(n_trials, 1)  # Bonferroni
    dsr = _deflated_sharpe_ratio(rs, n_trials=n_trials)
    skew, kurt = _skew_kurtosis(rs)

    # Three-check skill verdict
    checks = {
        "sample_size": n >= min_n,
        "bonferroni_p": p < p_threshold and mu > 0,
        "deflated_sharpe": dsr > 0.95,
    }
    skill = all(checks.values())
    reason = [k for k, v in checks.items() if not v]

    return {
        "trader_id": trader_id,
        "n": n,
        "mean_return": round(mu, 6),
        "stdev": round(sd, 6),
        "sharpe_per_trade": round(sr, 4),
        "sharpe_annualized_365": round(sr * math.sqrt(365), 4) if sr else 0.0,
        "cum_return": round(cum_return, 4),
        "z_score": round(z, 3),
        "p_value": round(p, 6),
        "p_threshold_bonferroni": round(p_threshold, 6),
        "deflated_sharpe_prob": round(dsr, 4),
        "skew": round(skew, 3),
        "kurtosis_excess": round(kurt, 3),
        "checks": checks,
        "skill_verified": skill,
        "fail_reasons": reason,
    }


def rank_traders(
    traders: dict[str, list[float]],
    min_n: int = 30,
    alpha: float = 0.05,
) -> list[dict]:
    """Score all traders; n_trials = number of traders (Bonferroni)."""
    n_trials = len(traders)
    scored = [score_trader(tid, rs, n_trials=n_trials, min_n=min_n, alpha=alpha)
              for tid, rs in traders.items()]
    # Sort: skill-verified first, then by deflated Sharpe prob, then by z
    scored.sort(key=lambda s: (
        -int(s.get("skill_verified", False)),
        -s.get("deflated_sharpe_prob", 0.0),
        -s.get("z_score", 0.0),
    ))
    return scored


def summarize(scored: list[dict]) -> dict:
    """Aggregate: how many traders passed all three checks?"""
    total = len(scored)
    verified = [s for s in scored if s.get("skill_verified")]
    passed_sample = sum(1 for s in scored if s.get("checks", {}).get("sample_size"))
    passed_bonf = sum(1 for s in scored if s.get("checks", {}).get("bonferroni_p"))
    passed_dsr = sum(1 for s in scored if s.get("checks", {}).get("deflated_sharpe"))
    return {
        "total_tested": total,
        "skill_verified_n": len(verified),
        "skill_verified_ids": [v["trader_id"] for v in verified],
        "gate_breakdown": {
            "passed_sample_size": passed_sample,
            "passed_bonferroni": passed_bonf,
            "passed_deflated_sharpe": passed_dsr,
        },
    }


if __name__ == "__main__":
    import argparse
    import json

    ap = argparse.ArgumentParser(description="Run skill-vs-luck filter on any trader dataset.")
    ap.add_argument("--source", choices=["our_strategies", "our_copy_traders", "json"], default="our_strategies")
    ap.add_argument("--json-path", default=None, help="Path to JSON {trader_id: [returns]} if --source=json")
    ap.add_argument("--min-n", type=int, default=30)
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--top", type=int, default=20)
    args = ap.parse_args()

    traders: dict[str, list[float]] = {}

    if args.source == "our_strategies":
        # Build per-strategy return list from dashboard_payload recent_closed.
        from collections import defaultdict
        dp = json.load(open("audit_trail/data/dashboard_payload.json", "r", encoding="utf-8"))
        bs: dict[str, list] = defaultdict(list)
        for p in dp["picks"]["recent_closed"]:
            if p.get("pnl_pct") is None:
                continue
            sid = p.get("strategy") or p.get("source_system") or "unk"
            bs[sid].append(float(p["pnl_pct"]))
        traders = dict(bs)
    elif args.source == "our_copy_traders":
        # Per-trader returns from copy-trader ledger (best-effort; falls back empty).
        from collections import defaultdict
        dp = json.load(open("audit_trail/data/dashboard_payload.json", "r", encoding="utf-8"))
        bs: dict[str, list] = defaultdict(list)
        for p in dp["picks"]["recent_closed"]:
            if p.get("pnl_pct") is None:
                continue
            src = p.get("source_system") or ""
            if "copy" in src.lower() or "trader" in src.lower() or "copytrader" in src.lower():
                tid = p.get("copy_trader_id") or p.get("source_system") or "unk"
                bs[tid].append(float(p["pnl_pct"]))
        traders = dict(bs)
    elif args.source == "json":
        if not args.json_path:
            ap.error("--json-path required with --source=json")
        traders = json.load(open(args.json_path, "r", encoding="utf-8"))

    ranked = rank_traders(traders, min_n=args.min_n, alpha=args.alpha)
    summary = summarize(ranked)

    print(json.dumps({"summary": summary, "top": ranked[: args.top]}, indent=2))
