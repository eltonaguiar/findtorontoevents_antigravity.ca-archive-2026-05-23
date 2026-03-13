from .funding_rate_carry_v1 import FundingRateCarryStrategy
from .chronos_bolt_v1 import ChronosBoltStrategy
from .dlinear_baseline_v1 import DLinearBaselineStrategy
from .oi_divergence_liquidation_v1 import OIDivergenceLiquidationStrategy
from .smc_fair_value_gap_v1 import SMCFairValueGapStrategy
from .spike_macd_divergence_v1 import SpikeMacdDivergenceStrategy
from .volatility_regime_switch_v1 import VolatilityRegimeSwitchStrategy

# Registry: name -> class. The runner iterates this dict.
STRATEGY_REGISTRY = {
    "chronos_bolt_v1": ChronosBoltStrategy,
    "dlinear_baseline_v1": DLinearBaselineStrategy,
    "funding_rate_carry_v1": FundingRateCarryStrategy,
    "oi_divergence_liquidation_v1": OIDivergenceLiquidationStrategy,
    "smc_fair_value_gap_v1": SMCFairValueGapStrategy,
    "spike_macd_divergence_v1": SpikeMacdDivergenceStrategy,
    "volatility_regime_switch_v1": VolatilityRegimeSwitchStrategy,
}

__all__ = [
    "FundingRateCarryStrategy",
    "ChronosBoltStrategy",
    "DLinearBaselineStrategy",
    "OIDivergenceLiquidationStrategy",
    "SMCFairValueGapStrategy",
    "SpikeMacdDivergenceStrategy",
    "VolatilityRegimeSwitchStrategy",
    "STRATEGY_REGISTRY",
]
