#!/usr/bin/env python3
"""
Non-Crypto Consensus Engine
============================
Aggregates non-crypto picks from multiple independent sources and applies
consensus voting: only promotes picks where ≥2 independent sources agree
on direction for the same symbol.

Sources:
- CTA replicator strategies (copy_trader_intel/cta_strategy_replicator.py)
- Alpha engine forex/equity strategies (forex_strategies.py, equity_strategies.py)
- IG/DailyFX contrarian sentiment (multi_asset_copytrader_scraper.py)
- Copy trader picks (data/forex_copytrader_picks.json)

Output: data/non_crypto_consensus_picks.json
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from collections import defaultdict

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)


def load_json_picks(filepath: Path) -> list[dict]:
    """Load picks from a JSON file, return empty list on failure.

    Accepts two shapes for backward compat across the pipeline:
      - legacy list:  [pick, pick, ...]
      - new dict:     {"picks": [pick, ...], "timestamp": ..., ...}
    Cherry-picked from PR #243 (skeleton only — the non_crypto_copytrader
    source-4 wiring from that PR was dropped; this helper is standalone).
    """
    if not filepath.exists():
        return []
    try:
        with open(filepath) as f:
            data = json.load(f)
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            return data.get("picks", [])
        return []
    except Exception:
        return []


def consensus_vote(all_picks: list[dict], min_agreement: int = 2) -> list[dict]:
    """
    Aggregate picks by symbol and apply consensus voting.

    For each symbol:
    - Count BUY votes and SELL votes from independent strategies
    - If BUY votes >= min_agreement and > SELL votes: emit BUY with boosted confidence
    - If SELL votes >= min_agreement and > BUY votes: emit SELL with boosted confidence
    - Otherwise: no consensus, drop symbol

    Returns list of consensus picks with agreement metadata.
    """
    # Group by symbol
    symbol_votes: dict[str, dict] = defaultdict(lambda: {
        "buy_picks": [], "sell_picks": [],
        "buy_strategies": set(), "sell_strategies": set()
    })

    for pick in all_picks:
        symbol = pick.get("symbol", "")
        sig_type = str(pick.get("signal_type", pick.get("direction", ""))).upper()
        strategy = pick.get("strategy", "unknown")

        if sig_type in ("BUY", "LONG"):
            symbol_votes[symbol]["buy_picks"].append(pick)
            symbol_votes[symbol]["buy_strategies"].add(strategy)
        elif sig_type in ("SELL", "SHORT"):
            symbol_votes[symbol]["sell_picks"].append(pick)
            symbol_votes[symbol]["sell_strategies"].add(strategy)

    consensus_picks = []
    for symbol, votes in symbol_votes.items():
        n_buy = len(votes["buy_strategies"])
        n_sell = len(votes["sell_strategies"])

        if n_buy >= min_agreement and n_buy > n_sell:
            # Consensus BUY - pick the highest confidence BUY signal
            best = max(votes["buy_picks"], key=lambda p: p.get("confidence", 0))
            consensus_pick = _build_consensus_pick(
                best, symbol, "BUY", n_buy, n_sell,
                list(votes["buy_strategies"])
            )
            consensus_picks.append(consensus_pick)

        elif n_sell >= min_agreement and n_sell > n_buy:
            # Consensus SELL - pick the highest confidence SELL signal
            best = max(votes["sell_picks"], key=lambda p: p.get("confidence", 0))
            consensus_pick = _build_consensus_pick(
                best, symbol, "SELL", n_sell, n_buy,
                list(votes["sell_strategies"])
            )
            consensus_picks.append(consensus_pick)
        # else: no consensus, symbol is dropped

    return consensus_picks


def _build_consensus_pick(
    best_pick: dict, symbol: str, direction: str,
    agree_count: int, disagree_count: int,
    agreeing_strategies: list[str]
) -> dict:
    """Build a consensus pick with enriched metadata."""
    base_conf = best_pick.get("confidence", 0.6)
    # Boost confidence by ~5% per agreeing strategy (capped at 0.85)
    consensus_conf = min(0.85, base_conf + 0.05 * (agree_count - 1))

    return {
        "id": f"consensus_{symbol}_{direction}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M')}",
        "strategy": f"non_crypto_consensus",
        "symbol": symbol,
        "category": best_pick.get("category", "unknown"),
        "asset_class": best_pick.get("asset_class", best_pick.get("category", "unknown")).upper(),
        "signal_type": direction,
        "direction": "LONG" if direction == "BUY" else "SHORT",
        "entry_price": best_pick.get("entry_price"),
        "take_profit": best_pick.get("take_profit"),
        "stop_loss": best_pick.get("stop_loss"),
        "confidence": round(consensus_conf, 3),
        "risk_reward": best_pick.get("risk_reward", 1.0),
        "reason": (
            f"[Consensus {agree_count}v{disagree_count}] "
            f"Strategies: {', '.join(agreeing_strategies[:5])}. "
            f"Original: {best_pick.get('reason', '')[:200]}"
        ),
        "status": "OPEN",
        "forward_validated": False,
        "forward_test_only": True,
        "source_system": "non_crypto_consensus",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "extra": {
            "consensus_direction": direction,
            "agree_count": agree_count,
            "disagree_count": disagree_count,
            "agreeing_strategies": agreeing_strategies,
            "base_confidence": base_conf,
            "consensus_boost": round(consensus_conf - base_conf, 3),
        },
    }


def run_consensus() -> list[dict]:
    """Load picks from all sources and run consensus voting."""
    all_picks = []

    # Source 1: CTA replicator picks
    cta_path = DATA_DIR / "cta_picks.json"
    cta_picks = load_json_picks(cta_path)
    all_picks.extend(cta_picks)

    # Source 2: Forex copytrader picks
    forex_ct_path = DATA_DIR / "forex_copytrader_picks.json"
    forex_picks = load_json_picks(forex_ct_path)
    all_picks.extend(forex_picks)

    # Source 3: Multi-asset picks
    multi_picks_path = DATA_DIR / "multi_asset_picks.json"
    multi_picks = load_json_picks(multi_picks_path)
    all_picks.extend(multi_picks)

    # Source 4: Commodities picks
    # Filename was "commodities_copytrader_picks.json" — typo: scraper writes
    # "commodity_copytrader_picks.json" (singular). Fixed 2026-04-18.
    commodity_path = DATA_DIR / "commodity_copytrader_picks.json"
    commodity_picks = load_json_picks(commodity_path)
    all_picks.extend(commodity_picks)

    # Source 5: Equity picks
    # Filename was "equity_copytrader_picks.json" — typo: scraper writes
    # "stocks_copytrader_picks.json". Fixed 2026-04-18.
    equity_path = DATA_DIR / "stocks_copytrader_picks.json"
    equity_picks = load_json_picks(equity_path)
    all_picks.extend(equity_picks)

    # Source 6: Futures picks (loader missing entirely until 2026-04-18 —
    # the file has been generated by okx_futures_scraper.py for some time
    # but was never being read into consensus aggregation).
    futures_path = DATA_DIR / "futures_copytrader_picks.json"
    futures_picks = load_json_picks(futures_path)
    all_picks.extend(futures_picks)

    if not all_picks:
        print("[consensus] No picks found from any source")
        return []

    print(f"[consensus] Loaded {len(all_picks)} total picks from "
          f"CTA({len(cta_picks)}) + ForexCT({len(forex_picks)}) + "
          f"Multi({len(multi_picks)}) + Commodity({len(commodity_picks)}) + "
          f"Equity({len(equity_picks)}) + Futures({len(futures_picks)})")

    # Run consensus voting (require ≥2 independent strategies to agree)
    consensus = consensus_vote(all_picks, min_agreement=2)

    print(f"[consensus] {len(consensus)} consensus picks generated "
          f"from {len(all_picks)} raw picks")

    # Save consensus picks
    output_path = DATA_DIR / "non_crypto_consensus_picks.json"
    with open(output_path, "w") as f:
        json.dump(consensus, f, indent=2, default=str)
    print(f"[consensus] Saved to {output_path}")

    return consensus


if __name__ == "__main__":
    results = run_consensus()
    for pick in results:
        extra = pick.get("extra", {})
        print(f"  {pick['symbol']}: {pick['signal_type']} "
              f"(conf={pick['confidence']:.3f}, "
              f"agree={extra.get('agree_count', 0)}v{extra.get('disagree_count', 0)}, "
              f"strategies={extra.get('agreeing_strategies', [])})")
