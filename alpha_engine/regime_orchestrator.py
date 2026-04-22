#!/usr/bin/env python3
r'''
ALPHA_ENGINE -- Regime Orchestrator
===================================
Cascades four independent regime classifiers into one coherent state:

  1. HMM Regime          (hmm_regime.py)
       3-state probabilistic (BULL/BEAR/CHOP), feeds Kelly position sizing

  2. Technical Regime    (regime_detector.py)
       Multi-indicator (ROC, ADX, ATR, Hurst) → TRENDING_UP/DOWN,
       MEAN_REVERTING, HIGH_VOLATILITY, CRISIS
       Feeds strategy compatibility filtering

  3. Composite Regime    (regime_router.py Layer 1)
       RISK_ON / RISK_OFF / NEUTRAL / VOLATILE via voting on
       BTC macro + Fear & Greed + Volatility + ADX
       Feeds strategy family sizing boosts

  4. Position Limits     (regime_position_sizer.py)
       Directional max-long/short per regime
       Enforces hard position-count caps

The orchestrator produces a single `RegimeState` dict consumed by:
  - production_scanner.py (pre-quality-gate routing)
  - smart_picks_engine.py (direction filtering)
  - dashboard generator (regime summary card)

Usage:
  from alpha_engine.regime_orchestrator import RegimeOrchestrator
  state = RegimeOrchestrator().get_state()
  print(state.composite_regime)    # RISK_ON / RISK_OFF / NEUTRAL / VOLATILE
  print(state.position_limits)     # (max_long, max_short)
  print(state.strategy_affinity)   # {family: multiplier}
'''

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

# ── Defer heavy regime modules to avoid import cost on every scan ──────────

_HMM_AVAILABLE = False
_REGIME_DETECTOR_AVAILABLE = False
_REGIME_ROUTER_AVAILABLE = False
_REGIME_POS_SIZER_AVAILABLE = False

try:
    from alpha_engine.hmm_regime import detect_regime as hmm_detect
    _HMM_AVAILABLE = True
except ImportError:
    pass

try:
    from alpha_engine.regime_detector import detect_regime as tech_detect
    _REGIME_DETECTOR_AVAILABLE = True
except ImportError:
    pass

try:
    from alpha_engine.regime_router import (
        detect_current_regime,
        compute_regime_boost,
        get_strategy_regime_affinity,
    )
    _REGIME_ROUTER_AVAILABLE = True
except ImportError:
    pass

try:
    from alpha_engine.regime_position_sizer import (
        REGIME_LIMITS,
        REGIME_RECOMMENDATIONS,
    )
    _REGIME_POS_SIZER_AVAILABLE = True
except ImportError:
    pass

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# RegimeState dataclass
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class RegimeState:
    '''
    Unified regime state from four cascading classifiers.
    Produced by RegimeOrchestrator.get_state().
    '''
    # ── Composite (single market-wide label) ──────────────────────────────
    composite_regime: str = 'NEUTRAL'
    composite_confidence: float = 0.0

    # ── HMM (probabilistic, feeds Kelly sizing) ──────────────────────────
    hmm_regime: str = 'CHOP'
    hmm_confidence: float = 0.0
    hmm_probabilities: dict = field(default_factory=dict)

    # ── Technical (multi-indicator) ───────────────────────────────────────
    tech_regime: str = 'NEUTRAL'
    tech_confidence: float = 0.0
    tech_sub_regimes: list = field(default_factory=list)
    tech_metrics: dict = field(default_factory=dict)
    tech_direction: str = 'BOTH'

    # ── Position limits (enforced hard caps) ─────────────────────────────
    max_long: int = 3
    max_short: int = 3
    recommendation: str = 'Balance long/short exposure. Reduce position sizes.'

    # ── Strategy routing ──────────────────────────────────────────────────
    strategy_affinity: dict = field(default_factory=dict)
    hmm_score_adjustment: dict = field(default_factory=dict)

    # ── Metadata ─────────────────────────────────────────────────────────
    regime_score_adj: float = 0.0          # signed HMM adjustment (bull=+, bear=-)
    regime_alignment_map: dict = field(default_factory=dict)
    sources_used: list = field(default_factory=list)
    timestamp: str = ''
    cache_ttl_seconds: int = 300

    def is_trending(self) -> bool:
        return 'TRENDING' in self.tech_regime or self.hmm_regime in ('BULL', 'BEAR')

    def is_crisis(self) -> bool:
        return self.tech_regime == 'CRISIS'

    def is_volatile(self) -> bool:
        return self.composite_regime == 'VOLATILE' or 'HIGH_VOLATILITY' in self.tech_sub_regimes

    def is_bearish(self) -> bool:
        return self.hmm_regime == 'BEAR' or self.tech_regime in ('TRENDING_DOWN', 'CRISIS')

    def is_bullish(self) -> bool:
        return self.hmm_regime == 'BULL' and self.tech_regime in ('TRENDING_UP', 'NEUTRAL')

    def supports_long(self) -> bool:
        return self.composite_regime in ('RISK_ON', 'NEUTRAL') or self.is_bullish()

    def supports_short(self) -> bool:
        return self.composite_regime in ('RISK_OFF', 'NEUTRAL') or self.is_bearish()

    def to_dict(self) -> dict:
        return {
            'composite_regime': self.composite_regime,
            'composite_confidence': self.composite_confidence,
            'hmm_regime': self.hmm_regime,
            'hmm_confidence': self.hmm_confidence,
            'hmm_probabilities': self.hmm_probabilities,
            'tech_regime': self.tech_regime,
            'tech_confidence': self.tech_confidence,
            'tech_sub_regimes': self.tech_sub_regimes,
            'tech_metrics': self.tech_metrics,
            'tech_direction': self.tech_direction,
            'max_long': self.max_long,
            'max_short': self.max_short,
            'recommendation': self.recommendation,
            'strategy_affinity': self.strategy_affinity,
            'hmm_score_adjustment': self.hmm_score_adjustment,
            'regime_score_adj': self.regime_score_adj,
            'regime_alignment_map': self.regime_alignment_map,
            'sources_used': self.sources_used,
            'timestamp': self.timestamp,
            'cache_ttl_seconds': self.cache_ttl_seconds,
        }


# ─────────────────────────────────────────────────────────────────────────────
# RegimeOrchestrator
# ─────────────────────────────────────────────────────────────────────────────

class RegimeOrchestrator:
    '''
    Cascades four regime classifiers into a single unified RegimeState.

    The cascade order:
      HMM (fast, probabilistic)          → hmm_regime / hmm_probabilities
        ↓ feeds Kelly
      Technical (slower, indicator-based) → tech_regime / tech_sub_regimes
        ↓ feeds strategy compatibility
      Composite (voting, market-wide)    → composite_regime
        ↓ feeds family sizing boosts
      Position Limits (hard caps)        → max_long / max_short

    Cache: results are cached for `cache_ttl` seconds (default 300 = 5 min)
    to avoid repeated API calls to Binance / Fear & Greed.
    '''

    def __init__(
        self,
        cache_ttl: int = 300,
        force_refresh: bool = False,
        market_ctx: dict | None = None,
    ):
        self.cache_ttl = cache_ttl
        self.force_refresh = force_refresh
        self.market_ctx = market_ctx or {}
        self._cached_state: RegimeState | None = None
        self._cache_ts: float = 0.0

    # ── Public API ─────────────────────────────────────────────────────────

    def get_state(self, market_ctx: dict | None = None) -> RegimeState:
        '''
        Get unified regime state. Returns cached result if still fresh.

        Args:
            market_ctx: Optional override of market context dict
                        (fear_greed, fast_regime, etc.)

        Returns:
            RegimeState dataclass with all four regime layers unified.
        '''
        if market_ctx:
            self.market_ctx = market_ctx

        now = time.time()
        if (
            not self.force_refresh
            and self._cached_state is not None
            and (now - self._cache_ts) < self.cache_ttl
        ):
            return self._cached_state

        state = self._compute_state()
        self._cached_state = state
        self._cache_ts = now
        return state

    def apply_to_picks(self, picks: list[dict]) -> list[dict]:
        '''
        Apply unified regime state to a list of picks.

        For each pick:
          1. HMM score adjustment (signed, direction-aware)
          2. Position-limit filtering (respect max_long/max_short)
          3. Strategy family boost from composite regime
          4. Strategy compatibility check from tech regime

        Returns the picks list, mutated with regime metadata.
        '''
        if not picks:
            return picks

        state = self.get_state()
        enhanced = []
        current_longs = sum(
            1 for p in picks
            if str(p.get('direction', '')).upper() in ('LONG', 'BUY', 'ENTER_LONG')
        )
        current_shorts = sum(
            1 for p in picks
            if str(p.get('direction', '')).upper() in ('SHORT', 'SELL', 'ENTER_SHORT')
        )

        for pick in picks:
            p = dict(pick)

            # ── 1. HMM score adjustment ──────────────────────────────────
            strategy = p.get('strategy', '')
            hmm_adj = self._hmm_adjustment(strategy, p.get('direction', 'LONG'))
            p['hmm_score_adjustment'] = hmm_adj
            p['hmm_regime'] = state.hmm_regime
            p['hmm_confidence'] = state.hmm_confidence

            # ── 2. Position limit check ───────────────────────────────────
            direction = str(p.get('direction', 'LONG')).upper()
            if direction in ('LONG', 'BUY', 'ENTER_LONG'):
                if current_longs >= state.max_long:
                    p['_regime_blocked'] = True
                    p['_regime_block_reason'] = (
                        f'LONG rejected: {current_longs}/{state.max_long} '
                        f'positions in regime={state.composite_regime}'
                    )
                else:
                    current_longs += 1
            elif direction in ('SHORT', 'SELL', 'ENTER_SHORT'):
                if current_shorts >= state.max_short:
                    p['_regime_blocked'] = True
                    p['_regime_block_reason'] = (
                        f'SHORT rejected: {current_shorts}/{state.max_short} '
                        f'positions in regime={state.composite_regime}'
                    )
                else:
                    current_shorts += 1

            # ── 3. Strategy family boost (composite regime) ────────────────
            family = self._get_family(strategy)
            if _REGIME_ROUTER_AVAILABLE:
                boost = compute_regime_boost(family, state.composite_regime)
            else:
                boost = 1.0
            existing_mult = float(p.get('sizing_multiplier', 1.0) or 1.0)
            new_mult = round(existing_mult * boost, 4)
            new_mult = max(0.1, min(2.0, new_mult))
            p['sizing_multiplier'] = new_mult
            p['regime_composite'] = state.composite_regime
            p['regime_composite_boost'] = round(boost, 4)

            # ── 4. Strategy compatibility check (tech regime) ──────────────
            compatible = self._is_compatible(strategy, state.tech_regime)
            if not compatible:
                p['_regime_incompatible'] = True
                p['_regime_compat_reason'] = (
                    f'Strategy={strategy} not suited for tech_regime={state.tech_regime}'
                )
                # Dampen confidence for incompatible strategies
                orig_conf = float(p.get('confidence', 50))
                p['confidence'] = round(orig_conf * 0.70, 1)

            # ── 5. Consolidated regime tags ───────────────────────────────
            p['regime_state'] = state.composite_regime
            p['regime_tech'] = state.tech_regime
            p['regime_hmm'] = state.hmm_regime
            p['regime_max_long'] = state.max_long
            p['regime_max_short'] = state.max_short

            enhanced.append(p)

        return enhanced

    def get_regime_summary(self) -> str:
        '''One-line human-readable regime summary.'''
        state = self.get_state()
        return (
            f'Composite={state.composite_regime} | '
            f'HMM={state.hmm_regime}({state.hmm_confidence:.0%}) | '
            f'Tech={state.tech_regime} | '
            f'Limits={state.max_long}L/{state.max_short}S | '
            f'Rec={state.recommendation[:50]}'
        )

    # ── Internal cascade ───────────────────────────────────────────────────

    def _compute_state(self) -> RegimeState:
        state = RegimeState()
        state.timestamp = datetime.now(timezone.utc).isoformat()
        state.cache_ttl_seconds = self.cache_ttl
        sources: list[str] = []

        # ── Layer 1: HMM ─────────────────────────────────────────────────
        if _HMM_AVAILABLE:
            try:
                hmm_result = hmm_detect()
                state.hmm_regime = hmm_result.get('regime', 'CHOP')
                state.hmm_confidence = float(hmm_result.get('confidence', 0.0))
                state.hmm_probabilities = hmm_result.get('probabilities', {})
                sources.append('hmm_regime')
            except Exception as e:
                logger.warning('[regime_orchestrator] HMM detection failed: %s', e)
                state.hmm_regime = 'CHOP'
                state.hmm_confidence = 0.33
                state.hmm_probabilities = {'BULL': 0.33, 'BEAR': 0.33, 'CHOP': 0.34}

        # HMM score adjustment: signed, direction-aware
        # BULL → +5 * confidence, BEAR → -5 * confidence (short direction inverts)
        adj_map = {'BULL': 5, 'BEAR': -5, 'CHOP': -3}
        base_adj = adj_map.get(state.hmm_regime, 0)
        state.regime_score_adj = round(base_adj * state.hmm_confidence, 1)
        state.hmm_score_adjustment = {
            'base': base_adj,
            'confidence': state.hmm_confidence,
            'final': state.regime_score_adj,
            'label': 'POSITIVE' if state.regime_score_adj > 0 else 'NEGATIVE' if state.regime_score_adj < 0 else 'NEUTRAL',
        }

        # ── Layer 2: Technical (multi-indicator) ──────────────────────────
        if _REGIME_DETECTOR_AVAILABLE:
            try:
                # Need BTC prices; try loading from regime_report.json first
                import json
                from pathlib import Path
                data_dir = Path(__file__).resolve().parent / 'data'
                btc_prices = []
                fear_greed = 50

                rr_path = data_dir / 'regime_report.json'
                if rr_path.exists():
                    with open(rr_path, encoding='utf-8') as f:
                        rr = json.load(f)
                    btc_prices = rr.get('btc_prices', [])
                    fg_val = rr.get('fear_greed_value')
                    if fg_val is not None:
                        fear_greed = int(fg_val)

                # Fallback: fetch from Binance if no prices available
                if not btc_prices:
                    btc_prices = self._fetch_btc_prices()

                tech_result = tech_detect(btc_prices, fear_greed=fear_greed)
                state.tech_regime = tech_result.get('regime', 'NEUTRAL')
                state.tech_confidence = float(tech_result.get('confidence', 0.5))
                state.tech_sub_regimes = tech_result.get('sub_regimes', [])
                state.tech_metrics = tech_result.get('metrics', {})
                state.tech_direction = tech_result.get('direction_suggested', 'BOTH')
                sources.append('regime_detector')
            except Exception as e:
                logger.warning('[regime_orchestrator] Tech regime detection failed: %s', e)
                state.tech_regime = 'NEUTRAL'
                state.tech_confidence = 0.5

        # ── Layer 3: Composite (voting, market-wide) ───────────────────────
        if _REGIME_ROUTER_AVAILABLE:
            try:
                composite_result = detect_current_regime(self.market_ctx)
                state.composite_regime = composite_result.get('regime', 'NEUTRAL')
                state.composite_confidence = float(composite_result.get('confidence', 0.0))
                state.strategy_affinity = get_strategy_regime_affinity() if _REGIME_ROUTER_AVAILABLE else {}
                sources.append('regime_router')
            except Exception as e:
                logger.warning('[regime_orchestrator] Composite regime detection failed: %s', e)
                state.composite_regime = 'NEUTRAL'
                state.composite_confidence = 0.0

        # ── Layer 4: Position limits ───────────────────────────────────────
        if _REGIME_POS_SIZER_AVAILABLE:
            try:
                # Map composite regime → position-sizer regime name
                regime_map = {
                    'RISK_ON': 'TRENDING_UP',
                    'RISK_OFF': 'TRENDING_DOWN',
                    'NEUTRAL': 'CHOPPY',
                    'VOLATILE': 'VOLATILE',
                }
                mapped = regime_map.get(state.composite_regime, 'CHOPPY')
                limits = REGIME_LIMITS.get(mapped, (3, 3))
                state.max_long = limits[0]
                state.max_short = limits[1]
                state.recommendation = REGIME_RECOMMENDATIONS.get(mapped, 'Balance exposure.')
                sources.append('regime_position_sizer')
            except Exception as e:
                logger.warning('[regime_orchestrator] Position limits failed: %s', e)
                state.max_long = 3
                state.max_short = 3
        else:
            # Fallback: derive from HMM regime
            hmm_limits = {'BULL': (6, 2), 'BEAR': (2, 6), 'CHOP': (3, 3)}
            lims = hmm_limits.get(state.hmm_regime, (3, 3))
            state.max_long = lims[0]
            state.max_short = lims[1]
            state.recommendation = {
                'BULL': 'Favor long positions. Ride the trend.',
                'BEAR': 'Favor short positions. Tighten stop-losses.',
                'CHOP': 'Balance long/short exposure. Reduce position sizes.',
            }.get(state.hmm_regime, 'Balance exposure.')

        # ── Build regime alignment map for all strategy families ──────────
        if _REGIME_ROUTER_AVAILABLE and state.strategy_affinity:
            alignment_map = {}
            for family, info in state.strategy_affinity.items():
                boost = compute_regime_boost(family, state.composite_regime)
                label = 'STRONG_MATCH' if boost >= 1.2 else 'MISMATCH' if boost <= 0.8 else 'NEUTRAL'
                alignment_map[family] = {
                    'boost': round(boost, 3),
                    'label': label,
                    'best_regime': info.get('best_regime', 'UNKNOWN'),
                    'worst_regime': info.get('worst_regime', 'UNKNOWN'),
                }
            state.regime_alignment_map = alignment_map

        state.sources_used = sources
        return state

    def _hmm_adjustment(self, strategy: str, direction: str) -> float:
        '''Return HMM-based score adjustment for a pick.'''
        state = self.get_state()
        base = {'BULL': 5, 'BEAR': -5, 'CHOP': -3}.get(state.hmm_regime, 0)
        adj = base * state.hmm_confidence

        # Invert for SHORT direction
        d = str(direction).upper()
        if d in ('SHORT', 'SELL', 'ENTER_SHORT'):
            adj = -adj

        return round(adj, 1)

    def _get_family(self, strategy: str) -> str:
        '''Map strategy name to family.'''
        try:
            from alpha_engine.config import STRATEGY_FAMILIES
            return STRATEGY_FAMILIES.get(strategy, 'unknown')
        except ImportError:
            return 'unknown'

    def _is_compatible(self, strategy: str, tech_regime: str) -> bool:
        '''Check strategy compatibility against tech regime.'''
        if _REGIME_DETECTOR_AVAILABLE:
            try:
                from alpha_engine.regime_detector import is_strategy_compatible
                return is_strategy_compatible(strategy, tech_regime)
            except ImportError:
                pass
        logger.debug(
            "[regime_orchestrator] is_strategy_compatible unavailable, "
            "allowing strategy=%s (downstream gates still apply)",
            strategy,
        )
        return True  # permissive when detector unavailable; downstream gates still apply

    def _fetch_btc_prices(self, limit: int = 60) -> list:
        '''Fallback: fetch BTC 4H closes from Binance mirrors.'''
        mirrors = [
            'https://api.binance.com',
            'https://api1.binance.com',
            'https://api2.binance.com',
        ]
        import json
        import urllib.request
        for base in mirrors:
            try:
                url = f'{base}/api/v3/klines?symbol=BTCUSDT&interval=4h&limit={limit}'
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    data = json.loads(resp.read().decode())
                    return [float(k[4]) for k in data]
            except Exception:
                continue
        return []


# ─────────────────────────────────────────────────────────────────────────────
# CLI entry
# ─────────────────────────────────────────────────────────────────────────────

def main():
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s',
    )
    orch = RegimeOrchestrator(cache_ttl=300)
    state = orch.get_state()

    print('\n' + '=' * 70)
    print('REGIME ORCHESTRATOR -- UNIFIED STATE')
    print('=' * 70)
    print(f'  Composite:     {state.composite_regime} (confidence={state.composite_confidence:.2f})')
    print(f'  HMM:           {state.hmm_regime} (confidence={state.hmm_confidence:.0%})')
    bull_p = state.hmm_probabilities.get('BULL', 0)
    bear_p = state.hmm_probabilities.get('BEAR', 0)
    chop_p = state.hmm_probabilities.get('CHOP', 0)
    print(f'  HMM Probs:     BULL={bull_p:.0%} BEAR={bear_p:.0%} CHOP={chop_p:.0%}')
    print(f'  Technical:     {state.tech_regime} (confidence={state.tech_confidence:.2f})')
    print(f'  Sub-regimes:   {state.tech_sub_regimes}')
    print(f'  Direction:     {state.tech_direction}')
    print(f'  Position caps: {state.max_long} LONG / {state.max_short} SHORT')
    print(f'  Recommendation:{state.recommendation}')
    adj_label = state.hmm_score_adjustment.get('label', '?')
    print(f'  HMM adj:       {state.regime_score_adj:+.1f} pts ({adj_label})')
    print(f'  Sources used:  {state.sources_used}')
    print(f'  Timestamp:     {state.timestamp}')

    if state.regime_alignment_map:
        print(f'\n  Strategy Family Affinity:')
        for family, info in sorted(state.regime_alignment_map.items()):
            boost_val = info['boost']
            label_val = info['label']
            print(f'    {family:<15} boost={boost_val:.2f} [{label_val}]')

    # Save state to data dir
    import json
    data_dir = Path(__file__).resolve().parent / 'data'
    out_path = data_dir / 'regime_orchestrator_state.json'
    data_dir.mkdir(parents=True, exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(state.to_dict(), f, indent=2)
    print(f'\n  State saved to {out_path}')
    print('=' * 70)


if __name__ == '__main__':
    main()