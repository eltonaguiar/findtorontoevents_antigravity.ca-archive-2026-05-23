#!/usr/bin/env python3
"""Smart Picks Engine — hourly analyzer that selects the BEST active picks.

Scores each pick on direction/regime alignment, quality, freshness, upside,
and momentum, then saves curated top picks to data/smart_picks.json.
"""
from __future__ import annotations
import json, logging, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path

_DIR = Path(__file__).resolve().parent
_DATA = _DIR / "data"
logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
log = logging.getLogger("smart_picks")

# -- Binance 3+ mirror failover (per API failover rule) + CoinGecko/KuCoin/CryptoCompare
SPOT_URLS = ["https://api.binance.com", "https://api1.binance.com",
             "https://api2.binance.com", "https://api3.binance.com",
             "https://data-api.binance.vision", "https://api.binance.us"]
_HDR = {"User-Agent": "AlphaEngine/1.0"}
MEME_TOKENS = {"DOGE", "SHIB", "PEPE", "FLOKI", "BONK", "WIF", "MEME",
               "BRETT", "TURBO", "NEIRO", "BABYDOGE", "MYRO", "BOME", "MEW"}

def _http_json(url, timeout=8):
    try:
        req = urllib.request.Request(url, headers=_HDR)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except Exception:
        return None

def fetch_live_prices(symbols):
    """Fetch prices with full failover: Binance mirrors -> CoinGecko -> KuCoin -> CryptoCompare."""
    prices = {}
    for base in SPOT_URLS:
        data = _http_json(f"{base}/api/v3/ticker/price")
        if isinstance(data, list):
            lut = {d["symbol"]: float(d["price"]) for d in data}
            for s in symbols:
                if s in lut: prices[s] = lut[s]
            break
    missing = [s for s in symbols if s not in prices]
    for sym in list(missing):  # CoinGecko
        bc = sym.replace("USDT", "").replace("USD", "").lower()
        cg = _http_json(f"https://api.coingecko.com/api/v3/simple/price?ids={bc}&vs_currencies=usd")
        if isinstance(cg, dict) and bc in cg and cg[bc].get("usd"):
            prices[sym] = cg[bc]["usd"]; missing.remove(sym)
    for sym in list(missing):  # KuCoin
        kc = _http_json(f"https://api.kucoin.com/api/v1/market/orderbook/level1?symbol={sym.replace('USDT', '-USDT')}")
        if isinstance(kc, dict) and isinstance(kc.get("data"), dict) and kc["data"].get("price"):
            prices[sym] = float(kc["data"]["price"]); missing.remove(sym)
    for sym in list(missing):  # CryptoCompare
        bc = sym.replace("USDT", "").replace("USD", "")
        cc = _http_json(f"https://min-api.cryptocompare.com/data/price?fsym={bc}&tsyms=USD")
        if isinstance(cc, dict) and "USD" in cc:
            prices[sym] = cc["USD"]; missing.remove(sym)
    return prices

def _regime_for_symbol(symbol, regime_data):
    per = regime_data.get("per_symbol", {})
    base = symbol.replace("USDT", "").replace("USD", "")
    for key in [f"{base}-USD", f"{base}USD", base, symbol]:
        if key in per: return per[key].get("kimi_regime", "neutral")
    return regime_data.get("aggregate", {}).get("market_regime", "neutral")

def _parse_ts(ts_str):
    if not ts_str: return None
    try: return datetime.fromisoformat(ts_str)
    except Exception: pass
    try: return datetime.strptime(ts_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except Exception: return None

def score_pick(pick, live_price, regime_data, now):
    """Score a single pick 0-100. Returns dict or None if filtered."""
    sym, direction = pick.get("symbol", ""), pick.get("direction", "LONG").upper()
    entry, tp, sl = pick.get("entry_price", 0), pick.get("take_profit", 0), pick.get("stop_loss", 0)
    elite = pick.get("elite_score", 0) or 0
    if not live_price or not entry: return None

    open_ts = _parse_ts(pick.get("open_time") or pick.get("timestamp") or pick.get("entry_date", ""))
    try:
        if open_ts and open_ts.tzinfo is None:
            from datetime import timezone as _tz
            open_ts = open_ts.replace(tzinfo=_tz.utc)
        age_h = (now - open_ts).total_seconds() / 3600 if open_ts else 999
    except Exception:
        age_h = 999
    if age_h > 48: return None

    pnl_pct = ((live_price - entry) / entry * 100) if direction == "LONG" else ((entry - live_price) / entry * 100)

    if tp and entry:
        total = (tp - entry) if direction == "LONG" else (entry - tp)
        remain = (tp - live_price) if direction == "LONG" else (live_price - tp)
        tp_rem = (remain / total * 100) if total else 0
    else:
        tp_rem = 50
    if tp_rem < 10: return None

    sl_dist = abs(live_price - sl) / live_price * 100 if sl else 0
    risk = abs(live_price - sl) if sl else 0
    reward = abs(tp - live_price) if tp else 0
    rr = round(reward / risk, 2) if risk > 0 else 0
    regime = _regime_for_symbol(sym, regime_data)

    # --- SCORING ---
    score, reasons = 0, []
    # 1. Direction matches regime (40 pts)
    if (direction == "SHORT" and regime == "bear") or (direction == "LONG" and regime == "bull"):
        d = 40; reasons.append(f"Direction matches {regime.upper()} regime (+40)")
    elif regime == "neutral":
        d = 20; reasons.append(f"Neutral regime, either direction OK (+20)")
    else:
        d = 0; reasons.append(f"Direction opposes {regime.upper()} regime (+0)")
    score += d
    # 2. Elite score (20 pts)
    e = round(min(elite, 100) / 100 * 20); score += e
    reasons.append(f"Quality score {elite} (+{e})")
    # 3. Freshness (15 pts)
    f = 15 if age_h < 1 else 12 if age_h < 4 else 8 if age_h < 12 else 4 if age_h < 24 else 0
    score += f; reasons.append(f"Signal {age_h:.1f}h ago (+{f})")
    # 4. TP remaining (15 pts)
    t = 15 if tp_rem > 70 else 10 if tp_rem > 50 else 5 if tp_rem > 30 else 0
    score += t; reasons.append(f"{tp_rem:.0f}% upside to TP (+{t})")
    # 5. Currently winning (10 pts)
    w = 10 if pnl_pct > 0 else 5 if pnl_pct == 0 else 0
    score += w; reasons.append(f"Currently {pnl_pct:+.2f}% (+{w})")

    # Filters
    filt = None
    if sym.replace("USDT", "").replace("USD", "").upper() in MEME_TOKENS and direction == "LONG" and regime == "bear":
        filt = "meme_long_bear"
    if d == 0 and score < 70:
        filt = "wrong_direction"

    return {
        "symbol": sym, "direction": direction, "smart_score": score,
        "elite_score": elite, "entry": entry, "live": live_price,
        "tp": tp, "sl": sl, "pnl_pct": round(pnl_pct, 2),
        "tp_remaining_pct": round(tp_rem, 1), "age_hours": round(age_h, 1),
        "strategy": pick.get("strategy", ""),
        "explanation": f"{sym} {direction} -- Smart Score {score}/100\nWhy: {', '.join(reasons)}.",
        "risk_note": f"SL {sl_dist:.1f}% away. R:R = {rr}x." if sl else "No SL defined.",
        "regime": regime, "rr": rr, "_filter": filt,
    }

def run():
    now = datetime.now(timezone.utc)
    picks_path = _DATA / "active_picks.json"
    if not picks_path.exists():
        log.error("active_picks.json not found"); return {}
    picks = json.loads(picks_path.read_text(encoding="utf-8"))
    if not isinstance(picks, list): picks = []
    log.info("Loaded %d active picks", len(picks))

    regime_path = _DATA / "hmm_regime.json"
    regime_data = json.loads(regime_path.read_text(encoding="utf-8")) if regime_path.exists() else {}
    agg_regime = regime_data.get("aggregate", {}).get("market_regime", "unknown")

    fear_greed = 0
    for p in picks:
        fg = (p.get("enrichment") or {}).get("sentiment", {}).get("fear_greed_index")
        if fg: fear_greed = fg; break

    symbols = list({p.get("symbol", "") for p in picks if p.get("symbol")})
    log.info("Fetching live prices for %d symbols...", len(symbols))
    prices = fetch_live_prices(symbols)
    log.info("Got prices for %d/%d symbols", len(prices), len(symbols))

    scored, excluded = [], {"wrong_direction": 0, "too_stale": 0, "no_price": 0,
                            "near_tp": 0, "meme_long_bear": 0}
    for p in picks:
        if p.get("status", "").upper() != "OPEN": continue
        sym = p.get("symbol", "")
        lp = prices.get(sym)
        if not lp: excluded["no_price"] += 1; continue
        result = score_pick(p, lp, regime_data, now)
        if result is None:
            ts = _parse_ts(p.get("open_time") or p.get("timestamp") or p.get("entry_date", ""))
            try:
                if ts and ts.tzinfo is None:
                    from datetime import timezone as _tz2
                    ts = ts.replace(tzinfo=_tz2.utc)
                age = (now - ts).total_seconds() / 3600 if ts else 999
            except Exception:
                age = 999
            excluded["too_stale" if age > 48 else "near_tp"] += 1; continue
        filt = result.pop("_filter", None)
        if filt: excluded[filt] = excluded.get(filt, 0) + 1; continue
        scored.append(result)

    scored.sort(key=lambda x: x["smart_score"], reverse=True)
    top = scored[:10]
    btc_price = prices.get("BTCUSDT", prices.get("BTCUSD", 0))

    output = {
        "generated_at": now.isoformat(), "regime": agg_regime.upper(),
        "fear_greed": fear_greed, "btc_price": btc_price,
        "method": "Direction + Quality + Freshness + Upside + Momentum",
        "total_scored": len(scored), "picks": top, "excluded_reasons": excluded,
    }
    out_path = _DATA / "smart_picks.json"
    out_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    log.info("Saved %d smart picks to %s", len(top), out_path)
    return output

if __name__ == "__main__":
    result = run()
    if not result: print("No smart picks generated."); sys.exit(1)
    print(f"\n{'='*60}")
    print(f"SMART PICKS | Regime: {result['regime']} | F&G: {result['fear_greed']} | BTC: ${result['btc_price']:,.0f}")
    print(f"{'='*60}")
    for i, p in enumerate(result["picks"], 1):
        print(f"\n#{i}  {p['symbol']} {p['direction']}  --  Score {p['smart_score']}/100")
        print(f"     Entry: {p['entry']:.4g}  Live: {p['live']:.4g}  TP: {p['tp']:.4g}  SL: {p['sl']:.4g}")
        print(f"     PnL: {p['pnl_pct']:+.2f}% | TP left: {p['tp_remaining_pct']:.0f}% | Age: {p['age_hours']:.1f}h | {p['risk_note']}")
    print(f"\nExcluded: {result['excluded_reasons']}")
    print(f"Total scored: {result['total_scored']} | Showing top {len(result['picks'])}")
