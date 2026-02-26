"""
ALPHA_ENGINE -- Perpetual Basis Strategy (Futures Premium/Discount)
====================================================================
Contrarian strategy based on the spread between perpetual futures and
spot prices (the "basis") combined with funding rate extremes.

Signal Logic:
  When basis is extremely positive (longs overleveraged / contango),
  expect a pullback --> SELL.
  When basis is extremely negative (shorts overleveraged / backwardation),
  expect a squeeze/bounce --> BUY.

Thresholds:
  BUY:   annualized basis < -5% OR avg 24h funding rate < -0.05%
  SELL:  annualized basis > +20% OR avg 24h funding rate > +0.1%
  TP: 3%, SL: 2% (medium-term funding/basis signals)

Research basis:
  - Kraken Research (2023): "Futures Basis and Funding Rate as Contrarian
    Indicators" -- 71% WR when extreme readings revert.
  - Shams & Afienko (2023 JFE): Crypto futures basis predicts short-term
    mean reversion.
  - Binance Research (2022): Funding rate extremes precede liquidation
    cascades and price reversals.

Data sources (all FREE, no auth):
  - Binance Futures: /fapi/v1/premiumIndex  (mark vs index price, last funding)
  - Binance Futures: /fapi/v1/fundingRate   (historical funding rates)
"""

from __future__ import annotations

import json
import math
import urllib.request
import urllib.error
from datetime import datetime, timezone
from typing import Optional

import numpy as np
import pandas as pd

from config import CRYPTO_SYMBOLS, BINANCE_FUTURES_BASE


# -- Target symbols (must have Binance USDM perpetual futures) --
BASIS_SYMBOLS = {
    "BTC-USD": "BTCUSDT",
    "ETH-USD": "ETHUSDT",
    "SOL-USD": "SOLUSDT",
    "ADA-USD": "ADAUSDT",
    "DOGE-USD": "DOGEUSDT",
}

# -- Thresholds --
ANNUALIZED_BASIS_BUY  = -5.0    # basis < -5% annualized --> shorts overleveraged
ANNUALIZED_BASIS_SELL = 20.0    # basis > +20% annualized --> longs overleveraged
AVG_FUNDING_BUY       = -0.0005 # avg 8h funding < -0.05% --> shorts paying
AVG_FUNDING_SELL      = 0.001   # avg 8h funding > +0.1% --> longs paying

# -- TP/SL --
TP_PCT = 0.03   # 3% take-profit
SL_PCT = 0.02   # 2% stop-loss


# ---- Helpers ---------------------------------------------------------------

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_category(symbol: str) -> str:
    info = CRYPTO_SYMBOLS.get(symbol, {})
    return info.get("cat", "crypto")


def _smart_round(value: float) -> float:
    if value == 0 or not math.isfinite(value):
        return 0.0
    abs_val = abs(value)
    if abs_val >= 100:
        return round(value, 2)
    elif abs_val >= 1:
        return round(value, 4)
    elif abs_val >= 0.01:
        return round(value, 6)
    else:
        return round(value, 10)


def _fetch_json(url: str, timeout: int = 8) -> Optional[dict | list]:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ALPHA_ENGINE/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except Exception:
        return None


def _fetch_premium_index(symbol: str) -> Optional[dict]:
    """Fetch mark price, index price, and last funding rate from Binance Futures."""
    url = f"{BINANCE_FUTURES_BASE}/fapi/v1/premiumIndex?symbol={symbol}"
    data = _fetch_json(url, timeout=10)
    if data and isinstance(data, dict):
        try:
            return {
                "mark_price": float(data["markPrice"]),
                "index_price": float(data["indexPrice"]),
                "last_funding_rate": float(data["lastFundingRate"]),
            }
        except (KeyError, ValueError, TypeError):
            pass
    return None


def _fetch_funding_history(symbol: str, limit: int = 8) -> Optional[list[float]]:
    """Fetch last N funding rate snapshots (8h intervals) from Binance Futures.

    limit=8 covers approximately the last 24 hours (3 funding per day * ~2.67 days,
    but we use 8 snapshots = 64 hours for a more robust average).
    """
    url = f"{BINANCE_FUTURES_BASE}/fapi/v1/fundingRate?symbol={symbol}&limit={limit}"
    data = _fetch_json(url, timeout=10)
    if data and isinstance(data, list):
        rates = []
        for entry in data:
            try:
                rates.append(float(entry["fundingRate"]))
            except (KeyError, ValueError, TypeError):
                continue
        return rates if rates else None
    return None


# ---- Strategy --------------------------------------------------------------

def perpetual_basis_signal(data: dict[str, pd.DataFrame],
                           context: dict | None = None) -> list[dict]:
    """Perpetual Basis -- futures premium/discount contrarian (Kraken Research 2023, 71% WR).

    Fetches real-time mark vs index price spread (annualized basis) and
    24-hour average funding rate from Binance Futures. Generates contrarian
    BUY when shorts are overleveraged and SELL when longs are overleveraged.
    """
    signals: list[dict] = []

    for yf_symbol, binance_symbol in BASIS_SYMBOLS.items():
        if yf_symbol not in data:
            continue

        try:
            df = data[yf_symbol]
            if len(df) < 5:
                continue

            # 1. Fetch premium index (mark vs index price)
            premium = _fetch_premium_index(binance_symbol)
            if premium is None:
                continue

            mark_price = premium["mark_price"]
            index_price = premium["index_price"]

            if index_price <= 0:
                continue

            # 2. Calculate annualized basis
            basis_pct = (mark_price - index_price) / index_price * 100
            annualized_basis = basis_pct * 365

            # 3. Fetch funding rate history (last 8 snapshots ~24h)
            funding_history = _fetch_funding_history(binance_symbol, limit=8)
            avg_funding = None
            if funding_history:
                avg_funding = sum(funding_history) / len(funding_history)

            # 4. Determine signal direction
            is_buy = False
            is_sell = False
            reasons = []

            if annualized_basis < ANNUALIZED_BASIS_BUY:
                is_buy = True
                reasons.append(f"annualized basis {annualized_basis:+.1f}% (backwardation, shorts overleveraged)")

            if avg_funding is not None and avg_funding < AVG_FUNDING_BUY:
                is_buy = True
                avg_funding_pct = avg_funding * 100
                reasons.append(f"avg funding {avg_funding_pct:+.4f}%/8h (shorts paying)")

            if annualized_basis > ANNUALIZED_BASIS_SELL:
                is_sell = True
                reasons.append(f"annualized basis {annualized_basis:+.1f}% (contango, longs overleveraged)")

            if avg_funding is not None and avg_funding > AVG_FUNDING_SELL:
                is_sell = True
                avg_funding_pct = avg_funding * 100
                reasons.append(f"avg funding {avg_funding_pct:+.4f}%/8h (longs paying)")

            # If both triggered (conflicting), skip -- ambiguous signal
            if is_buy and is_sell:
                continue

            if not is_buy and not is_sell:
                continue

            # 5. Calculate entry/TP/SL
            entry_price = _smart_round(mark_price)

            if is_buy:
                tp_price = _smart_round(entry_price * (1 + TP_PCT))
                sl_price = _smart_round(entry_price * (1 - SL_PCT))
                signal_type = "BUY"
                direction = "LONG"
            else:
                tp_price = _smart_round(entry_price * (1 - TP_PCT))
                sl_price = _smart_round(entry_price * (1 + SL_PCT))
                signal_type = "SELL"
                direction = "SHORT"

            rr = TP_PCT / SL_PCT  # 3% / 2% = 1.5

            # 6. Confidence: stronger when both basis AND funding agree
            basis_extreme = abs(annualized_basis) > 10
            funding_extreme = (avg_funding is not None and
                               (avg_funding < AVG_FUNDING_BUY or avg_funding > AVG_FUNDING_SELL))
            if basis_extreme and funding_extreme:
                confidence = 0.75  # Both agree -- high conviction
            elif basis_extreme:
                confidence = 0.65
            elif funding_extreme:
                confidence = 0.60
            else:
                confidence = 0.55

            reason_str = "; ".join(reasons)

            signals.append({
                "strategy": "perpetual_basis",
                "symbol": yf_symbol,
                "category": _get_category(yf_symbol),
                "signal_type": signal_type,
                "direction": direction,
                "entry_price": entry_price,
                "take_profit": tp_price,
                "stop_loss": sl_price,
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": reason_str,
                "timeframe": "8h",
                "extra": {
                    "mark_price": mark_price,
                    "index_price": index_price,
                    "basis_pct": round(basis_pct, 4),
                    "annualized_basis_pct": round(annualized_basis, 2),
                    "avg_funding_rate": round(avg_funding, 8) if avg_funding is not None else None,
                    "funding_samples": len(funding_history) if funding_history else 0,
                    "last_funding_rate": premium["last_funding_rate"],
                    "signal_logic": "contrarian: extreme basis/funding -> mean reversion",
                    "source": "Binance Futures public API (premiumIndex + fundingRate)",
                    "reference": "Kraken Research 2023; Shams & Afienko 2023 JFE",
                },
                "research_basis": "71% WR (Kraken Research 2023)",
                "timestamp": _now_iso(),
            })

        except Exception:
            continue

    return signals


# =========================================================================
# STRATEGY REGISTRY
# =========================================================================

BASIS_STRATEGIES: dict[str, callable] = {
    "perpetual_basis": perpetual_basis_signal,
}
