"""Recovery Orchestrator for regime-aware prediction-to-trade transformation.

This module adds a lightweight 6-agent architecture on top of existing
project components:
 - alpha_engine.regime_detector.detect_regime
 - audit_trail.tpsl_policy ATR TP/SL + sizing helpers

It is intentionally dependency-light so it can run in CI and staging quickly.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import log2
from typing import Any, Optional

from alpha_engine.regime_detector import detect_regime
from alpha_engine.risk_manager import (
    adjust_sl_multiplier_from_recent_trades,
    apply_high_vol_adjustment,
    calculate_qty,
    calculate_sl_tp,
    calculate_tp1,
    multipliers_for_asset_class,
)


@dataclass(frozen=True)
class RegimeReport:
    regime: str
    confidence: float
    entropy: float
    volatility_cluster_ratio: float
    direction_suggested: str
    metrics: dict[str, Any]


@dataclass(frozen=True)
class TradePlan:
    allow_trade: bool
    reason: str
    entry_price: float
    stop_loss: float
    take_profit_1: float
    take_profit_2: float
    risk_reward: float
    qty: float
    slippage_bps_est: float
    capital_preservation_mode: bool
    metadata: dict[str, Any]


class MarketRegimeDetectorAgent:
    """Classifies regime and computes extra diagnostics."""

    def evaluate(self, closes: list[float], fear_greed: int = 50) -> RegimeReport:
        base = detect_regime(closes, fear_greed=fear_greed)
        returns = self._returns(closes)
        entropy = self._shannon_entropy(returns[-40:])
        vol_cluster_ratio = self._volatility_cluster_ratio(returns)
        return RegimeReport(
            regime=str(base.get("regime", "UNKNOWN")),
            confidence=float(base.get("confidence", 0.0)),
            entropy=round(entropy, 4),
            volatility_cluster_ratio=round(vol_cluster_ratio, 4),
            direction_suggested=str(base.get("direction_suggested", "BOTH")),
            metrics=dict(base.get("metrics", {})),
        )

    @staticmethod
    def _returns(closes: list[float]) -> list[float]:
        if len(closes) < 2:
            return []
        out: list[float] = []
        for i in range(1, len(closes)):
            prev = closes[i - 1]
            curr = closes[i]
            if prev:
                out.append((curr - prev) / prev)
        return out

    @staticmethod
    def _shannon_entropy(returns: list[float], bins: int = 8) -> float:
        if len(returns) < bins:
            return 0.0
        lo, hi = min(returns), max(returns)
        if hi <= lo:
            return 0.0
        width = (hi - lo) / bins
        counts = [0] * bins
        for r in returns:
            idx = int((r - lo) / width)
            if idx >= bins:
                idx = bins - 1
            counts[idx] += 1
        total = sum(counts)
        if total <= 0:
            return 0.0
        ent = 0.0
        for c in counts:
            if c <= 0:
                continue
            p = c / total
            ent -= p * log2(p)
        return ent

    @staticmethod
    def _volatility_cluster_ratio(returns: list[float], lookback: int = 20) -> float:
        if len(returns) < lookback * 2:
            return 1.0
        abs_ret = [abs(x) for x in returns]
        recent = abs_ret[-lookback:]
        prev = abs_ret[-(lookback * 2):-lookback]
        prev_avg = (sum(prev) / len(prev)) if prev else 0.0
        if prev_avg <= 0:
            return 1.0
        return (sum(recent) / len(recent)) / prev_avg


class AssetSignalGeneratorAgent:
    """Produces regime-aligned TP/SL multipliers per asset class."""

    def multipliers_for(self, asset_class: str, regime: RegimeReport) -> tuple[float, float]:
        sl_mult, tp_mult = multipliers_for_asset_class(asset_class)
        # In high turbulence, widen stop and trim target modestly to improve fill probability.
        if regime.regime in ("HIGH_VOLATILITY", "CRISIS", "CHOPPY_WIDE"):
            sl_mult *= 1.15
            tp_mult *= 0.95
        # In low volatility, tighten stop and keep target disciplined.
        if regime.regime in ("LOW_VOLATILITY", "CHOPPY_TIGHT"):
            sl_mult *= 0.9
            tp_mult *= 0.9
        return sl_mult, tp_mult


class RiskPositionSizingAgent:
    """Computes ATR-based position size with recovery protections."""

    def size(
        self,
        *,
        equity: float,
        risk_pct: float,
        atr_value: float,
        sl_mult: float,
        contract_multiplier: float,
        consecutive_losses: int,
        drawdown_pct: float,
    ) -> tuple[float, bool]:
        cap_mode = consecutive_losses >= 3 or drawdown_pct > 0.05
        effective_risk = min(risk_pct, 0.02)
        if cap_mode:
            effective_risk *= 0.5
        qty = calculate_qty(
            equity=equity,
            risk_pct=effective_risk,
            atr_value=atr_value,
            sl_mult=sl_mult,
            contract_multiplier=contract_multiplier,
        )
        return qty, cap_mode


class CorrelationPortfolioRiskAgent:
    """Simple concentration guard using pairwise correlation limits."""

    def allows_trade(
        self,
        symbol: str,
        side: str,
        open_positions: list[dict[str, Any]],
        correlations: dict[tuple[str, str], float],
        threshold: float = 0.8,
    ) -> tuple[bool, str]:
        for p in open_positions:
            existing_symbol = str(p.get("symbol", ""))
            if not existing_symbol:
                continue
            key = (symbol, existing_symbol)
            inv_key = (existing_symbol, symbol)
            corr = correlations.get(key, correlations.get(inv_key, 0.0))
            if abs(corr) >= threshold and str(p.get("side", "")).upper() == str(side).upper():
                return False, f"correlated_exposure:{existing_symbol}:{corr:.2f}"
        return True, "ok"


class PerformanceFeedbackAgent:
    """Maintains disabled signal families from rolling performance."""

    def disabled_signal_types(
        self,
        stats_by_signal: dict[str, dict[str, float]],
        min_win_rate: float = 0.45,
        min_profit_factor: float = 1.0,
    ) -> set[str]:
        disabled: set[str] = set()
        for signal_type, s in stats_by_signal.items():
            wr = float(s.get("win_rate", 0.0))
            pf = float(s.get("profit_factor", 0.0))
            n = int(s.get("n", 0))
            if n >= 20 and (wr < min_win_rate or pf < min_profit_factor):
                disabled.add(signal_type)
        return disabled


class ExecutionSlippageAgent:
    """Produces a slippage estimate in bps."""

    def estimate_bps(self, atr_pct: float, low_liquidity: bool = False) -> float:
        base = max(1.0, atr_pct * 10.0)  # ~0.1 * ATR% converted to bps
        if low_liquidity:
            base *= 1.5
        return round(base, 2)


class RecoveryOrchestrator:
    """Coordinates 6-agent workflow into a trade plan."""

    def __init__(self) -> None:
        self.regime_agent = MarketRegimeDetectorAgent()
        self.signal_agent = AssetSignalGeneratorAgent()
        self.risk_agent = RiskPositionSizingAgent()
        self.correlation_agent = CorrelationPortfolioRiskAgent()
        self.feedback_agent = PerformanceFeedbackAgent()
        self.execution_agent = ExecutionSlippageAgent()

    def build_trade_plan(
        self,
        *,
        symbol: str,
        asset_class: str,
        side: str,
        entry_price: float,
        atr_value: float,
        closes: list[float],
        confidence: float,
        equity: float,
        contract_multiplier: float,
        tick_size: float,
        consecutive_losses: int,
        drawdown_pct: float,
        open_positions: Optional[list[dict[str, Any]]] = None,
        correlations: Optional[dict[tuple[str, str], float]] = None,
        signal_type: str = "unknown",
        stats_by_signal: Optional[dict[str, dict[str, float]]] = None,
        recent_trades: Optional[list[dict[str, Any]]] = None,
        fear_greed: int = 50,
    ) -> TradePlan:
        open_positions = open_positions or []
        correlations = correlations or {}
        stats_by_signal = stats_by_signal or {}
        recent_trades = recent_trades or []

        if entry_price <= 0 or atr_value <= 0 or len(closes) < 30:
            return TradePlan(
                allow_trade=False,
                reason="insufficient_inputs",
                entry_price=entry_price,
                stop_loss=0.0,
                take_profit_1=0.0,
                take_profit_2=0.0,
                risk_reward=0.0,
                qty=0.0,
                slippage_bps_est=0.0,
                capital_preservation_mode=False,
                metadata={},
            )

        regime = self.regime_agent.evaluate(closes, fear_greed=fear_greed)
        if confidence < 0.70:
            return TradePlan(
                allow_trade=False,
                reason="low_confidence",
                entry_price=entry_price,
                stop_loss=0.0,
                take_profit_1=0.0,
                take_profit_2=0.0,
                risk_reward=0.0,
                qty=0.0,
                slippage_bps_est=0.0,
                capital_preservation_mode=False,
                metadata={"confidence": confidence, "regime": regime.regime},
            )

        disabled = self.feedback_agent.disabled_signal_types(stats_by_signal)
        if signal_type in disabled:
            return TradePlan(
                allow_trade=False,
                reason=f"signal_disabled:{signal_type}",
                entry_price=entry_price,
                stop_loss=0.0,
                take_profit_1=0.0,
                take_profit_2=0.0,
                risk_reward=0.0,
                qty=0.0,
                slippage_bps_est=0.0,
                capital_preservation_mode=False,
                metadata={"disabled_signals": sorted(disabled)},
            )

        corr_ok, corr_reason = self.correlation_agent.allows_trade(
            symbol=symbol,
            side=side,
            open_positions=open_positions,
            correlations=correlations,
        )
        if not corr_ok:
            return TradePlan(
                allow_trade=False,
                reason=corr_reason,
                entry_price=entry_price,
                stop_loss=0.0,
                take_profit_1=0.0,
                take_profit_2=0.0,
                risk_reward=0.0,
                qty=0.0,
                slippage_bps_est=0.0,
                capital_preservation_mode=False,
                metadata={"regime": regime.regime},
            )

        sl_mult, tp_mult = self.signal_agent.multipliers_for(asset_class, regime)
        sl_mult, early_stop_count = adjust_sl_multiplier_from_recent_trades(
            base_sl_mult=sl_mult,
            recent_trades=recent_trades,
            lookback=20,
            early_stop_threshold=5,
            bump=0.2,
        )
        qty, cap_mode = self.risk_agent.size(
            equity=equity,
            risk_pct=0.02,
            atr_value=atr_value,
            sl_mult=sl_mult,
            contract_multiplier=contract_multiplier,
            consecutive_losses=consecutive_losses,
            drawdown_pct=drawdown_pct,
        )

        sl_mult, tp_mult, size_scale = apply_high_vol_adjustment(
            sl_mult=sl_mult,
            tp_mult=tp_mult,
            atr_value=atr_value,
            atr_median_60=0.0,  # can be wired to rolling ATR median from feature pipeline
            reduce_size_factor=0.6,
        )
        qty = qty * size_scale

        sl, tp2 = calculate_sl_tp(
            entry_price=entry_price,
            atr_value=atr_value,
            side=side,
            sl_mult=sl_mult,
            tp_mult=tp_mult,
            tick_size=tick_size,
        )
        tp1 = calculate_tp1(
            entry_price=entry_price,
            atr_value=atr_value,
            side=side,
            sl_mult=sl_mult,
            tick_size=tick_size,
        )

        risk = abs(entry_price - sl)
        reward = abs(tp2 - entry_price)
        rr = (reward / risk) if risk > 0 else 0.0

        atr_pct = (atr_value / entry_price) * 100.0
        slip = self.execution_agent.estimate_bps(atr_pct, low_liquidity=regime.regime in {"CRISIS", "LOW_VOLATILITY"})

        return TradePlan(
            allow_trade=True,
            reason="ok",
            entry_price=entry_price,
            stop_loss=sl,
            take_profit_1=tp1,
            take_profit_2=tp2,
            risk_reward=round(rr, 4),
            qty=round(qty, 8),
            slippage_bps_est=slip,
            capital_preservation_mode=cap_mode,
            metadata={
                "regime": regime.regime,
                "regime_confidence": regime.confidence,
                "direction_suggested": regime.direction_suggested,
                "sl_mult": sl_mult,
                "tp_mult": tp_mult,
                "recent_early_stop_count": early_stop_count,
            },
        )
