"""
Empirical Bayes win-probability from closed trades (Beta–Binomial shrinkage).

Aligned with Downloads/empirical_bayes_scorer.py — hierarchical shrinkage and Wilson bands.
"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any


def _apply_net_loser_cap(score: float, forward_wr: float, avg_pnl_pct: float) -> tuple[float, str | None]:
    """Cap the score for strategies that pick winners often but lose money.

    The 2026-04-11 cross-peer audit found 4 independent reports converging
    on the same finding: high scores on net-loser strategies are the root
    of the admission problem. Score-to-trust correlation < 0.3 today.

    Cap rules:
      - If forward_wr * avg_pnl_pct < 0 (positive WR but negative avg pnl),
        clamp to 60.
      - If avg_pnl_pct < -1.0% unconditionally, clamp to 50.

    Returns (capped_score, reason_or_none).
    """
    # 2026-04-11: thresholds updated to PERCENT form per canonical pnl_pct convention.
    # Previous values (-0.01 etc.) were 100x too aggressive.
    if avg_pnl_pct is None:
        return score, None
    try:
        wr = float(forward_wr or 0)
        avg = float(avg_pnl_pct or 0)
    except (TypeError, ValueError):
        return score, None

    if avg < -1.0:  # avg pnl below -1% (percent form)
        capped = min(score, 50.0)
        if capped < score:
            return capped, f"net_loser_avg_pnl<{avg:.4f}"
        return score, None
    if wr > 0 and avg < 0:
        capped = min(score, 60.0)
        if capped < score:
            return capped, f"asymmetric_loss_wr={wr:.2f}_avg={avg:.4f}"
        return score, None
    return score, None


def _pnl_win(t: dict) -> bool | None:
    pnl = t.get("pnl_pct")
    if pnl is not None:
        try:
            return float(pnl) > 0
        except (TypeError, ValueError):
            pass
    w = t.get("won")
    if isinstance(w, bool):
        return w
    if w is not None:
        return str(w).lower() in ("1", "true", "yes", "win")
    return None


def _strategy_name(t: dict) -> str:
    """Match dashboard `strategy` and forward-test `algorithm` fields."""
    s = t.get("strategy")
    if s is not None and str(s).strip():
        return str(s).strip()
    a = t.get("algorithm")
    if a is not None and str(a).strip():
        return str(a).strip()
    return "unknown"


def _calc_wr(trades: list[dict]) -> float:
    if not trades:
        return 0.44
    wins = 0
    n = 0
    for t in trades:
        ww = _pnl_win(t)
        if ww is None:
            continue
        n += 1
        if ww:
            wins += 1
    return wins / n if n > 0 else 0.44


class EmpiricalBayesScorer:
    PRIOR_STRENGTH = 20.0

    def __init__(self, closed_trades: list[dict]):
        self.trades = [t for t in closed_trades if isinstance(t, dict)]
        self.global_wr = _calc_wr(self.trades)

        self._by_strategy: dict[str, list[dict]] = defaultdict(list)
        self._by_strat_sym: dict[str, list[dict]] = defaultdict(list)
        self._by_strat_sym_dir: dict[str, list[dict]] = defaultdict(list)
        self._by_strat_dir: dict[str, list[dict]] = defaultdict(list)
        self._by_asset_dir: dict[str, list[dict]] = defaultdict(list)

        for t in self.trades:
            strat = _strategy_name(t)
            sym = str(t.get("symbol") or "unknown").upper()
            direction = str(t.get("direction") or "LONG").upper()
            asset = str(t.get("asset_class") or "CRYPTO").upper()

            self._by_strategy[strat].append(t)
            self._by_strat_sym["%s|%s" % (strat, sym)].append(t)
            self._by_strat_sym_dir["%s|%s|%s" % (strat, sym, direction)].append(t)
            self._by_strat_dir["%s|%s" % (strat, direction)].append(t)
            self._by_asset_dir["%s|%s" % (asset, direction)].append(t)

    def _shrink(self, observed_wr: float, n: int, prior_wr: float) -> float:
        ps = self.PRIOR_STRENGTH
        return (n * observed_wr + ps * prior_wr) / (n + ps) if (n + ps) > 0 else prior_wr

    @staticmethod
    def _calc_avg_pnl(trades: list[dict]) -> float | None:
        """Return mean pnl_pct across trades that have the field, or None."""
        vals = []
        for t in trades:
            pnl = t.get("pnl_pct")
            if pnl is not None:
                try:
                    vals.append(float(pnl))
                except (TypeError, ValueError):
                    pass
        return sum(vals) / len(vals) if vals else None

    def win_prob(
        self,
        symbol: str,
        strategy: str,
        direction: str = "LONG",
        asset_class: str = "CRYPTO",
        avg_pnl_pct: float | None = None,
    ) -> dict[str, Any]:
        sym = str(symbol or "").upper()
        strat = str(strategy or "")
        direction = str(direction or "LONG").upper()
        asset_class = str(asset_class or "CRYPTO").upper()

        key_ssd = "%s|%s|%s" % (strat, sym, direction)
        ssd_trades = self._by_strat_sym_dir.get(key_ssd, [])
        n_ssd = len(ssd_trades)
        ssd_wr = _calc_wr(ssd_trades) if n_ssd > 0 else None

        key_ss = "%s|%s" % (strat, sym)
        ss_trades = self._by_strat_sym.get(key_ss, [])
        n_ss = len(ss_trades)
        ss_wr = _calc_wr(ss_trades) if n_ss > 0 else None

        key_sd = "%s|%s" % (strat, direction)
        sd_trades = self._by_strat_dir.get(key_sd, [])
        n_sd = len(sd_trades)
        sd_wr = _calc_wr(sd_trades) if n_sd > 0 else None

        strat_trades = self._by_strategy.get(strat, [])
        n_strat = len(strat_trades)
        strat_wr = _calc_wr(strat_trades) if n_strat > 0 else None

        key_ad = "%s|%s" % (asset_class, direction)
        ad_trades = self._by_asset_dir.get(key_ad, [])
        n_ad = len(ad_trades)
        ad_wr = _calc_wr(ad_trades) if n_ad > 0 else None

        if n_ssd >= 5 and ssd_wr is not None:
            prior_ss = ss_wr if ss_wr is not None else (strat_wr if strat_wr is not None else self.global_wr)
            prob_ssd = self._shrink(ssd_wr, n_ssd, prior_ss)
            prob_ss = (
                self._shrink(ss_wr, n_ss, strat_wr if strat_wr is not None else self.global_wr)
                if ss_wr is not None and n_ss > 0
                else None
            )
            prob_strat = (
                self._shrink(strat_wr, n_strat, self.global_wr)
                if strat_wr is not None and n_strat > 0
                else self.global_wr
            )
            final = 0.5 * prob_ssd + 0.3 * (prob_ss or prob_strat) + 0.2 * prob_strat
            n_used = n_ssd
            tier = "SYMBOL_STRATEGY_DIRECTION"
            _matched_trades = ssd_trades
        elif n_ss >= 5 and ss_wr is not None:
            prob_ss = self._shrink(ss_wr, n_ss, strat_wr if strat_wr is not None else self.global_wr)
            prob_strat = (
                self._shrink(strat_wr, n_strat, self.global_wr)
                if strat_wr is not None and n_strat > 0
                else self.global_wr
            )
            final = 0.5 * prob_ss + 0.3 * prob_strat + 0.2 * self.global_wr
            n_used = n_ss
            tier = "SYMBOL_STRATEGY"
            _matched_trades = ss_trades
        elif n_sd >= 5 and sd_wr is not None:
            prob_sd = self._shrink(sd_wr, n_sd, strat_wr if strat_wr is not None else self.global_wr)
            prob_strat = (
                self._shrink(strat_wr, n_strat, self.global_wr)
                if strat_wr is not None and n_strat > 0
                else self.global_wr
            )
            final = 0.5 * prob_sd + 0.3 * prob_strat + 0.2 * self.global_wr
            n_used = n_sd
            tier = "STRATEGY_DIRECTION"
            _matched_trades = sd_trades
        elif n_strat >= 5 and strat_wr is not None:
            final = self._shrink(strat_wr, n_strat, self.global_wr)
            n_used = n_strat
            tier = "STRATEGY"
            _matched_trades = strat_trades
        elif n_ad >= 5 and ad_wr is not None:
            final = self._shrink(ad_wr, n_ad, self.global_wr)
            n_used = n_ad
            tier = "ASSET_DIRECTION"
            _matched_trades = ad_trades
        else:
            final = self.global_wr
            n_used = max(n_ssd, n_ss, n_sd, n_strat, n_ad, 0)
            tier = "GLOBAL_PRIOR"
            _matched_trades = strat_trades or []

        # Resolve avg_pnl_pct: caller-supplied overrides computed value.
        if avg_pnl_pct is None:
            avg_pnl_pct = self._calc_avg_pnl(_matched_trades)

        # Apply net-loser score cap (cap operates on 0-100 scale; win_prob is 0-1).
        score_100, cap_reason = _apply_net_loser_cap(
            score=final * 100.0,
            forward_wr=final,
            avg_pnl_pct=avg_pnl_pct,
        )
        final = score_100 / 100.0

        if n_used > 0:
            z = 1.96
            denom = 1 + z**2 / n_used
            center = (final + z**2 / (2 * n_used)) / denom
            spread = z * math.sqrt((final * (1 - final) + z**2 / (4 * n_used)) / n_used) / denom
            ci_low = max(0.0, center - spread)
            ci_high = min(1.0, center + spread)
        else:
            ci_low = max(0.0, final - 0.15)
            ci_high = min(1.0, final + 0.15)

        result: dict[str, Any] = {
            "win_prob": round(final, 4),
            "n_trades": n_used,
            "tier": tier,
            "ci_95_low": round(ci_low, 4),
            "ci_95_high": round(ci_high, 4),
            "confidence_band": round(ci_high - ci_low, 4),
            "shrinkage_applied": n_used < 20,
            "global_prior": round(self.global_wr, 4),
            "score_cap_reason": cap_reason,
        }
        return result
