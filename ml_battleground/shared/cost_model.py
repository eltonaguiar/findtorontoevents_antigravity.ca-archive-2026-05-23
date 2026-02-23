"""
Transaction cost model for crypto trading.
Adapted from alpha_engine/transaction_costs.py.
"""

# Round-trip costs (entry + exit) as decimal
COST_BY_TIER = {
    "tier1": 0.0025,   # BTC, ETH, BNB, SOL, XRP — tight spreads
    "tier2": 0.004,    # alt L1 — moderate spreads
    "tier3": 0.007,    # mid-cap — wider spreads
}

PAIR_TIER = {
    "BTCUSDT": "tier1", "ETHUSDT": "tier1", "BNBUSDT": "tier1",
    "SOLUSDT": "tier1", "XRPUSDT": "tier1",
    "ADAUSDT": "tier2", "DOTUSDT": "tier2", "AVAXUSDT": "tier2",
    "LINKUSDT": "tier2", "NEARUSDT": "tier2", "SUIUSDT": "tier2",
    "APTUSDT": "tier2",
    "DOGEUSDT": "tier3", "ARBUSDT": "tier3", "OPUSDT": "tier3",
    "INJUSDT": "tier3", "FETUSDT": "tier3", "TIAUSDT": "tier3",
    "SEIUSDT": "tier3", "FILUSDT": "tier3",
}


def round_trip_cost(pair: str) -> float:
    tier = PAIR_TIER.get(pair, "tier3")
    return COST_BY_TIER[tier]


def net_pnl(entry: float, exit_price: float, pair: str, signal_type: str = "BUY") -> float:
    """Net PnL percentage after costs."""
    cost = round_trip_cost(pair)
    if signal_type == "BUY":
        gross = (exit_price - entry) / entry
    else:
        gross = (entry - exit_price) / entry
    return gross - cost
