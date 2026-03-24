#!/usr/bin/env python3
"""
Universe Expander — Gap Detection & Recommendation Engine
==========================================================
Identifies crypto pairs we SHOULD be trading but aren't currently.

Fetches top 200 USDT pairs by 24h volume from Binance (5-mirror failover),
compares against our active picks from alpha_engine + copy_trader_intel,
scores each gap, and outputs prioritised recommendations.

Output: alpha_engine/data/universe_expansion.json

API failover: data-api.binance.vision -> api.binance.com -> api1 -> api2 -> api3
(per project rules: always 3+ fallback chain)

Usage:
    python alpha_engine/universe_expander.py
    python -m alpha_engine.universe_expander
"""
from __future__ import annotations

import json
import logging
import os
import ssl
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# Windows UTF-8 fix
# ---------------------------------------------------------------------------
if sys.platform == "win32":
    os.environ.setdefault("PYTHONUTF8", "1")
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")
log = logging.getLogger("universe_expander")

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

ALPHA_PICKS = ROOT / "data" / "active_picks.json"
COPY_TRADER_PICKS = ROOT.parent / "copy_trader_intel" / "data" / "active_picks.json"
OUTPUT_FILE = DATA_DIR / "universe_expansion.json"

# ---------------------------------------------------------------------------
# Binance API mirrors — 5-mirror failover (project rules: always 3+)
# Prefer data-api.binance.vision first (unrestricted, works on GitHub Actions)
# ---------------------------------------------------------------------------
BINANCE_MIRRORS = [
    "https://data-api.binance.vision",
    "https://api.binance.com",
    "https://api1.binance.com",
    "https://api2.binance.com",
    "https://api3.binance.com",
]

# Stablecoins / wrapped tokens — these are never trading opportunities
EXCLUDED_TOKENS = {
    "USDCUSDT", "BUSDUSDT", "TUSDUSDT", "USDPUSDT", "DAIUSDT",
    "FDUSDUSDT", "EURUSDT", "GBPUSDT", "PAXUSDT", "USTCUSDT",
    "WBTCUSDT", "WBETHUSDT", "STETHUSDT", "CBETHUSDT", "RETHUSDT",
    "BETHUSDT",
}

# ---------------------------------------------------------------------------
# HTTP helper with failover
# ---------------------------------------------------------------------------

def _ssl_ctx() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def _fetch_json(path: str, mirrors: list[str] | None = None, timeout: int = 15) -> dict | list | None:
    """Fetch JSON from Binance with 5-mirror failover."""
    bases = mirrors or BINANCE_MIRRORS
    last_err: Exception | None = None
    for base in bases:
        url = f"{base}{path}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "UniverseExpander/1.0"})
            with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx()) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw)
        except Exception as exc:
            last_err = exc
            log.debug("Mirror %s failed for %s: %s", base, path, exc)
            continue
    log.warning("All mirrors failed for %s: %s", path, last_err)
    return None


# ---------------------------------------------------------------------------
# 1. Fetch top 200 USDT pairs by 24h volume
# ---------------------------------------------------------------------------

def fetch_top_usdt_pairs(limit: int = 200) -> list[dict]:
    """
    Fetch 24h ticker data for all USDT pairs, return top `limit` by quoteVolume.
    Each entry: {symbol, volume_usd, price_change_pct, last_price, rank}
    """
    log.info("Fetching 24h ticker data from Binance (5-mirror failover)...")
    data = _fetch_json("/api/v3/ticker/24hr")
    if not data:
        log.error("Could not fetch 24h ticker data from any mirror")
        return []

    # Filter to USDT pairs only, exclude stablecoins/wrapped
    usdt_pairs = []
    for t in data:
        sym = t.get("symbol", "")
        if not sym.endswith("USDT"):
            continue
        if sym in EXCLUDED_TOKENS:
            continue
        try:
            vol = float(t.get("quoteVolume", 0))
            pct = float(t.get("priceChangePercent", 0))
            price = float(t.get("lastPrice", 0))
        except (ValueError, TypeError):
            continue
        if vol < 100_000:  # skip dust pairs
            continue
        usdt_pairs.append({
            "symbol": sym,
            "volume_usd": vol,
            "price_change_pct": pct,
            "last_price": price,
        })

    # Sort by volume descending
    usdt_pairs.sort(key=lambda x: x["volume_usd"], reverse=True)

    # Assign ranks
    for i, p in enumerate(usdt_pairs):
        p["rank"] = i + 1

    top = usdt_pairs[:limit]
    log.info("Found %d USDT pairs, top %d selected (min vol: $%.0f)",
             len(usdt_pairs), len(top),
             top[-1]["volume_usd"] if top else 0)
    return top


# ---------------------------------------------------------------------------
# 2. Fetch top gainers (>5% in 24h)
# ---------------------------------------------------------------------------

def extract_gainers(all_pairs: list[dict], min_gain: float = 5.0) -> list[dict]:
    """Extract pairs with >min_gain% price increase in 24h."""
    gainers = [p for p in all_pairs if p["price_change_pct"] > min_gain]
    gainers.sort(key=lambda x: x["price_change_pct"], reverse=True)
    log.info("Found %d gainers above +%.1f%%", len(gainers), min_gain)
    return gainers


# ---------------------------------------------------------------------------
# 3. Load our current universe
# ---------------------------------------------------------------------------

def load_current_symbols() -> tuple[set[str], dict[str, int]]:
    """
    Load symbols from alpha_engine and copy_trader_intel active picks.
    Returns (unique_symbols_set, copy_trader_symbol_counts).
    """
    symbols: set[str] = set()
    ct_counts: dict[str, int] = {}  # symbol -> number of copy traders holding it

    # Alpha engine picks
    if ALPHA_PICKS.exists():
        try:
            with open(ALPHA_PICKS, "r", encoding="utf-8") as f:
                alpha_data = json.load(f)
            if isinstance(alpha_data, list):
                for pick in alpha_data:
                    sym = pick.get("symbol", "")
                    if sym:
                        symbols.add(sym)
            log.info("Alpha engine: %d active picks, %d unique symbols",
                     len(alpha_data) if isinstance(alpha_data, list) else 0,
                     len(symbols))
        except Exception as exc:
            log.warning("Could not load alpha picks: %s", exc)
    else:
        log.warning("Alpha picks file not found: %s", ALPHA_PICKS)

    # Copy trader intel picks
    if COPY_TRADER_PICKS.exists():
        try:
            with open(COPY_TRADER_PICKS, "r", encoding="utf-8") as f:
                ct_data = json.load(f)
            if isinstance(ct_data, list):
                for pick in ct_data:
                    sym = pick.get("symbol", "")
                    if sym:
                        symbols.add(sym)
                        ct_counts[sym] = ct_counts.get(sym, 0) + 1
            log.info("Copy trader intel: %d active picks, %d unique symbols",
                     len(ct_data) if isinstance(ct_data, list) else 0,
                     len(ct_counts))
        except Exception as exc:
            log.warning("Could not load copy trader picks: %s", exc)
    else:
        log.warning("Copy trader picks file not found: %s", COPY_TRADER_PICKS)

    log.info("Total current universe: %d unique symbols", len(symbols))
    return symbols, ct_counts


# ---------------------------------------------------------------------------
# 4. Identify gaps
# ---------------------------------------------------------------------------

def identify_gaps(
    top_pairs: list[dict],
    gainers: list[dict],
    our_symbols: set[str],
    ct_counts: dict[str, int],
) -> list[dict]:
    """
    Find symbols in top pairs / gainers that we DON'T cover.
    Returns list of gap entries with metadata.
    """
    # Build lookup for top pairs
    pair_map: dict[str, dict] = {}
    for p in top_pairs:
        pair_map[p["symbol"]] = p

    # Also include gainers not in top pairs
    for g in gainers:
        if g["symbol"] not in pair_map:
            pair_map[g["symbol"]] = g

    gaps: list[dict] = []
    for sym, info in pair_map.items():
        if sym in our_symbols:
            continue  # We already cover this one
        if sym in EXCLUDED_TOKENS:
            continue

        gaps.append({
            "symbol": sym,
            "volume_usd": info.get("volume_usd", 0),
            "volume_rank": info.get("rank", 999),
            "price_change_pct": info.get("price_change_pct", 0),
            "last_price": info.get("last_price", 0),
            "copy_trader_count": ct_counts.get(sym, 0),
            "in_top_200": info.get("rank", 999) <= 200,
            "is_gainer_10pct": info.get("price_change_pct", 0) > 10,
            "is_gainer_5pct": info.get("price_change_pct", 0) > 5,
        })

    log.info("Identified %d gap symbols not in our universe", len(gaps))
    return gaps


# ---------------------------------------------------------------------------
# 5. Score each gap (0-100)
# ---------------------------------------------------------------------------

def score_gaps(gaps: list[dict]) -> list[dict]:
    """
    Score each gap symbol 0-100 based on:
    - Volume rank: top 50 = +30, top 100 = +20, top 200 = +10
    - Recent gain: >10% = +25, >5% = +15, >2% = +5
    - Copy trader coverage: 3+ traders = +25, 1-2 = +15
    - Stablecoin/wrapped penalty: -100
    """
    for g in gaps:
        score = 0

        # Volume rank component
        rank = g.get("volume_rank", 999)
        if rank <= 50:
            score += 30
        elif rank <= 100:
            score += 20
        elif rank <= 200:
            score += 10

        # Recent gain component
        pct = g.get("price_change_pct", 0)
        if pct > 10:
            score += 25
        elif pct > 5:
            score += 15
        elif pct > 2:
            score += 5

        # Copy trader coverage component
        ct = g.get("copy_trader_count", 0)
        if ct >= 3:
            score += 25
        elif ct >= 1:
            score += 15

        # Stablecoin / wrapped token penalty (safety net)
        sym = g.get("symbol", "")
        if sym in EXCLUDED_TOKENS:
            score = -100

        # Bonus: if it's a big gainer AND high volume, extra points
        if pct > 10 and rank <= 100:
            score += 10
        if pct > 20 and rank <= 50:
            score += 10

        g["score"] = max(0, min(100, score))

        # Build human-readable reasons
        reasons = []
        if rank <= 50:
            reasons.append(f"Top 50 by volume (rank #{rank})")
        elif rank <= 100:
            reasons.append(f"Top 100 by volume (rank #{rank})")
        elif rank <= 200:
            reasons.append(f"Top 200 by volume (rank #{rank})")
        if pct > 10:
            reasons.append(f"Major gainer +{pct:.1f}% today")
        elif pct > 5:
            reasons.append(f"Strong gainer +{pct:.1f}% today")
        elif pct > 2:
            reasons.append(f"Moderate gainer +{pct:.1f}% today")
        if ct >= 3:
            reasons.append(f"{ct} copy traders hold this")
        elif ct >= 1:
            reasons.append(f"{ct} copy trader(s) hold this")
        g["reasons"] = reasons

    # Sort by score descending, then volume descending
    gaps.sort(key=lambda x: (-x["score"], -x["volume_usd"]))
    return gaps


# ---------------------------------------------------------------------------
# 6. Generate recommendations
# ---------------------------------------------------------------------------

def categorize(scored_gaps: list[dict]) -> dict:
    """
    Split into TOP_PRIORITY (>=70), WATCHLIST (40-69), SKIP (<40).
    """
    top_priority = []
    watchlist = []
    skip = []

    for g in scored_gaps:
        entry = {
            "symbol": g["symbol"],
            "score": g["score"],
            "volume_rank": g["volume_rank"],
            "volume_usd_24h": round(g["volume_usd"], 2),
            "price_change_pct_24h": round(g["price_change_pct"], 2),
            "last_price": g["last_price"],
            "copy_trader_count": g["copy_trader_count"],
            "reasons": g["reasons"],
        }
        if g["score"] >= 70:
            entry["recommendation"] = "TOP_PRIORITY"
            top_priority.append(entry)
        elif g["score"] >= 40:
            entry["recommendation"] = "WATCHLIST"
            watchlist.append(entry)
        else:
            entry["recommendation"] = "SKIP"
            skip.append(entry)

    return {
        "top_priority": top_priority,
        "watchlist": watchlist,
        "skip": skip,
    }


# ---------------------------------------------------------------------------
# 7. Coverage stats
# ---------------------------------------------------------------------------

def compute_coverage(top_pairs: list[dict], our_symbols: set[str]) -> dict:
    """What % of top N volume pairs do we cover?"""
    stats = {}
    for n in [50, 100, 200]:
        subset = [p["symbol"] for p in top_pairs[:n]]
        covered = sum(1 for s in subset if s in our_symbols)
        stats[f"top_{n}"] = {
            "total": len(subset),
            "covered": covered,
            "missing": len(subset) - covered,
            "coverage_pct": round(100 * covered / max(len(subset), 1), 1),
        }
    return stats


# ---------------------------------------------------------------------------
# Main run() function
# ---------------------------------------------------------------------------

def run() -> dict:
    """Execute the full universe expansion pipeline."""
    log.info("=" * 60)
    log.info("Universe Expander — Gap Detection & Recommendations")
    log.info("=" * 60)

    # Step 1: Fetch top 200 USDT pairs by volume
    top_pairs = fetch_top_usdt_pairs(limit=200)
    if not top_pairs:
        log.error("No market data available — aborting")
        return {"error": "No market data available from any Binance mirror"}

    # Step 2: Extract gainers (>5%)
    # Use a broader set — fetch ALL pairs for gainer detection (not just top 200)
    all_data = _fetch_json("/api/v3/ticker/24hr")
    all_usdt = []
    if all_data:
        for t in all_data:
            sym = t.get("symbol", "")
            if not sym.endswith("USDT") or sym in EXCLUDED_TOKENS:
                continue
            try:
                vol = float(t.get("quoteVolume", 0))
                pct = float(t.get("priceChangePercent", 0))
                price = float(t.get("lastPrice", 0))
            except (ValueError, TypeError):
                continue
            if vol < 500_000:  # reasonable minimum for gainers
                continue
            all_usdt.append({
                "symbol": sym,
                "volume_usd": vol,
                "price_change_pct": pct,
                "last_price": price,
                "rank": 999,
            })
        # Assign ranks from top_pairs
        rank_map = {p["symbol"]: p["rank"] for p in top_pairs}
        for p in all_usdt:
            p["rank"] = rank_map.get(p["symbol"], 999)

    gainers_5pct = extract_gainers(all_usdt, min_gain=5.0)
    gainers_10pct = [g for g in gainers_5pct if g["price_change_pct"] > 10.0]

    # Step 3: Load our current universe
    our_symbols, ct_counts = load_current_symbols()

    # Step 4: Identify gaps
    gaps = identify_gaps(top_pairs, gainers_5pct, our_symbols, ct_counts)

    # Step 5: Score gaps
    scored = score_gaps(gaps)

    # Step 6: Categorize recommendations
    categories = categorize(scored)

    # Step 7: Coverage stats
    coverage = compute_coverage(top_pairs, our_symbols)

    # Missed gainers — gainers >10% we didn't have picks for
    missed_gainers = []
    for g in gainers_10pct:
        if g["symbol"] not in our_symbols:
            missed_gainers.append({
                "symbol": g["symbol"],
                "price_change_pct_24h": round(g["price_change_pct"], 2),
                "volume_usd_24h": round(g["volume_usd"], 2),
                "volume_rank": g.get("rank", 999),
            })

    # Build output
    output = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "our_universe_size": len(our_symbols),
        "market_pairs_scanned": len(all_usdt) if all_usdt else len(top_pairs),
        "total_gaps_found": len(scored),
        "additions": categories["top_priority"],
        "watchlist": categories["watchlist"],
        "skip_count": len(categories["skip"]),
        "missed_gainers": missed_gainers,
        "coverage_stats": coverage,
        "summary": {
            "top_priority_count": len(categories["top_priority"]),
            "watchlist_count": len(categories["watchlist"]),
            "skip_count": len(categories["skip"]),
            "missed_gainer_count": len(missed_gainers),
            "top_50_coverage_pct": coverage.get("top_50", {}).get("coverage_pct", 0),
            "top_100_coverage_pct": coverage.get("top_100", {}).get("coverage_pct", 0),
        },
    }

    # Write output
    try:
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            json.dump(output, f, indent=2, ensure_ascii=False)
        log.info("Output written to %s", OUTPUT_FILE)
    except Exception as exc:
        log.error("Failed to write output: %s", exc)

    # Summary log
    log.info("-" * 60)
    log.info("RESULTS SUMMARY:")
    log.info("  Our universe: %d symbols", len(our_symbols))
    log.info("  Gaps found: %d", len(scored))
    log.info("  TOP PRIORITY (score >= 70): %d", len(categories["top_priority"]))
    log.info("  WATCHLIST (score 40-69): %d", len(categories["watchlist"]))
    log.info("  SKIP (score < 40): %d", len(categories["skip"]))
    log.info("  Missed >10%% gainers: %d", len(missed_gainers))
    log.info("  Coverage: top 50 = %.1f%%, top 100 = %.1f%%",
             coverage.get("top_50", {}).get("coverage_pct", 0),
             coverage.get("top_100", {}).get("coverage_pct", 0))
    if categories["top_priority"]:
        log.info("  Top 5 priority adds:")
        for p in categories["top_priority"][:5]:
            log.info("    %s (score=%d, rank=#%d, +%.1f%%) — %s",
                     p["symbol"], p["score"], p["volume_rank"],
                     p["price_change_pct_24h"], "; ".join(p["reasons"]))
    log.info("-" * 60)

    return output


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    run()
