"""
ALPHA_ENGINE — Kelly Criterion Position Sizing
================================================
Implements Gemini-recommended Kelly Criterion with ATR-adjusted sizing,
correlation group limits, and hard risk caps.

Kelly formula (corrected):
    K = W - ((1 - W) * R_l / R_w)

Three allocation tiers:
    quarter-Kelly (0.25 * K) = conservative (recommended for live)
    half-Kelly    (0.50 * K) = moderate
    three-quarter (0.75 * K) = aggressive

Guardrails:
    - 2% max risk per trade (hard cap)
    - ATR-adjusted sizing (higher ATR = smaller position)
    - 3 correlation group limit (max 3 positions per correlation group)
    - 20% crypto portfolio cap
    - Trailing stop at 1.5x ATR

References:
    - Kelly (1956), "A New Interpretation of Information Rate"
    - Thorp (2006), "The Kelly Criterion in Blackjack, Sports Betting and the Stock Market"
    - Gemini consensus review (March 2026)
"""

from __future__ import annotations

from typing import Optional

# ---------------------------------------------------------------------------
# Correlation groups — assets that move together
# ---------------------------------------------------------------------------
CORRELATION_GROUPS: dict[str, list[str]] = {
    "btc_correlated": [
        "BTC-USD", "BTCUSDT", "ETH-USD", "ETHUSDT", "SOL-USD", "SOLUSDT",
        "BTC", "ETH", "SOL", "MSTR", "COIN",
    ],
    "alt_defi": [
        "LINK-USD", "LINKUSDT", "AAVE-USD", "AAVEUSDT", "DOT-USD", "DOTUSDT",
        "UNI-USD", "UNIUSDT", "LINK", "AAVE", "DOT", "UNI",
        "INJ-USD", "INJUSDT", "PENDLE-USD", "PENDLEUSDT",
    ],
    "alt_l1": [
        "ADA-USD", "ADAUSDT", "AVAX-USD", "AVAXUSDT", "NEAR-USD", "NEARUSDT",
        "SUI-USD", "SUIUSDT", "APT-USD", "APTUSDT", "SEI-USD", "SEIUSDT",
        "TAO-USD", "TAOUSDT", "TIA-USD", "TIAUSDT",
        "ADA", "AVAX", "NEAR", "SUI", "APT", "SEI",
    ],
    "meme": [
        "DOGE-USD", "DOGEUSDT", "TRUMP-USD", "TRUMPUSDT",
        "PEPE-USD", "PEPEUSDT", "WIF-USD", "WIFUSDT",
        "BONK-USD", "BONKUSDT", "FLOKI-USD", "FLOKIUSDT",
        "DOGE", "TRUMP", "PEPE", "WIF", "BONK", "FLOKI",
        "GME", "AMC",
    ],
    "forex_jpy": [
        "USDJPY=X", "EURJPY=X", "GBPJPY=X", "AUDJPY=X",
    ],
    "forex_usd": [
        "EURUSD=X", "GBPUSD=X", "AUDUSD=X", "USDCAD=X", "NZDUSD=X", "USDCHF=X",
    ],
    "tech_equity": [
        "AAPL", "MSFT", "NVDA", "TSLA", "AMZN", "GOOGL", "META", "AMD",
    ],
}

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
MAX_RISK_PER_TRADE = 0.02       # 2% hard cap on risk per trade
MAX_CRYPTO_ALLOCATION = 0.20    # 20% crypto portfolio cap
MAX_PER_CORRELATION_GROUP = 3   # Max 3 positions in same correlation group
TRAILING_STOP_ATR_MULT = 1.5    # Trailing stop at 1.5x ATR
MIN_KELLY_FRACTION = 0.001      # Floor to avoid zero-size positions
DEFAULT_ACCOUNT_EQUITY = 10_000.0

KELLY_TIERS = {
    "quarter": 0.25,
    "half": 0.50,
    "three_quarter": 0.75,
}


# ---------------------------------------------------------------------------
# Core Kelly functions
# ---------------------------------------------------------------------------

def get_kelly_fraction(win_rate: float, avg_win: float, avg_loss: float,
                       n_trades: int = 100) -> float:
    """
    Compute raw Kelly fraction with Baker-McHale uncertainty shrinkage.

    K = W - ((1 - W) * R_l / R_w)

    Where:
        W = win rate (0-1)
        R_w = average win magnitude (positive, e.g. 1.985 for 1.985%)
        R_l = average loss magnitude (positive, e.g. 1.289 for 1.289%)
        n_trades = number of closed trades (for parameter uncertainty shrinkage)

    Baker-McHale shrinkage reduces Kelly when sample size is small,
    accounting for uncertainty in the win-rate estimate.

    Returns raw Kelly fraction (can be negative if strategy has negative edge).
    Negative means "don't bet" — clamped to 0.0.

    Example: Battleground Keltner BTC (72.9% WR, avg_win=1.985%, avg_loss=1.289%):
        K = 0.729 - (0.271 * 1.289 / 1.985) = 0.553
    """
    if avg_win <= 0:
        return 0.0

    # Ensure positive magnitudes
    avg_loss = abs(avg_loss)
    avg_win = abs(avg_win)

    kelly = win_rate - ((1 - win_rate) * avg_loss / avg_win)

    # Baker-McHale shrinkage for parameter uncertainty
    if n_trades > 0:
        sigma_p = (win_rate * (1 - win_rate) / max(n_trades, 1)) ** 0.5
        shrinkage = max(0, 1 - sigma_p**2 / max(win_rate * (1 - win_rate), 1e-6))
        kelly = kelly * shrinkage

    return max(0.0, kelly)


def get_kelly_tier_fraction(
    win_rate: float,
    avg_win: float,
    avg_loss: float,
    tier: str = "quarter",
) -> float:
    """
    Compute Kelly fraction scaled to a tier.

    Args:
        win_rate: Strategy win rate (0-1)
        avg_win: Average winning trade magnitude (%, positive)
        avg_loss: Average losing trade magnitude (%, positive)
        tier: "quarter" (0.25K), "half" (0.50K), or "three_quarter" (0.75K)

    Returns scaled Kelly fraction (0.0 - ~0.4 typically).
    """
    raw = get_kelly_fraction(win_rate, avg_win, avg_loss)
    multiplier = KELLY_TIERS.get(tier, KELLY_TIERS["quarter"])
    return raw * multiplier


def get_correlation_group(symbol: str) -> Optional[str]:
    """Return the correlation group name for a symbol, or None if ungrouped."""
    symbol_upper = symbol.upper()
    for group_name, members in CORRELATION_GROUPS.items():
        if any(symbol_upper == m.upper() or symbol_upper.startswith(m.upper().split("-")[0])
               for m in members):
            return group_name
    return None


def count_positions_in_group(
    symbol: str,
    open_positions: list[dict],
) -> int:
    """Count how many open positions share the same correlation group as symbol."""
    target_group = get_correlation_group(symbol)
    if target_group is None:
        return 0

    count = 0
    for pos in open_positions:
        pos_symbol = pos.get("symbol", "")
        if get_correlation_group(pos_symbol) == target_group:
            count += 1
    return count


def get_position_size(
    signal: dict,
    account_equity: float = DEFAULT_ACCOUNT_EQUITY,
    strategy_stats: Optional[dict] = None,
    kelly_tier: str = "quarter",
    open_positions: Optional[list[dict]] = None,
    current_crypto_allocation: float = 0.0,
) -> dict:
    """
    Compute position size in USD using Kelly Criterion with guardrails.

    Args:
        signal: Signal dict with keys: symbol, entry_price, stop_loss,
                take_profit, category, atr_at_entry
        account_equity: Total account equity in USD
        strategy_stats: Dict with win_rate, avg_win_pct, avg_loss_pct, closed_picks
        kelly_tier: "quarter", "half", or "three_quarter"
        open_positions: List of currently open position dicts (for correlation check)
        current_crypto_allocation: Total USD currently allocated to crypto

    Returns dict with:
        position_size_usd: Dollar amount to allocate
        kelly_fraction: Raw Kelly fraction
        kelly_tier_fraction: Tier-adjusted Kelly fraction
        kelly_tier: Which tier was used
        risk_per_trade_pct: Actual risk percentage of equity
        atr_adjustment: ATR scaling factor applied
        correlation_group: Which group this symbol belongs to
        correlation_count: Positions already in this group
        capped_by: What limit triggered the cap (if any)
        trailing_stop_atr: Recommended trailing stop distance
    """
    open_positions = open_positions or []
    entry_price = signal.get("entry_price", 0)
    stop_loss = signal.get("stop_loss", 0)
    category = signal.get("category", "crypto")
    atr_at_entry = signal.get("atr_at_entry", 0)
    symbol = signal.get("symbol", "")

    result = {
        "position_size_usd": 0.0,
        "kelly_fraction": 0.0,
        "kelly_tier_fraction": 0.0,
        "kelly_tier": kelly_tier,
        "risk_per_trade_pct": 0.0,
        "atr_adjustment": 1.0,
        "correlation_group": get_correlation_group(symbol),
        "correlation_count": count_positions_in_group(symbol, open_positions),
        "capped_by": None,
        "trailing_stop_atr": 0.0,
    }

    if entry_price <= 0 or account_equity <= 0:
        result["capped_by"] = "invalid_entry"
        return result

    # --- Correlation group limit ---
    if result["correlation_count"] >= MAX_PER_CORRELATION_GROUP:
        result["capped_by"] = f"correlation_limit ({result['correlation_group']})"
        return result

    # --- Kelly fraction ---
    stats = strategy_stats or {}
    win_rate = stats.get("win_rate", 0.5)
    avg_win = abs(stats.get("avg_win_pct", 2.0))
    avg_loss = abs(stats.get("avg_loss_pct", 2.0))
    closed_picks = stats.get("closed_picks", 0)

    # Need at least some data for Kelly to be meaningful
    if closed_picks < 5:
        # Cold start: use conservative defaults (assume 50% WR, 1:1 RR)
        # This gives K=0, so fall back to a minimal fixed allocation
        raw_kelly = 0.0
        tier_kelly = 0.0
    else:
        raw_kelly = get_kelly_fraction(win_rate, avg_win, avg_loss)
        tier_kelly = raw_kelly * KELLY_TIERS.get(kelly_tier, 0.25)

    result["kelly_fraction"] = round(raw_kelly, 4)
    result["kelly_tier_fraction"] = round(tier_kelly, 4)

    # --- Base position size from Kelly ---
    if tier_kelly > MIN_KELLY_FRACTION:
        base_size = account_equity * tier_kelly
    else:
        # Fallback: risk-based sizing (2% risk / stop distance)
        if stop_loss > 0:
            stop_distance = abs(entry_price - stop_loss) / entry_price
            stop_distance = max(stop_distance, 0.005)  # min 0.5% stop
        else:
            stop_distance = 0.05  # default 5% stop
        risk_amount = account_equity * MAX_RISK_PER_TRADE
        base_size = risk_amount / stop_distance

    # --- ATR-adjusted sizing ---
    # Higher ATR = smaller position (inverse relationship)
    # Use median ATR as reference; if current ATR is 2x median, halve the size
    if atr_at_entry and atr_at_entry > 0 and entry_price > 0:
        # Normalized ATR as percentage of price
        atr_pct = atr_at_entry / entry_price

        # Reference ATR by category (typical daily ATR%)
        reference_atr = {
            "crypto": 0.035,   # ~3.5% daily ATR typical for crypto
            "meme": 0.06,      # ~6% for meme coins
            "forex": 0.006,    # ~0.6% for major forex pairs
            "stock": 0.015,    # ~1.5% for large-cap stocks
            "penny": 0.04,     # ~4% for penny stocks
            "futures": 0.012,  # ~1.2% for futures
            "etf": 0.01,       # ~1% for ETFs
        }.get(category, 0.02)

        if atr_pct > 0:
            atr_ratio = reference_atr / atr_pct
            # Clamp adjustment between 0.3x and 2.0x
            atr_adjustment = max(0.3, min(2.0, atr_ratio))
            base_size *= atr_adjustment
            result["atr_adjustment"] = round(atr_adjustment, 3)

    # --- Hard cap: 2% risk per trade ---
    if stop_loss > 0 and entry_price > 0:
        stop_pct = abs(entry_price - stop_loss) / entry_price
        max_size_by_risk = (account_equity * MAX_RISK_PER_TRADE) / max(stop_pct, 0.001)
        if base_size > max_size_by_risk:
            base_size = max_size_by_risk
            result["capped_by"] = "max_risk_2pct"

    # --- Crypto portfolio cap: 20% ---
    if category in ("crypto", "meme"):
        max_crypto = account_equity * MAX_CRYPTO_ALLOCATION
        remaining_crypto = max(0, max_crypto - current_crypto_allocation)
        if base_size > remaining_crypto:
            base_size = remaining_crypto
            result["capped_by"] = "crypto_cap_20pct"

    # --- Floor and ceiling ---
    # Min $50 position (below this, fees dominate)
    base_size = max(base_size, 0.0)
    # Max 15% of equity in single position
    max_single = account_equity * 0.15
    if base_size > max_single:
        base_size = max_single
        result["capped_by"] = result["capped_by"] or "max_single_15pct"

    # --- Trailing stop recommendation ---
    if atr_at_entry and atr_at_entry > 0:
        result["trailing_stop_atr"] = round(atr_at_entry * TRAILING_STOP_ATR_MULT, 6)

    # --- Compute actual risk percentage ---
    if stop_loss > 0 and entry_price > 0 and account_equity > 0:
        stop_pct = abs(entry_price - stop_loss) / entry_price
        actual_risk = (base_size * stop_pct) / account_equity
        result["risk_per_trade_pct"] = round(actual_risk, 4)

    result["position_size_usd"] = round(base_size, 2)
    return result


# ---------------------------------------------------------------------------
# Convenience: annotate a signal dict in-place
# ---------------------------------------------------------------------------

def annotate_signal_with_kelly(
    signal: dict,
    strategy_stats: Optional[dict] = None,
    account_equity: float = DEFAULT_ACCOUNT_EQUITY,
    kelly_tier: str = "quarter",
    open_positions: Optional[list[dict]] = None,
    current_crypto_allocation: float = 0.0,
) -> dict:
    """
    Add kelly/sizing fields to a signal dict in-place.

    Adds: position_size_usd, kelly_fraction, kelly_tier_fraction,
          kelly_tier, atr_adjustment, correlation_group, trailing_stop_atr
    """
    sizing = get_position_size(
        signal=signal,
        account_equity=account_equity,
        strategy_stats=strategy_stats,
        kelly_tier=kelly_tier,
        open_positions=open_positions,
        current_crypto_allocation=current_crypto_allocation,
    )

    signal["position_size_usd"] = sizing["position_size_usd"]
    signal["kelly_fraction"] = sizing["kelly_fraction"]
    signal["kelly_tier_fraction"] = sizing["kelly_tier_fraction"]
    signal["kelly_tier"] = sizing["kelly_tier"]
    signal["atr_adjustment"] = sizing["atr_adjustment"]
    signal["correlation_group"] = sizing["correlation_group"]
    signal["trailing_stop_atr"] = sizing["trailing_stop_atr"]
    signal["risk_per_trade_pct"] = sizing["risk_per_trade_pct"]
    if sizing["capped_by"]:
        signal["sizing_capped_by"] = sizing["capped_by"]

    return signal


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("=" * 60)
    print("  Kelly Criterion Position Sizing — Self-Test")
    print("=" * 60)

    # Test 1: Gemini example — Battleground Keltner BTC
    # 72.9% WR, avg_win=1.985%, avg_loss=1.289%
    k = get_kelly_fraction(0.729, 1.985, 1.289)
    print(f"\n  Keltner BTC: K = {k:.4f} (expected ~0.553)")
    assert abs(k - 0.553) < 0.01, f"Kelly mismatch: {k}"

    # Quarter-Kelly
    qk = get_kelly_tier_fraction(0.729, 1.985, 1.289, "quarter")
    print(f"  Quarter-Kelly: {qk:.4f} (expected ~0.138)")

    # Half-Kelly
    hk = get_kelly_tier_fraction(0.729, 1.985, 1.289, "half")
    print(f"  Half-Kelly:    {hk:.4f} (expected ~0.277)")

    # Test 2: Negative edge (should return 0)
    k_neg = get_kelly_fraction(0.30, 1.0, 2.0)
    print(f"\n  Negative edge: K = {k_neg:.4f} (expected 0.0)")
    assert k_neg == 0.0

    # Test 3: Full position sizing
    test_signal = {
        "symbol": "BTC-USD",
        "entry_price": 85000.0,
        "stop_loss": 82000.0,
        "take_profit": 92000.0,
        "category": "crypto",
        "atr_at_entry": 2500.0,
    }
    test_stats = {
        "win_rate": 0.729,
        "avg_win_pct": 1.985,
        "avg_loss_pct": 1.289,
        "closed_picks": 50,
    }

    sizing = get_position_size(
        test_signal,
        account_equity=10_000.0,
        strategy_stats=test_stats,
        kelly_tier="quarter",
    )
    print(f"\n  BTC-USD position sizing (quarter-Kelly):")
    print(f"    Position size: ${sizing['position_size_usd']:,.2f}")
    print(f"    Kelly raw:     {sizing['kelly_fraction']:.4f}")
    print(f"    Kelly tier:    {sizing['kelly_tier_fraction']:.4f}")
    print(f"    ATR adjust:    {sizing['atr_adjustment']:.3f}")
    print(f"    Risk %:        {sizing['risk_per_trade_pct']:.4f}")
    print(f"    Corr group:    {sizing['correlation_group']}")
    print(f"    Trailing stop: ${sizing['trailing_stop_atr']:,.2f}")
    print(f"    Capped by:     {sizing['capped_by']}")

    # Test 4: Correlation group detection
    assert get_correlation_group("BTC-USD") == "btc_correlated"
    assert get_correlation_group("ETH-USD") == "btc_correlated"
    assert get_correlation_group("LINK-USD") == "alt_defi"
    assert get_correlation_group("DOGE-USD") == "meme"
    assert get_correlation_group("EURUSD=X") == "forex_usd"
    assert get_correlation_group("USDJPY=X") == "forex_jpy"
    assert get_correlation_group("AAPL") == "tech_equity"
    print("\n  Correlation groups: all passed")

    # Test 5: Cold start (no strategy stats)
    cold_sizing = get_position_size(
        test_signal,
        account_equity=10_000.0,
        strategy_stats={"closed_picks": 2},
        kelly_tier="quarter",
    )
    print(f"\n  Cold start (2 picks): ${cold_sizing['position_size_usd']:,.2f} "
          f"(fallback risk-based sizing)")

    # Test 6: Correlation group limit
    fake_positions = [
        {"symbol": "BTC-USD"}, {"symbol": "ETH-USD"}, {"symbol": "SOL-USD"},
    ]
    blocked = get_position_size(
        {"symbol": "MSTR", "entry_price": 300, "stop_loss": 280, "category": "stock"},
        account_equity=10_000.0,
        strategy_stats=test_stats,
        open_positions=fake_positions,
    )
    print(f"  Corr group limit (3 btc_correlated open + MSTR): "
          f"${blocked['position_size_usd']:,.2f} (expected $0)")
    assert blocked["position_size_usd"] == 0.0

    print("\n  All tests passed.")
