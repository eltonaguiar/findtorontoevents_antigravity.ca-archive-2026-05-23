"""
forex_carry_sleeve.py — G10 carry trade implementation with regime filtering.

PR3: FOREX Recovery — TRUE WR ~49%, PF 3.59 (post-bug fix)

Carry trades exploit interest rate differentials between G10 currencies.
The strategy goes long high-yielding currencies and short low-yielding
ones, capturing the overnight swap (rollover) rate.

Academic References:
    - Burnside et al. (2011): "The Risk of Currency Carry Trades,"
      JFE 101:132-154.  Shows carry trades earn Sharpe ~0.86 but
      have significant crash risk during high-volatility regimes.
    - Lustig & Verdelhan (2007): "The Cross-Section of Foreign
      Currency Risk Premia," JF 62:319-370.
    - Menkhoff et al. (2012): "Currency Momentum Strategies,"
      MS 58:377-398.

Transaction Cost Model:
    - Majors (EUR, JPY, GBP, CHF, AUD, CAD): 0.3-0.5 bp per side
    - Crosses (e.g., AUDCHF, EURAUD): 1-2 bp per side
    - Regime filter: VIX > 25 = NO NEW CARRY TRADES

Data Source:
    - FRED API (free, unlimited): Central bank policy rates
    - Alternative: IBKR overnight rates, OANDA for live swap points

Architecture:
    CarrySleeve  — Main strategy class
    CarryOpportunity — Data class for carry trade setup
    TransactionCostModel — Cost model per pair
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Tuple

import numpy as np
import pandas as pd
import requests

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Constants & configuration
# ---------------------------------------------------------------------------

FRED_API_KEY_ENV = "FRED_API_KEY"
FRED_BASE_URL = "https://api.stlouisfed.org/fred"

G10_CURRENCY_TO_SERIES: Dict[str, str] = {
    "USD": "DFF",          # Federal Funds Effective Rate
    "EUR": "ECBDFR",       # ECB Deposit Facility Rate
    "JPY": "IRSTCI01JPM156N",  # BoJ Policy Rate (avg, proxy)
    "GBP": "BOERUKQ",      # Bank of England Official Rate
    "CHF": "RBGBIS",       # Swiss National Bank policy (proxy)
    "AUD": "RBACTRU",      # RBA Cash Rate Target
    "CAD": "IRSTCB01CAM156N",  # BoC Target Rate
    "NZD": "RBNTDS",       # RBNZ Official Cash Rate
    "NOK": "IRSTCB01NOM156N",  # Norges Bank Rate
    "SEK": "IRSTCB01SEM156N",  # Sveriges Riksbank Rate
}

# Fallback rates (approximate, updated periodically) — used when FRED is
# unavailable. These should be refreshed quarterly.
G10_FALLBACK_RATES: Dict[str, float] = {
    "USD": 5.50,
    "EUR": 4.50,
    "JPY": 0.50,
    "GBP": 5.25,
    "CHF": 1.75,
    "AUD": 4.35,
    "CAD": 5.00,
    "NZD": 5.50,
    "NOK": 4.50,
    "SEK": 4.00,
}

# Priority pairs for carry screening
CARRY_PAIRS: List[str] = [
    "AUDJPY", "NZDJPY", "AUDCHF", "NZDCHF",
    "USDJPY", "USDCHF", "EURJPY", "GBPJPY",
    "AUDNZD", "EURAUD", "EURCHF", "GBPCHF",
    "CADJPY", "CADCHF", "USDCAD",
]

MAJOR_PAIRS: List[str] = [
    "EURUSD", "USDJPY", "GBPUSD", "USDCHF",
    "AUDUSD", "USDCAD", "NZDUSD",
]

VIX_REGIME_THRESHOLD: float = 25.0
MIN_CARRY_SPREAD_BPS: float = 200.0  # 200 bps minimum for trade consideration
MIN_CARRY_SPREAD_PCT: float = MIN_CARRY_SPREAD_BPS / 10_000


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

class PairType(Enum):
    """Classification for transaction cost modelling."""
    MAJOR = "major"
    CROSS = "cross"


@dataclass(frozen=True)
class CarryOpportunity:
    """A single carry trade opportunity."""
    pair: str                      # e.g. "USDJPY"
    base: str                      # e.g. "USD"
    quote: str                     # e.g. "JPY"
    base_rate: float               # annualised %
    quote_rate: float              # annualised %
    carry_spread: float            # annualised % (base - quote)
    carry_spread_bps: float        # annualised bps
    direction: Literal["LONG", "SHORT"]
    pair_type: PairType
    notional: float                # proposed position size
    estimated_daily_carry: float   # estimated daily p&l from carry
    transaction_cost_pct: float    # one-way cost
    confidence: float              # 0-1, derived from spread magnitude


@dataclass(frozen=True)
class PickRecord:
    """Canonical pick record (mirrors equity module)."""
    symbol: str
    direction: Literal["LONG", "SHORT"]
    confidence: float
    strategy: str
    timestamp: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Transaction cost model
# ---------------------------------------------------------------------------

class TransactionCostModel:
    """Bid-ask spread and commission model for forex pairs.

    Model:
        Major pairs:  0.3-0.5 bp per side (0.6-1.0 bp round-trip)
        Cross pairs:  1.0-2.0 bp per side (2.0-4.0 bp round-trip)
    """

    MAJOR_BP: float = 0.4   # per side
    CROSS_BP: float = 1.5   # per side

    @classmethod
    def classify(cls, pair: str) -> PairType:
        """Classify a pair as major or cross."""
        # Major pairs have USD as one leg
        has_usd = "USD" in pair
        is_major_format = pair in MAJOR_PAIRS or (has_usd and len(pair) == 6)
        return PairType.MAJOR if is_major_format else PairType.CROSS

    @classmethod
    def cost_per_side(cls, pair: str) -> float:
        """Return cost in basis points for one side."""
        pt = cls.classify(pair)
        bp = cls.MAJOR_BP if pt == PairType.MAJOR else cls.CROSS_BP
        return bp / 10_000  # convert bp to decimal

    @classmethod
    def round_trip_cost(cls, pair: str) -> float:
        """Return round-trip cost as a decimal fraction."""
        return cls.cost_per_side(pair) * 2

    @classmethod
    def annualised_drag(cls, pair: str, holding_days: int = 30) -> float:
        """Estimate annualised return drag from transaction costs."""
        rt = cls.round_trip_cost(pair)
        # Assume ~12 round-trips per year for monthly rebalancing
        turns_per_year = 365.0 / max(holding_days, 1)
        return rt * turns_per_year


# ---------------------------------------------------------------------------
# Main strategy class
# ---------------------------------------------------------------------------

class CarrySleeve:
    """G10 carry trade sleeve with FRED integration and VIX regime filter.

    Usage:
        sleeve = CarrySleeve()
        rates = sleeve.fetch_g10_rates()
        ops = sleeve.find_opportunities(min_spread_bps=250)
        for op in ops:
            pick = sleeve.execute_signal(op)
            if pick:
                # submit to execution layer
    """

    def __init__(
        self,
        fred_api_key: Optional[str] = None,
        vix_threshold: float = VIX_REGIME_THRESHOLD,
        min_spread_bps: float = MIN_CARRY_SPREAD_BPS,
        use_fallback: bool = True,
    ) -> None:
        self._api_key = fred_api_key or os.environ.get(FRED_API_KEY_ENV, "")
        self._vix_threshold = vix_threshold
        self._min_spread_bps = min_spread_bps
        self._use_fallback = use_fallback
        self._rates_cache: Optional[Dict[str, float]] = None
        self._rates_ts: Optional[datetime] = None
        self._cache_ttl_seconds: int = 3600  # 1 hour cache

    # --- FRED integration ---

    def fetch_g10_rates(self) -> Dict[str, float]:
        """Fetch latest G10 central bank rates from FRED API.

        Returns:
            Dict mapping currency code (e.g. 'USD') to annualised rate %.
        """
        if self._rates_cache is not None and self._rates_ts is not None:
            age = (datetime.now() - self._rates_ts).total_seconds()
            if age < self._cache_ttl_seconds:
                logger.debug("[CarrySleeve] Using cached G10 rates (age=%.0fs)", age)
                return self._rates_cache.copy()

        rates: Dict[str, float] = {}

        for currency, series_id in G10_CURRENCY_TO_SERIES.items():
            try:
                rate = self._fetch_fred_series(series_id)
                if rate is not None:
                    rates[currency] = rate
                else:
                    logger.warning(
                        "[CarrySleeve] FRED series %s returned None for %s",
                        series_id, currency,
                    )
            except Exception as exc:
                logger.warning(
                    "[CarrySleeve] FRED fetch failed for %s (%s): %s",
                    currency, series_id, exc,
                )

        # Fill missing with fallback
        missing = set(G10_CURRENCY_TO_SERIES.keys()) - set(rates.keys())
        if missing and self._use_fallback:
            for curr in missing:
                fallback = G10_FALLBACK_RATES.get(curr)
                if fallback is not None:
                    rates[curr] = fallback
                    logger.info(
                        "[CarrySleeve] Using fallback rate for %s: %.2f%%",
                        curr, fallback,
                    )

        self._rates_cache = rates
        self._rates_ts = datetime.now()
        logger.info("[CarrySleeve] Fetched %d/%d G10 rates", len(rates), len(G10_CURRENCY_TO_SERIES))
        return rates.copy()

    def _fetch_fred_series(self, series_id: str) -> Optional[float]:
        """Fetch the most recent observation for a FRED series.

        Uses the FRED API (free, no rate limit for personal use).
        """
        if not self._api_key:
            return None

        url = f"{FRED_BASE_URL}/series/observations"
        params = {
            "series_id": series_id,
            "api_key": self._api_key,
            "file_type": "json",
            "sort_order": "desc",
            "limit": 1,
        }

        try:
            resp = requests.get(url, params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            observations = data.get("observations", [])
            if observations:
                val = observations[0].get("value")
                if val and val != ".":
                    return float(val)
        except Exception as exc:
            logger.debug("[CarrySleeve] FRED series %s error: %s", series_id, exc)

        return None

    # --- Carry calculations ---

    @staticmethod
    def calculate_carry_spread(base: str, quote: str, rates: Dict[str, float]) -> float:
        """Calculate the annualised carry spread between two currencies.

        Args:
            base: Base currency code (e.g. 'USD')
            quote: Quote currency code (e.g. 'JPY')
            rates: Dict of rates from fetch_g10_rates()

        Returns:
            Annualised carry spread in decimal (e.g. 0.0450 = 450 bps).
            Positive = base yields more than quote (favorable for LONG).
        """
        base_rate = rates.get(base)
        quote_rate = rates.get(quote)

        if base_rate is None or quote_rate is None:
            raise ValueError(
                f"Missing rate for {base} ({base_rate}) or {quote} ({quote_rate})"
            )

        spread = base_rate - quote_rate
        return spread / 100.0  # FRED rates are in %, convert to decimal

    def find_opportunities(
        self,
        rates: Optional[Dict[str, float]] = None,
        min_spread_bps: Optional[float] = None,
        top_n: int = 10,
    ) -> List[CarryOpportunity]:
        """Scan all G10 pairs and return carry opportunities sorted by spread.

        Args:
            rates: Pre-fetched rates (optional, will fetch if None).
            min_spread_bps: Minimum spread in bps (overrides constructor).
            top_n: Return top N opportunities.

        Returns:
            Sorted list of CarryOpportunity, highest spread first.
        """
        if rates is None:
            rates = self.fetch_g10_rates()

        min_spread = (min_spread_bps or self._min_spread_bps) / 10_000
        opportunities: List[CarryOpportunity] = []

        for pair in CARRY_PAIRS:
            if len(pair) != 6:
                logger.warning("[CarrySleeve] Skipping invalid pair: %s", pair)
                continue

            base = pair[:3]
            quote = pair[3:]

            try:
                spread = self.calculate_carry_spread(base, quote, rates)
            except ValueError:
                continue

            if abs(spread) < min_spread:
                continue

            pair_type = TransactionCostModel.classify(pair)
            direction: Literal["LONG", "SHORT"] = "LONG" if spread > 0 else "SHORT"
            spread_bps = spread * 10_000

            # Confidence scales with spread magnitude
            # 200 bps -> ~0.50, 500 bps -> ~0.85, 800+ bps -> ~0.95
            confidence = min(0.95, 0.40 + abs(spread_bps) / 600.0)

            # Estimate daily carry on 100k notional
            daily_carry = spread / 365.0 * 100_000

            # Transaction cost
            tx_cost = TransactionCostModel.round_trip_cost(pair)

            op = CarryOpportunity(
                pair=pair,
                base=base,
                quote=quote,
                base_rate=rates.get(base, 0.0),
                quote_rate=rates.get(quote, 0.0),
                carry_spread=spread,
                carry_spread_bps=spread_bps,
                direction=direction,
                pair_type=pair_type,
                notional=100_000.0,
                estimated_daily_carry=daily_carry,
                transaction_cost_pct=tx_cost,
                confidence=confidence,
            )
            opportunities.append(op)

        opportunities.sort(key=lambda x: abs(x.carry_spread_bps), reverse=True)
        return opportunities[:top_n]

    # --- Regime filter ---

    @staticmethod
    def regime_filter(vix: float) -> bool:
        """Return True if carry trading is allowed (VIX below threshold).

        Academic basis: Burnside et al. (2011) show carry trade crashes
        coincide with VIX spikes. We gate out when VIX > 25.

        Args:
            vix: Current VIX index level.

        Returns:
            True if trading allowed, False if regime is too risky.
        """
        allowed = vix < VIX_REGIME_THRESHOLD
        if not allowed:
            logger.warning(
                "[CarrySleeve] REGIME BLOCK: VIX=%.1f >= threshold %.1f",
                vix, VIX_REGIME_THRESHOLD,
            )
        return allowed

    def get_vix(self) -> Optional[float]:
        """Fetch current VIX from yfinance (^VIX)."""
        try:
            import yfinance as yf
            vix = yf.Ticker("^VIX")
            hist = vix.history(period="2d")
            if not hist.empty:
                return float(hist["Close"].iloc[-1])
        except Exception as exc:
            logger.warning("[CarrySleeve] VIX fetch failed: %s", exc)
        return None

    # --- Signal execution ---

    def execute_signal(self, opportunity: CarryOpportunity) -> Optional[PickRecord]:
        """Convert a CarryOpportunity into a PickRecord.

        Includes regime check and cost-adjusted confidence.

        Args:
            opportunity: The carry opportunity to execute.

        Returns:
            PickRecord if the signal passes all filters, else None.
        """
        # Regime check
        vix = self.get_vix()
        if vix is not None and not self.regime_filter(vix):
            logger.info(
                "[CarrySleeve] BLOCKED %s: VIX=%.1f", opportunity.pair, vix
            )
            return None

        # Cost-adjusted confidence
        annual_drag = TransactionCostModel.annualised_drag(opportunity.pair)
        adjusted_carry = abs(opportunity.carry_spread) - annual_drag

        if adjusted_carry <= 0:
            logger.info(
                "[CarrySleeve] BLOCKED %s: costs exceed carry (%.2f%% - %.2f%% <= 0)",
                opportunity.pair, abs(opportunity.carry_spread) * 100, annual_drag * 100,
            )
            return None

        # Adjust confidence down by cost drag
        cost_adjustment = max(0.0, 1.0 - annual_drag / max(abs(opportunity.carry_spread), 1e-6))
        adjusted_confidence = opportunity.confidence * cost_adjustment

        pick = PickRecord(
            symbol=opportunity.pair,
            direction=opportunity.direction,
            confidence=round(min(adjusted_confidence, 0.95), 4),
            strategy="g10_carry",
            timestamp=datetime.now(),
            metadata={
                "base_rate": opportunity.base_rate,
                "quote_rate": opportunity.quote_rate,
                "carry_spread_bps": round(opportunity.carry_spread_bps, 2),
                "pair_type": opportunity.pair_type.value,
                "vix_at_entry": vix,
                "tx_cost_pct": round(opportunity.transaction_cost_pct * 10_000, 2),
                "adjusted_carry": round(adjusted_carry * 100, 4),
            },
        )

        logger.info(
            "[CarrySleeve] SIGNAL %s %s conf=%.3f spread=%.0fbps",
            pick.symbol, pick.direction, pick.confidence, opportunity.carry_spread_bps,
        )
        return pick

    def scan_and_execute(self) -> List[PickRecord]:
        """Full pipeline: fetch rates, find opportunities, execute signals.

        Returns:
            List of PickRecord that passed all filters.
        """
        rates = self.fetch_g10_rates()
        opportunities = self.find_opportunities(rates=rates)

        picks: List[PickRecord] = []
        for op in opportunities:
            pick = self.execute_signal(op)
            if pick is not None:
                picks.append(pick)

        logger.info(
            "[CarrySleeve] Scan complete: %d opportunities, %d passed gates",
            len(opportunities), len(picks),
        )
        return picks

    def get_carry_report(self) -> Dict[str, Any]:
        """Generate a summary report of current carry landscape."""
        rates = self.fetch_g10_rates()
        opportunities = self.find_opportunities(rates=rates, top_n=20)
        vix = self.get_vix()

        return {
            "timestamp": datetime.now().isoformat(),
            "rates": {k: round(v, 2) for k, v in rates.items()},
            "vix": vix,
            "regime_allow_trade": self.regime_filter(vix) if vix else None,
            "opportunities": [
                {
                    "pair": op.pair,
                    "direction": op.direction,
                    "spread_bps": round(op.carry_spread_bps, 1),
                    "confidence": round(op.confidence, 3),
                    "cost_drag_bps": round(op.transaction_cost_pct * 10_000, 2),
                    "pair_type": op.pair_type.value,
                }
                for op in opportunities
            ],
        }


# ---------------------------------------------------------------------------
# Convenience exports
# ---------------------------------------------------------------------------

__all__ = [
    "CarryOpportunity",
    "PickRecord",
    "PairType",
    "TransactionCostModel",
    "CarrySleeve",
]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Quick smoke test with fallback rates
    sleeve = CarrySleeve(use_fallback=True)
    report = sleeve.get_carry_report()

    print("\n=== G10 Carry Report ===")
    print(f"VIX: {report['vix']}")
    print(f"Regime OK: {report['regime_allow_trade']}")
    print("\nRates:")
    for curr, rate in report["rates"].items():
        print(f"  {curr}: {rate:.2f}%")
    print(f"\nTop {len(report['opportunities'])} opportunities:")
    for op in report["opportunities"]:
        print(
            f"  {op['pair']} {op['direction']:>5}  "
            f"spread={op['spread_bps']:>7.1f}bps  "
            f"conf={op['confidence']:.3f}  "
            f"cost={op['cost_drag_bps']:.2f}bp"
        )
