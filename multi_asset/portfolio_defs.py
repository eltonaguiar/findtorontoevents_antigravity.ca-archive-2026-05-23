#!/usr/bin/env python3
"""
MULTI-ASSET PORTFOLIO DEFINITIONS
===================================
10 portfolios spanning futures, stocks, forex, ETFs, and penny stocks.
Each portfolio has a unique strategy, risk profile, and symbol universe.
"""

from __future__ import annotations

PORTFOLIOS: dict[str, dict] = {
    # -----------------------------------------------------------------------
    # 1. idx_connors_rsi2 — Connors RSI-2 on Index Futures
    #    Proven 75.7% WR on SPY. Applied to ES, NQ, etc.
    # -----------------------------------------------------------------------
    "idx_connors_rsi2": {
        "name": "Index Futures Connors RSI-2",
        "strategy": "connors_rsi2",
        "asset_class": "futures",
        "symbols": ["ES=F", "NQ=F", "YM=F"],
        "description": "Mean reversion on index futures using proven RSI-2 < 5 entry.",
        "risk": {
            "stop_loss_atr_mult": 1.5,
            "take_profit_atr_mult": 3.0,
            "max_hold_days": 10,
            "max_positions": 3,
            "risk_per_trade_pct": 0.02,
        },
    },

    # -----------------------------------------------------------------------
    # 2. idx_mean_revert — Bollinger Mean Reversion on Futures
    # -----------------------------------------------------------------------
    "idx_mean_revert": {
        "name": "Futures Bollinger Mean Reversion",
        "strategy": "mean_reversion_bollinger",
        "asset_class": "futures",
        "symbols": ["ES=F", "NQ=F", "CL=F", "GC=F", "SI=F", "ZN=F"],
        "description": "Buy below lower BB + RSI(14) < 30. Sell above upper BB + RSI(14) > 70.",
        "risk": {
            "stop_loss_atr_mult": 2.0,
            "take_profit_atr_mult": 2.5,
            "max_hold_days": 7,
            "max_positions": 4,
            "risk_per_trade_pct": 0.015,
        },
    },

    # -----------------------------------------------------------------------
    # 3. idx_trend_follow — EMA Stack Trend Following on Futures
    # -----------------------------------------------------------------------
    "idx_trend_follow": {
        "name": "Futures EMA Stack Trend",
        "strategy": "ema_stack_momentum",
        "asset_class": "futures",
        "symbols": ["ES=F", "NQ=F", "CL=F", "GC=F"],
        "description": "EMA 9>21>50>200 aligned = long. Reverse for short. Ride the trend.",
        "risk": {
            "stop_loss_atr_mult": 2.5,
            "take_profit_atr_mult": 5.0,
            "max_hold_days": 20,
            "max_positions": 3,
            "risk_per_trade_pct": 0.02,
        },
    },

    # -----------------------------------------------------------------------
    # 4. stk_connors_rsi2 — Connors RSI-2 on Blue-Chip Stocks
    # -----------------------------------------------------------------------
    "stk_connors_rsi2": {
        "name": "Blue-Chip Connors RSI-2",
        "strategy": "connors_rsi2",
        "asset_class": "stock",
        "symbols": ["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "JPM", "V"],
        "description": "Proven RSI-2 mean reversion on mega-cap equities. 75%+ WR documented.",
        "risk": {
            "stop_loss_atr_mult": 1.5,
            "take_profit_atr_mult": 3.0,
            "max_hold_days": 10,
            "max_positions": 5,
            "risk_per_trade_pct": 0.02,
        },
    },

    # -----------------------------------------------------------------------
    # 5. stk_momentum — Stocks Momentum (EMA stack + volume confirm)
    # -----------------------------------------------------------------------
    "stk_momentum": {
        "name": "Stocks Momentum Breakout",
        "strategy": "breakout_atr",
        "asset_class": "stock",
        "symbols": ["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "JPM", "V"],
        "description": "20-day high breakout with ATR expansion > 1.5x and volume confirmation.",
        "risk": {
            "stop_loss_atr_mult": 2.0,
            "take_profit_atr_mult": 4.0,
            "max_hold_days": 15,
            "max_positions": 4,
            "risk_per_trade_pct": 0.02,
        },
    },

    # -----------------------------------------------------------------------
    # 6. fx_mean_revert — Forex Mean Reversion
    # -----------------------------------------------------------------------
    "fx_mean_revert": {
        "name": "Forex Bollinger Mean Reversion",
        "strategy": "mean_reversion_bollinger",
        "asset_class": "forex",
        "symbols": ["EURUSD=X", "USDJPY=X", "GBPUSD=X", "AUDUSD=X", "NZDUSD=X"],
        "description": "Bollinger band mean reversion on major pairs. Tighter TP/SL for forex.",
        "risk": {
            "stop_loss_atr_mult": 1.5,
            "take_profit_atr_mult": 2.0,
            "max_hold_days": 14,
            "max_positions": 4,
            "risk_per_trade_pct": 0.01,
        },
    },

    # -----------------------------------------------------------------------
    # 7. fx_carry — Forex Carry Trade
    # -----------------------------------------------------------------------
    "fx_carry": {
        "name": "Forex Carry Trade Momentum",
        "strategy": "carry_momentum",
        "asset_class": "forex",
        "symbols": ["USDJPY=X", "AUDUSD=X", "NZDUSD=X", "GBPUSD=X"],
        "description": "Long high-yield vs low-yield when momentum confirms. JPY pairs primary.",
        "risk": {
            "stop_loss_atr_mult": 2.0,
            "take_profit_atr_mult": 3.0,
            "max_hold_days": 30,
            "max_positions": 3,
            "risk_per_trade_pct": 0.01,
        },
    },

    # -----------------------------------------------------------------------
    # 8. etf_sector_rotation — ETF Sector Rotation
    # -----------------------------------------------------------------------
    "etf_sector_rotation": {
        "name": "ETF Sector Rotation",
        "strategy": "ema_stack_momentum",
        "asset_class": "etf",
        "symbols": ["SPY", "QQQ", "XLK", "XLF", "XLE", "GLD", "IWM"],
        "description": "Rotate into strongest sector ETFs based on EMA alignment + relative strength.",
        "risk": {
            "stop_loss_atr_mult": 2.0,
            "take_profit_atr_mult": 4.0,
            "max_hold_days": 20,
            "max_positions": 4,
            "risk_per_trade_pct": 0.02,
        },
    },

    # -----------------------------------------------------------------------
    # 9. etf_bond_equity — TLT vs SPY Bond-Equity Rotation
    # -----------------------------------------------------------------------
    "etf_bond_equity": {
        "name": "Bond-Equity Rotation",
        "strategy": "vix_spike_reversal",
        "asset_class": "etf",
        "symbols": ["SPY", "TLT", "QQQ", "GLD"],
        "description": "When VIX spikes >20% and reverses, rotate from bonds to equities.",
        "risk": {
            "stop_loss_atr_mult": 2.5,
            "take_profit_atr_mult": 4.0,
            "max_hold_days": 15,
            "max_positions": 2,
            "risk_per_trade_pct": 0.02,
        },
    },

    # -----------------------------------------------------------------------
    # 10. penny_volume_breakout — Penny Stock Volume Breakout
    # -----------------------------------------------------------------------
    "penny_volume_breakout": {
        "name": "Penny Stock Volume Breakout",
        "strategy": "breakout_atr",
        "asset_class": "penny",
        "symbols": ["SOFI", "PLTR", "NIO", "MARA", "RIOT", "IONQ"],
        "description": "20-day high breakout on penny stocks with 2x+ volume surge.",
        "risk": {
            "stop_loss_atr_mult": 2.5,
            "take_profit_atr_mult": 5.0,
            "max_hold_days": 7,
            "max_positions": 3,
            "risk_per_trade_pct": 0.015,
        },
    },
}


def get_portfolio(name: str) -> dict | None:
    """Get portfolio definition by name."""
    return PORTFOLIOS.get(name)


def get_all_symbols() -> list[str]:
    """Get flat list of all unique symbols across all portfolios."""
    syms = set()
    for p in PORTFOLIOS.values():
        syms.update(p["symbols"])
    return sorted(syms)


def get_portfolios_for_strategy(strategy: str) -> list[str]:
    """Get portfolio names that use a given strategy."""
    return [name for name, p in PORTFOLIOS.items() if p["strategy"] == strategy]
