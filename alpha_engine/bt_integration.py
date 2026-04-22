"""bt (Backtesting-for-Python) integration wrapper.

Thin singleton around `bt` 1.1.5 for equal-weight and momentum strategy
construction plus bt.Result stats extraction.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

try:
    import bt  # type: ignore
    import pandas as pd  # type: ignore
    _BT_AVAILABLE = True
except Exception as exc:  # pragma: no cover
    logger.warning("bt import failed: %s", exc)
    bt = None  # type: ignore
    pd = None  # type: ignore
    _BT_AVAILABLE = False


_REBALANCE_MAP = {
    "daily": "RunDaily",
    "weekly": "RunWeekly",
    "monthly": "RunMonthly",
    "quarterly": "RunQuarterly",
    "yearly": "RunYearly",
}


class BTIntegrator:
    """Singleton wrapper exposing bt.Strategy builders and run helpers."""

    def __init__(self) -> None:
        self.available = _BT_AVAILABLE

    # ------------------------------------------------------------------ helpers
    def _run_algo(self, rebalance: str) -> Optional[Any]:
        """Resolve a rebalance keyword to a bt.algos Run* instance."""
        if not self.available:
            return None
        key = (rebalance or "monthly").lower()
        algo_name = _REBALANCE_MAP.get(key, "RunMonthly")
        return getattr(bt.algos, algo_name)()

    # --------------------------------------------------------------- strategies
    def equal_weight_strategy(
        self, name: str, rebalance: str = "monthly"
    ) -> Optional[Any]:
        """Build an equal-weight bt.Strategy with the given rebalance cadence."""
        if not self.available:
            logger.warning("equal_weight_strategy: bt unavailable")
            return None
        try:
            run_algo = self._run_algo(rebalance)
            algos = [
                run_algo,
                bt.algos.SelectAll(),
                bt.algos.WeighEqually(),
                bt.algos.Rebalance(),
            ]
            return bt.Strategy(name, algos)
        except Exception as exc:
            logger.warning("equal_weight_strategy failed: %s", exc)
            return None

    def momentum_strategy(
        self,
        name: str,
        lookback_months: int = 6,
        top_n: Optional[int] = None,
        rebalance: str = "monthly",
    ) -> Optional[Any]:
        """Build a momentum-ranked bt.Strategy using SelectMomentum top-N."""
        if not self.available:
            logger.warning("momentum_strategy: bt unavailable")
            return None
        try:
            run_algo = self._run_algo(rebalance)
            lookback = pd.DateOffset(months=int(max(1, lookback_months)))
            algos: List[Any] = [
                run_algo,
                bt.algos.SelectAll(),
                bt.algos.SelectMomentum(
                    n=int(top_n) if top_n else 1,
                    lookback=lookback,
                ),
                bt.algos.WeighEqually(),
                bt.algos.Rebalance(),
            ]
            return bt.Strategy(name, algos)
        except Exception as exc:
            logger.warning("momentum_strategy failed: %s", exc)
            return None

    # ------------------------------------------------------------------- runner
    def run_backtest(self, strategy: Any, prices_df: Any) -> Optional[Any]:
        """Run a single bt.Strategy against a prices DataFrame."""
        if not self.available or strategy is None:
            return None
        try:
            backtest = bt.Backtest(strategy, prices_df)
            return bt.run(backtest)
        except Exception as exc:
            logger.warning("run_backtest failed: %s", exc)
            return None

    def compare(self, strategies: List[Any], prices_df: Any) -> Optional[Any]:
        """Run multiple strategies on the same prices and return a merged Result."""
        if not self.available or not strategies:
            return None
        try:
            backtests = [bt.Backtest(s, prices_df) for s in strategies if s is not None]
            if not backtests:
                return None
            return bt.run(*backtests)
        except Exception as exc:
            logger.warning("compare failed: %s", exc)
            return None

    # -------------------------------------------------------------- stat helper
    @staticmethod
    def _first_value(stats: Any, keys: List[str]) -> Optional[float]:
        for key in keys:
            if key in stats.index:
                try:
                    val = stats.loc[key]
                    if hasattr(val, "iloc"):
                        val = val.iloc[0]
                    if val is None:
                        continue
                    fv = float(val)
                    if fv != fv:  # NaN
                        continue
                    return fv
                except Exception:
                    continue
        return None

    def extract_stats(self, result: Any) -> Dict[str, Optional[float]]:
        """Pull CAGR, Sharpe, max DD, total return, win rate from a bt.Result."""
        out: Dict[str, Optional[float]] = {
            "cagr": None,
            "sharpe": None,
            "max_drawdown": None,
            "total_return": None,
            "win_rate": None,
        }
        if not self.available or result is None:
            return out
        try:
            stats = getattr(result, "stats", None)
            if stats is None:
                return out
            out["cagr"] = self._first_value(stats, ["cagr"])
            out["sharpe"] = self._first_value(
                stats, ["daily_sharpe", "monthly_sharpe", "yearly_sharpe"]
            )
            out["max_drawdown"] = self._first_value(stats, ["max_drawdown"])
            out["total_return"] = self._first_value(stats, ["total_return"])
            out["win_rate"] = self._win_rate_from_prices(result)
        except Exception as exc:
            logger.warning("extract_stats failed: %s", exc)
        return out

    @staticmethod
    def _win_rate_from_prices(result: Any) -> Optional[float]:
        """Compute daily-return win rate from the Result equity curve."""
        try:
            prices = getattr(result, "prices", None)
            if prices is None or len(prices) < 2:
                return None
            series = prices.iloc[:, 0] if hasattr(prices, "iloc") else prices
            rets = series.pct_change().dropna()
            if len(rets) == 0:
                return None
            return float((rets > 0).sum()) / float(len(rets))
        except Exception:
            return None


_INSTANCE: Optional[BTIntegrator] = None


def get_bt_integrator() -> BTIntegrator:
    """Return the process-wide BTIntegrator singleton."""
    global _INSTANCE
    if _INSTANCE is None:
        _INSTANCE = BTIntegrator()
    return _INSTANCE


available = _BT_AVAILABLE


if __name__ == "__main__":
    inst = get_bt_integrator()
    print(f"bt_integration available: {inst.available}")
