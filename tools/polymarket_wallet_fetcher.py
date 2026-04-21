"""Polymarket wallet fetcher — skeleton for skill-vs-luck analysis.

Probed endpoints (2026-04-21):
  - https://gamma-api.polymarket.com/markets            -> markets metadata (public, works)
  - https://data-api.polymarket.com/positions?user=0x.. -> per-wallet positions (works)
  - https://data-api.polymarket.com/activity?user=0x..  -> per-wallet trade history (public, works)
  - NO public leaderboard endpoint as of this writing. Top-wallet discovery
    requires one of:
      1. A Polymarket subgraph on The Graph
         (e.g. https://thegraph.com/explorer/subgraphs/polymarket)
      2. A Dune Analytics dashboard / query
      3. Scraping the Polymarket UI leaderboard page
      4. Onchain indexing of Polygon trade events against known Polymarket
         CTF exchange contracts

Until one of those is wired up, this fetcher works in "seed-list" mode: you
supply a list of wallet addresses, and it pulls each wallet's resolved-market
trade history and converts it into per-trade returns.

Integration with skill_vs_luck_filter:

    wallets = ["0xabc...", "0xdef..."]
    data = fetch_wallets_returns(wallets)  # dict[address -> list[return_pct]]
    from tools.skill_vs_luck_filter import rank_traders, summarize
    ranked = rank_traders(data)
    print(summarize(ranked))
"""
from __future__ import annotations

import json
import time
from typing import Iterable
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

BASE_GAMMA = "https://gamma-api.polymarket.com"
BASE_DATA = "https://data-api.polymarket.com"

USER_AGENT = "findtorontoevents-skill-vs-luck/0.1"


def _http_get_json(url: str, timeout: float = 15.0) -> dict | list | None:
    req = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(req, timeout=timeout) as r:
            raw = r.read()
        if not raw:
            return None
        return json.loads(raw.decode("utf-8"))
    except HTTPError as e:
        if e.code == 404:
            return None
        raise
    except URLError:
        return None


def fetch_positions(wallet: str, limit: int = 500) -> list[dict]:
    """Per-wallet positions (open + closed). Each has market_id + shares + avg_price."""
    url = f"{BASE_DATA}/positions?user={wallet}&limit={limit}"
    out = _http_get_json(url)
    return out if isinstance(out, list) else []


def fetch_activity(wallet: str, limit: int = 500) -> list[dict]:
    """Per-wallet activity feed (trades, liquidity, redemptions)."""
    url = f"{BASE_DATA}/activity?user={wallet}&limit={limit}"
    out = _http_get_json(url)
    return out if isinstance(out, list) else []


def fetch_market(condition_id: str) -> dict | None:
    """Market metadata incl. resolution outcome once settled."""
    url = f"{BASE_GAMMA}/markets?condition_ids={condition_id}"
    out = _http_get_json(url)
    if isinstance(out, list) and out:
        return out[0]
    return None


def trade_return_pct(trade: dict, market_outcome: float | None) -> float | None:
    """Convert a single Polymarket trade into a realized return percentage.

    trade: activity record from /activity?user=...
    market_outcome: 1.0 if YES settled, 0.0 if NO settled, else None (unresolved).

    Return = (realized_value - price_paid) / price_paid * 100

    Sign convention: if the trader BOUGHT YES at 0.30 and YES resolved TRUE,
    their realized value per share is 1.0, so return = (1.0 - 0.30)/0.30 * 100 ~= +233%.
    If BOUGHT YES and NO resolved true, realized value = 0, return = -100%.
    SHORT (sold shares they didn't hold) is treated symmetrically.
    """
    if market_outcome is None:
        return None
    side = (trade.get("side") or trade.get("type") or "").upper()
    price = trade.get("price")
    outcome_index = trade.get("outcomeIndex")  # 0 or 1 typically
    try:
        price = float(price)
    except (TypeError, ValueError):
        return None
    if not (0.0 < price < 1.0):
        return None

    # Map market_outcome (YES/NO) to the outcome the trader bet on
    bet_on_yes = (outcome_index == 0)  # Polymarket convention: 0 = YES
    trader_long = side in ("BUY", "LONG", "LIMIT_BUY")
    # If trader bought YES and market resolved YES: win
    # If trader sold YES (shorted): win if market resolved NO
    resolved_yes = market_outcome >= 0.5
    won = (trader_long and bet_on_yes == resolved_yes) or \
          (not trader_long and bet_on_yes != resolved_yes)
    realized = 1.0 if won else 0.0
    # return on capital put up: (realized - price) / price (long)
    # for short, capital put up is (1 - price), realized for short = (1 - realized)
    if trader_long:
        return (realized - price) / price * 100.0
    else:
        return ((1.0 - realized) - (1.0 - price)) / (1.0 - price) * 100.0


def fetch_wallets_returns(
    wallets: Iterable[str],
    throttle_sec: float = 0.25,
) -> dict[str, list[float]]:
    """For each wallet, produce a list of per-trade returns (resolved markets only)."""
    out: dict[str, list[float]] = {}
    # Cache market outcomes so we don't refetch for every wallet
    market_cache: dict[str, float | None] = {}
    for w in wallets:
        returns: list[float] = []
        acts = fetch_activity(w)
        for act in acts:
            cid = act.get("conditionId") or act.get("marketId") or act.get("market")
            if not cid:
                continue
            if cid not in market_cache:
                m = fetch_market(cid)
                if m and m.get("closed") and m.get("outcomePrices"):
                    # outcomePrices is usually a string "['1','0']" or similar
                    try:
                        outs = m["outcomePrices"]
                        if isinstance(outs, str):
                            outs = json.loads(outs.replace("'", '"'))
                        market_cache[cid] = float(outs[0])  # YES price
                    except Exception:
                        market_cache[cid] = None
                else:
                    market_cache[cid] = None
                time.sleep(throttle_sec)
            outcome = market_cache[cid]
            r = trade_return_pct(act, outcome)
            if r is not None:
                returns.append(r)
        out[w] = returns
        time.sleep(throttle_sec)
    return out


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Pull Polymarket wallet returns.")
    ap.add_argument("--wallets", nargs="+", help="Wallet addresses to query")
    ap.add_argument("--seed-file", help="Newline-separated wallet addresses")
    args = ap.parse_args()

    wallets = list(args.wallets or [])
    if args.seed_file:
        with open(args.seed_file) as f:
            wallets.extend(line.strip() for line in f if line.strip() and not line.startswith("#"))
    if not wallets:
        ap.error("Provide --wallets or --seed-file")

    data = fetch_wallets_returns(wallets)
    print(json.dumps({w: {"n_trades": len(r), "cum_return_pct": round(sum(r), 2)} for w, r in data.items()}, indent=2))
