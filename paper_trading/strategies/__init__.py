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

# Correlation Strategies (10)
from paper_trading.strategies.corr_trend_strategies import (
    CorrHMATrend, CorrKAMAAdaptive, CorrTripleCrown,
)
from paper_trading.strategies.corr_reversion_strategies import (
    CorrVWAPReversion, CorrZScoreExtreme, CorrEltonNetConsensus,
    CorrRSIMomentum, CorrHMAEltonConfluence, CorrVWAPZScore, CorrKAMARSI,
)

# Leap Contest Strategies (6)
from paper_trading.strategies.leap_strategies import (
    LeapSwingTrailPT, LeapHTFMomentumPT, LeapConcentratedRR_PT,
    LeapHarmonicPT, LeapElliottPT, LeapFeeAwarePT,
)

# Simpleton Trend Reversal (EMA crossover)
from paper_trading.strategies.simpleton_trend_reversal import SimpletonTrendReversal

# Mercury Framework Strategies (6) — InceptionLabs Leap analysis
from paper_trading.strategies.mercury_vol_crossover import MercuryVolCrossover
from paper_trading.strategies.mercury_conservative import MercuryConservative
from paper_trading.strategies.mercury_aggressive import MercuryAggressive
from paper_trading.strategies.simpleton_mercury_hybrid import SimpletonMercuryHybrid
from paper_trading.strategies.mercury_funding_enhanced import MercuryFundingEnhanced
from paper_trading.strategies.mercury_hma_filtered import MercuryHMAFiltered

# Triple Confirmation (Golden Cross + BB + Z-Score) — Kimi Agent Challenge Winners
from paper_trading.strategies.triple_confirmation import TripleConfirmation

# FundedRelay Strategies (8) — Verified from The Leap Feb 2026 (+77.7%)
from paper_trading.strategies.fr_strategies import (
    FRBaseReversalPT, FRMtfAlignedPT, FRLiquidityFilteredPT,
    FRRsiDivergencePT, FRAdxRegimePT, FRPullbackEntryPT,
    FRVolumeSpikePT, FRFullConfluencePT,
)

# Verified Research Strategies (8) — Backtested with documented performance
from paper_trading.strategies.verified_strategies import (
    VerifiedSuperTrendPT, VerifiedWaveTrendPT, VerifiedEMAStackPT,
    VerifiedStochRsiPT, VerifiedKeltnerPT, VerifiedDonchianPT,
    VerifiedWilliamsRPT, VerifiedBTC50MAPT,
)

# Kimi Claw + Academic Strategies (6) — Competition winners + peer-reviewed
from paper_trading.strategies.kimi_strategies import (
    KimiVPINReversionPT, KimiEMA600MomentumPT, KimiLGBMFeatureProxyPT,
    KimiVolMomentumBlendPT, AcademicTSMOMPT, RiskManagedMomentumPT,
    KimiVPINLGBMEnsemblePT,
)

# Gemini Deep Research Championship Strategies (4) — Rob Hoffman, Bellet, Quant League
from paper_trading.strategies.irb_hoffman import IRBHoffman
from paper_trading.strategies.fib_rsi_divergence import FibRSIDivergence
from paper_trading.strategies.protective_momentum import ProtectiveMomentum
from paper_trading.strategies.adaptive_regime_wrapper import AdaptiveIRBHoffman

# Alpha Arena Competition Strategies (6) — Qwen 3 Max + DeepSeek V3.1 winners
from paper_trading.strategies.alpha_arena_strategies import (
    AlphaAggressivePatience_PT, AlphaRiskParity_PT, AlphaFourLayerConfluence_PT,
    AlphaRegimeSwitcher_PT, AlphaDrawdownResponsive_PT, AlphaPartialScaleOut_PT,
)

# Hoffman IRB + EMA Angle Strategies (3 hold-time variants) — Coinbase perps
from paper_trading.strategies.hoffman_irb_strategies import (
    HoffmanIRB_1H_PT, HoffmanIRB_2H_PT, HoffmanIRB_4H_PT,
)

# Hoffman IRB Variations (8) — incubator portfolio
from paper_trading.strategies.hoffman_variation_strategies import (
    HoffmanAdaptiveATR_PT, HoffmanKalmanTrend_PT, HoffmanTrailingATR_PT,
    HoffmanMomentumTP_PT, HoffmanKellySized_PT, HoffmanHTFConfluence_PT,
    Hoffman45Degree_PT, HoffmanScalper_PT,
)

ALL_STRATEGIES = [
    # Original 10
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
    # Correlation Strategies (10) — $1,000 each
    CorrHMATrend(),
    CorrKAMAAdaptive(),
    CorrVWAPReversion(),
    CorrEltonNetConsensus(),
    CorrZScoreExtreme(),
    CorrRSIMomentum(),
    CorrHMAEltonConfluence(),
    CorrVWAPZScore(),
    CorrKAMARSI(),
    CorrTripleCrown(),
    # Leap Contest Strategies (6) — $1,000 each
    LeapSwingTrailPT(),
    LeapHTFMomentumPT(),
    LeapConcentratedRR_PT(),
    LeapHarmonicPT(),
    LeapElliottPT(),
    LeapFeeAwarePT(),
    # Simpleton Trend Reversal (EMA crossover)
    SimpletonTrendReversal(),
    # Mercury Framework Strategies (6) — InceptionLabs Leap analysis
    MercuryVolCrossover(),
    MercuryConservative(),
    MercuryAggressive(),
    SimpletonMercuryHybrid(),
    MercuryFundingEnhanced(),
    MercuryHMAFiltered(),
    # Triple Confirmation (Golden Cross + BB + Z-Score) — Kimi Agent Challenge Winners
    TripleConfirmation(),
    # FundedRelay Strategies (8) — Verified from The Leap (+77.7%)
    FRBaseReversalPT(),
    FRMtfAlignedPT(),
    FRLiquidityFilteredPT(),
    FRRsiDivergencePT(),
    FRAdxRegimePT(),
    FRPullbackEntryPT(),
    FRVolumeSpikePT(),
    FRFullConfluencePT(),
    # Verified Research Strategies (8) — documented backtest performance
    VerifiedSuperTrendPT(),
    VerifiedWaveTrendPT(),
    VerifiedEMAStackPT(),
    VerifiedStochRsiPT(),
    VerifiedKeltnerPT(),
    VerifiedDonchianPT(),
    VerifiedWilliamsRPT(),
    VerifiedBTC50MAPT(),
    # Kimi Claw + Academic Strategies (6)
    KimiVPINReversionPT(),
    KimiEMA600MomentumPT(),
    KimiLGBMFeatureProxyPT(),
    KimiVolMomentumBlendPT(),
    AcademicTSMOMPT(),
    RiskManagedMomentumPT(),
    # VPIN + LightGBM Ensemble (per-symbol configs from Kimi Claw workspace)
    KimiVPINLGBMEnsemblePT(),
    # Gemini Deep Research Championship Strategies (4) — Hoffman, Bellet, Quant League
    IRBHoffman(),
    FibRSIDivergence(),
    ProtectiveMomentum(),
    AdaptiveIRBHoffman(),
    # Alpha Arena Competition Strategies (6) — Qwen 3 Max + DeepSeek V3.1
    AlphaAggressivePatience_PT(),
    AlphaRiskParity_PT(),
    AlphaFourLayerConfluence_PT(),
    AlphaRegimeSwitcher_PT(),
    AlphaDrawdownResponsive_PT(),
    AlphaPartialScaleOut_PT(),
    # Hoffman IRB + EMA Angle (3 hold-time variants) — Coinbase perps
    HoffmanIRB_1H_PT(),
    HoffmanIRB_2H_PT(),
    HoffmanIRB_4H_PT(),
    # Hoffman IRB Variations (8) — incubator portfolio
    HoffmanAdaptiveATR_PT(),
    HoffmanKalmanTrend_PT(),
    HoffmanTrailingATR_PT(),
    HoffmanMomentumTP_PT(),
    HoffmanKellySized_PT(),
    HoffmanHTFConfluence_PT(),
    Hoffman45Degree_PT(),
    HoffmanScalper_PT(),
]

# Map strategy name -> portfolio type
STRATEGY_PORTFOLIO_MAP = {s.name: s.portfolio_type for s in ALL_STRATEGIES}
