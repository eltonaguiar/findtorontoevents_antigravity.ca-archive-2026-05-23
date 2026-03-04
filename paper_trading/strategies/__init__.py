"""All paper trading strategies."""
from paper_trading.strategies.defi_tvl_momentum import DefiTvlMomentum
from paper_trading.strategies.fear_greed_contrarian import FearGreedContrarian
from paper_trading.strategies.funding_rate_carry import FundingRateCarry
from paper_trading.strategies.volume_breakout import VolumeBreakout
from paper_trading.strategies.stablecoin_supply import StablecoinSupply
from paper_trading.strategies.exchange_netflow import ExchangeNetflow
from paper_trading.strategies.rsi2_mean_reversion import Rsi2MeanReversion
from paper_trading.strategies.whale_accumulation import WhaleAccumulation
from paper_trading.strategies.cross_exchange_spread import CrossExchangeSpread
from paper_trading.strategies.btc_dominance_rotation import BtcDominanceRotation

ALL_STRATEGIES = [
    DefiTvlMomentum(),
    FearGreedContrarian(),
    FundingRateCarry(),
    VolumeBreakout(),
    StablecoinSupply(),
    ExchangeNetflow(),
    Rsi2MeanReversion(),
    WhaleAccumulation(),
    CrossExchangeSpread(),
    BtcDominanceRotation(),
]

# Map strategy name -> portfolio type
STRATEGY_PORTFOLIO_MAP = {s.name: s.portfolio_type for s in ALL_STRATEGIES}
