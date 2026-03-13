from .funding_rate_carry_v1 import FundingRateCarryStrategy
from .chronos_bolt_v1 import ChronosBoltStrategy
from .oi_divergence_liquidation_v1 import OIDivergenceLiquidationStrategy
from .smc_fair_value_gap_v1 import SMCFairValueGapStrategy
from .volatility_regime_switch_v1 import VolatilityRegimeSwitchStrategy

# Registry: name -> class. The runner iterates this dict.
STRATEGY_REGISTRY = {
    "chronos_bolt_v1": ChronosBoltStrategy,
    "funding_rate_carry_v1": FundingRateCarryStrategy,
    "oi_divergence_liquidation_v1": OIDivergenceLiquidationStrategy,
    "smc_fair_value_gap_v1": SMCFairValueGapStrategy,
    "volatility_regime_switch_v1": VolatilityRegimeSwitchStrategy,
}

__all__ = [
    "FundingRateCarryStrategy",
    "ChronosBoltStrategy",
    "OIDivergenceLiquidationStrategy",
    "SMCFairValueGapStrategy",
    "VolatilityRegimeSwitchStrategy",
    "STRATEGY_REGISTRY",
]
