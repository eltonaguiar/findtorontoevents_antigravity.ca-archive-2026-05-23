"""Seed strategies for the 4-island model.

Each island is seeded with proven high-WR strategies from the audit trail
and ALL_STRATEGIES.md, rather than random genes.
"""
from typing import List, Dict
from genome.dna_engine import StrategyDNA, create_strategy_dna, CombinationLogic

ISLAND_CONFIGS: Dict[str, dict] = {
    "bear": {
        "description": "Defensive/mean-reversion strategies for bear markets",
        "mutation_bias": "defensive",
        "seeds": [
            {
                "name": "vwap_sd_mean_reversion",
                "timeframe": "1h",
                "primary_indicator": "VWAP",
                "entry_logic": "mean_reversion",
                "exit_logic": "take_profit",
                "risk_profile": "conservative",
                "genes": {"rsi_period": 14, "rsi_oversold": 30, "rsi_overbought": 70,
                          "take_profit_mult": 2.0, "stop_loss_mult": 1.0,
                          "position_size": 5, "leverage": 1,
                          "expected_wr": 0.72, "source": "alpha_engine"},
            },
            {
                "name": "connors_rsi2_crypto",
                "timeframe": "4h",
                "primary_indicator": "RSI",
                "entry_logic": "rsi_oversold",
                "exit_logic": "rsi_overbought",
                "risk_profile": "moderate",
                "genes": {"rsi_period": 2, "rsi_oversold": 5, "rsi_overbought": 95,
                          "take_profit_mult": 2.5, "stop_loss_mult": 1.0,
                          "position_size": 5, "leverage": 1,
                          "expected_wr": 0.625, "source": "alpha_engine"},
            },
            {
                "name": "funding_rate_carry",
                "timeframe": "4h",
                "primary_indicator": "Volume",
                "entry_logic": "funding_flip",
                "exit_logic": "take_profit",
                "risk_profile": "moderate",
                "genes": {"take_profit_mult": 2.0, "stop_loss_mult": 1.5,
                          "position_size": 5, "leverage": 1,
                          "expected_wr": 0.60, "source": "alpha_engine"},
            },
        ],
    },
    "bull": {
        "description": "Momentum/trend-following strategies for bull markets",
        "mutation_bias": "momentum",
        "seeds": [
            {
                "name": "rsi_macd_confluence",
                "timeframe": "4h",
                "primary_indicator": "MACD",
                "entry_logic": "macd_crossover",
                "exit_logic": "death_cross",
                "risk_profile": "moderate",
                "genes": {"rsi_period": 14, "ema_fast": 12, "ema_slow": 26,
                          "take_profit_mult": 3.0, "stop_loss_mult": 1.5,
                          "position_size": 8, "leverage": 2,
                          "expected_wr": 0.65, "source": "alpha_engine"},
            },
            {
                "name": "multi_timeframe_ema_stack",
                "timeframe": "4h",
                "primary_indicator": "EMA",
                "entry_logic": "golden_cross",
                "exit_logic": "death_cross",
                "risk_profile": "moderate",
                "genes": {"ema_fast": 9, "ema_slow": 21, "atr_period": 14,
                          "take_profit_mult": 3.0, "stop_loss_mult": 1.5,
                          "position_size": 8, "leverage": 2,
                          "expected_wr": 0.68, "source": "alpha_engine"},
            },
            {
                "name": "hash_ribbon_buy",
                "timeframe": "1d",
                "primary_indicator": "SMA",
                "entry_logic": "golden_cross",
                "exit_logic": "trailing_stop",
                "risk_profile": "conservative",
                "genes": {"ema_fast": 30, "ema_slow": 60,
                          "take_profit_mult": 5.0, "stop_loss_mult": 2.0,
                          "position_size": 10, "leverage": 1,
                          "expected_wr": 0.78, "source": "alpha_engine_onchain"},
            },
        ],
    },
    "range": {
        "description": "Mean-reversion strategies for ranging/sideways markets",
        "mutation_bias": "mean_reversion",
        "seeds": [
            {
                "name": "keltner_mean_reversion",
                "timeframe": "4h",
                "primary_indicator": "Bollinger",
                "entry_logic": "mean_reversion",
                "exit_logic": "take_profit",
                "risk_profile": "conservative",
                "genes": {"atr_period": 20, "take_profit_mult": 2.0,
                          "stop_loss_mult": 1.2, "position_size": 5, "leverage": 1,
                          "expected_wr": 0.676, "source": "baby_strategies"},
            },
            {
                "name": "consecutive_down_rsi",
                "timeframe": "4h",
                "primary_indicator": "RSI",
                "entry_logic": "rsi_oversold",
                "exit_logic": "take_profit",
                "risk_profile": "conservative",
                "genes": {"rsi_period": 2, "rsi_oversold": 10,
                          "take_profit_mult": 2.0, "stop_loss_mult": 1.0,
                          "position_size": 5, "leverage": 1,
                          "expected_wr": 0.743, "source": "baby_strategies"},
            },
            {
                "name": "bollinger_mean_reversion",
                "timeframe": "1h",
                "primary_indicator": "Bollinger",
                "entry_logic": "mean_reversion",
                "exit_logic": "take_profit",
                "risk_profile": "conservative",
                "genes": {"rsi_period": 14, "take_profit_mult": 2.0,
                          "stop_loss_mult": 1.0, "position_size": 5, "leverage": 1,
                          "expected_wr": 0.607, "source": "baby_strategies"},
            },
        ],
    },
    "recent": {
        "description": "Ensemble/hybrid strategies for current market regime",
        "mutation_bias": "exploratory",
        "seeds": [
            {
                "name": "hmlf_ensemble_v1",
                "timeframe": "1h",
                "primary_indicator": "MACD",
                "entry_logic": "momentum",
                "exit_logic": "trailing_stop",
                "risk_profile": "moderate",
                "genes": {"rsi_period": 14, "ema_fast": 12, "ema_slow": 26,
                          "atr_period": 14, "take_profit_mult": 2.5,
                          "stop_loss_mult": 1.5, "position_size": 5, "leverage": 1,
                          "vote_threshold": 0.6, "regime_filter_len": 30,
                          "secondary_indicator": "Funding_Rate",
                          "expected_wr": 0.65, "source": "hmlf_design"},
            },
            {
                "name": "kalman_trend_reversion",
                "timeframe": "4h",
                "primary_indicator": "EMA",
                "entry_logic": "mean_reversion",
                "exit_logic": "take_profit",
                "risk_profile": "moderate",
                "genes": {"take_profit_mult": 2.0, "stop_loss_mult": 1.5,
                          "position_size": 5, "leverage": 1,
                          "expected_wr": 0.62, "source": "forward_validated"},
            },
            {
                "name": "rsi_whaleconfirmed",
                "timeframe": "4h",
                "primary_indicator": "RSI",
                "entry_logic": "rsi_oversold",
                "exit_logic": "take_profit",
                "risk_profile": "moderate",
                "genes": {"rsi_period": 14, "take_profit_mult": 2.0,
                          "stop_loss_mult": 1.5, "position_size": 5, "leverage": 1,
                          "expected_wr": 0.649, "source": "forward_validated"},
            },
        ],
    },
}


def get_island_seeds(island_name: str) -> List[StrategyDNA]:
    """Create StrategyDNA objects from seed definitions for a given island."""
    config = ISLAND_CONFIGS[island_name]
    strategies = []
    for seed in config["seeds"]:
        extra_genes = seed.get("genes", {})
        dna = create_strategy_dna(
            name=seed["name"],
            timeframe=seed["timeframe"],
            primary_indicator=seed["primary_indicator"],
            entry_logic=seed["entry_logic"],
            exit_logic=seed["exit_logic"],
            risk_profile=seed["risk_profile"],
            **extra_genes,
        )
        strategies.append(dna)
    return strategies


def get_all_island_seeds() -> Dict[str, List[StrategyDNA]]:
    """Return seed populations for all 4 islands."""
    return {name: get_island_seeds(name) for name in ISLAND_CONFIGS}
