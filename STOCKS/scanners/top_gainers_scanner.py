#!/usr/bin/env python3
"""
Top Gainers / Spike Detector (SIDU-style penny runner scanner)

Catches low-float, high-volume penny stocks BEFORE the spike tops out.
Runs every 30 min during US market hours via GitHub Actions.

Usage:
    python top_gainers_scanner.py            # Full run, writes picks to JSON
    python top_gainers_scanner.py --dry-run  # Print picks, no file writes
    python top_gainers_scanner.py --force    # Run outside market hours (testing)
"""

import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from zoneinfo import ZoneInfo  # Python 3.9+
    _TZ_ET = ZoneInfo("America/New_York")
except ImportError:
    _TZ_ET = None  # fallback: use fixed offset below

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).parent
DATA_DIR = SCRIPT_DIR / "data"
PICKS_FILE = DATA_DIR / "top_gainers_picks.json"
FORWARD_PICKS_FILE = SCRIPT_DIR.parent / "competition" / "forward_picks.json"

# ---------------------------------------------------------------------------
# Market hours helpers  (America/New_York handles EST/EDT automatically)
# ---------------------------------------------------------------------------

def _now_et() -> datetime:
    if _TZ_ET is not None:
        return datetime.now(_TZ_ET)
    # Fallback: approximate EDT offset (-4). During EST (Nov-Mar) this is off by 1h
    # but the market-hours check still works conservatively.
    return datetime.now(timezone(timedelta(hours=-4)))


def market_is_open() -> bool:
    """Return True if US market is currently open (approx 9:30-16:00 ET, Mon-Fri)."""
    now = _now_et()
    if now.weekday() >= 5:  # Saturday=5, Sunday=6
        return False
    market_open = now.replace(hour=9, minute=30, second=0, microsecond=0)
    market_close = now.replace(hour=16, minute=0, second=0, microsecond=0)
    return market_open <= now <= market_close


# ---------------------------------------------------------------------------
# Scoring constants
# ---------------------------------------------------------------------------
MIN_SCORE_FOR_PICK = 60
TP_PCT = 0.40   # +40% take profit
SL_PCT = 0.15   # -15% stop loss (wider for penny runners)

# Penny runner profile — pre-filter before scoring
RUNNER_PROFILE = {
    "max_price": 20.0,   # Under $20 (penny/micro-cap)
    "min_price": 0.10,   # Above $0.10 (avoid sub-penny)
    "min_vol_surge": 2.0,  # At least 200% of avg volume
    "min_day_gain": 0.05,  # At least 5% up on the day
}


# ---------------------------------------------------------------------------
# Seed watchlist — 120+ tickers focused on known runner sectors
# (biotech, mining, cannabis, EV, meme stocks, micro-caps)
# ---------------------------------------------------------------------------
_SEED_WATCHLIST = [
    # Historical runners / frequently active micro-caps
    "SIDU", "CTRM", "INDO", "IMPP", "PROG", "MULN", "BBIG", "ATER",
    "SPRT", "ESSC", "IRNT", "OPAD", "GFAI", "TTOO", "MRIN", "TNXP",
    "RLMD", "EXPR", "GME", "AMC", "KOSS", "NAKD", "AGTC", "NKLA",
    "FFIE", "MMAT", "PHUN", "GREE", "EBON", "ANY", "IDEX", "OBSV",
    "CLOV", "WISH", "WKHS", "RIDE", "SKLZ", "SPCE", "SENS", "OCGN",
    "SHIP", "SEEL", "HOFV", "ZEST", "ABIO", "CRIS", "DBVT", "GTHX",
    "NLST", "PALI", "RELI", "SURF", "TPVG", "VERB", "WKSP", "XSPA",
    "ZOM", "BNGO", "CIDM", "CLPS", "DGLY", "ENSG", "EYES", "FCEL",
    "GNUS", "HYLN", "INPX", "JAGX", "KBNT", "LODE", "MGNI", "NNDM",
    "OPK", "PRTS", "QFIN", "RSSS", "SNDL", "TORC", "UVXY", "VVPR",
    # Added: known meme / short-squeeze candidates
    "OUST", "ILUS", "HLBZ", "CLOV", "MMAT",
    # Added: EV / cannabis / micro-cap runners
    "MULN", "FFIE", "IDEX",
    # Added: frequently halted biotech/micro-caps
    "ABOS", "ADTX", "ADXN", "AEYE", "AGLE", "AIOT",
    # Added: additional runner candidates
    "AYRO", "BFRI", "BFRL", "BNXG", "BRQS", "CENN", "CIAN", "CLEU",
    "DPRO", "DRTS", "ECOR", "EFTR", "EVOK", "FATH", "FMST", "GGAL",
    "GHRS", "GNLN", "GOVX", "GTBP", "HPNN", "HZAC", "ILUS", "IMVT",
    "JFIN", "JUPW", "KALA", "KPLT", "LFLY", "LIDR", "LPCN", "MANU",
    "MNMD", "MOXC", "NEPT", "NFYS", "NRGV", "OPEN", "OPTT", "PNTM",
    "PSTV", "RCAT", "RKLY", "RSLS", "SGTX", "SIGA", "SINT", "SNAX",
    "SOBR", "STEP", "STIX", "SXTC", "THCA", "TIRX", "TLGA", "TMCI",
    "TNON", "TPST", "TRKA", "TTNP", "TURN", "TYRA", "UAVS", "VCNX",
    "VNET", "VNRX", "VRME", "VVOS", "WISA", "XBIO", "XELA", "YGMZ",
]


# ---------------------------------------------------------------------------
# Data fetching — yfinance primary, Finviz HTML fallback
# ---------------------------------------------------------------------------

def _fetch_yfinance_gainers() -> list[str]:
    """
    Pull the seed watchlist via yfinance and return tickers up ≥5% today.
    Handles partial failures and DNS errors gracefully.
    """
    import yfinance as yf

    seed = list(dict.fromkeys(_SEED_WATCHLIST))  # deduplicate, preserve order

    extra = os.environ.get("GAINER_WATCHLIST", "")
    if extra:
        for t in extra.split(","):
            t = t.strip().upper()
            if t and t not in seed:
                seed.append(t)

    log.info(f"Checking {len(seed)} seed tickers via yfinance …")
    gainers: list[str] = []

    try:
        data = yf.download(
            seed,
            period="2d",
            interval="1d",
            auto_adjust=True,
            progress=False,
            threads=True,
        )
        if data.empty:
            log.info("yfinance returned empty data")
            return gainers

        # Multi-ticker download returns MultiIndex columns; handle both shapes
        if isinstance(data.columns, pd.MultiIndex):
            closes = data["Close"] if "Close" in data.columns.get_level_values(0) else None
        else:
            closes = data[["Close"]] if "Close" in data.columns else None

        if closes is None or closes.empty:
            return gainers

        if isinstance(closes, pd.Series):
            closes = closes.to_frame()

        if len(closes) < 2:
            log.info("Not enough history rows for day-over-day comparison")
            return gainers

        prev_close = closes.iloc[-2]
        today_close = closes.iloc[-1]
        pct_change = ((today_close - prev_close) / prev_close * 100).dropna()
        gainers = [str(t) for t in pct_change[pct_change >= 5].index]
        log.info(f"yfinance: {len(gainers)} tickers up ≥5% today from seed list")
    except Exception as exc:
        log.warning(f"yfinance batch download failed: {exc}")

    return gainers


def _fetch_finviz_gainers() -> list[str]:
    """Scrape Finviz top gainers page — fallback only."""
    import requests
    from bs4 import BeautifulSoup

    url = "https://finviz.com/screener.ashx?v=111&s=ta_topgainers&f=cap_microunder"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
    }
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        tickers: list[str] = []
        for a in soup.select("a.screener-link-primary"):
            t = a.get_text(strip=True)
            if t and t.isalpha() and len(t) <= 5:
                tickers.append(t.upper())
        log.info(f"Finviz: found {len(tickers)} top-gainer tickers")
        return tickers[:50]  # cap to avoid hammering yfinance
    except Exception as exc:
        log.warning(f"Finviz scrape failed: {exc}")
        return []


def get_gainer_candidates() -> list[str]:
    """Return de-duped list of candidate ticker symbols."""
    tickers = _fetch_yfinance_gainers()
    if not tickers:
        log.info("yfinance seed gave 0 results, trying Finviz fallback …")
        tickers = _fetch_finviz_gainers()
    if not tickers:
        log.warning("All sources returned 0 gainers.")
    seen: set[str] = set()
    unique = []
    for t in tickers:
        if t not in seen:
            seen.add(t)
            unique.append(t)
    return unique


# ---------------------------------------------------------------------------
# Per-ticker enrichment via yfinance
# ---------------------------------------------------------------------------

def _safe_float(val, default: float = 0.0) -> float:
    try:
        if val is None:
            return default
        f = float(val)
        return default if np.isnan(f) or np.isinf(f) else f
    except Exception:
        return default


def enrich_ticker(symbol: str) -> dict | None:
    """Download detailed data for a single ticker. Returns None on error."""
    import yfinance as yf

    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info or {}

        # Current price / day stats
        current_price = _safe_float(
            info.get("currentPrice") or info.get("regularMarketPrice") or info.get("ask")
        )
        if current_price <= 0:
            return None

        prev_close = _safe_float(info.get("previousClose") or info.get("regularMarketPreviousClose"))
        open_price = _safe_float(info.get("open") or info.get("regularMarketOpen"))
        day_high = _safe_float(info.get("dayHigh") or info.get("regularMarketDayHigh"))
        day_low = _safe_float(info.get("dayLow") or info.get("regularMarketDayLow"))
        volume_today = _safe_float(info.get("volume") or info.get("regularMarketVolume"))
        avg_volume = _safe_float(info.get("averageVolume") or info.get("averageDailyVolume10Day"))
        float_shares = _safe_float(info.get("floatShares"))
        market_cap = _safe_float(info.get("marketCap"))

        # Derived metrics
        day_change_pct = ((current_price - prev_close) / prev_close * 100) if prev_close > 0 else 0.0
        vol_ratio = (volume_today / avg_volume) if avg_volume > 0 else 0.0
        price_vs_open = ((current_price - open_price) / open_price * 100) if open_price > 0 else 0.0
        gap_pct = ((open_price - prev_close) / prev_close * 100) if prev_close > 0 else 0.0

        # Pre-market gap (same as gap_pct but named for clarity)
        premarket_gap_pct = gap_pct

        # Intraday range as fraction of open
        intraday_range_pct = ((day_high - day_low) / open_price * 100) if open_price > 0 else 0.0

        # News freshness: check most recent news headline date
        news_age_days = _get_news_age(ticker)

        return {
            "symbol": symbol,
            "current_price": current_price,
            "prev_close": prev_close,
            "open_price": open_price,
            "day_high": day_high,
            "day_low": day_low,
            "volume_today": volume_today,
            "avg_volume": avg_volume,
            "float_shares": float_shares,
            "market_cap": market_cap,
            "day_change_pct": day_change_pct,
            "vol_ratio": vol_ratio,
            "price_vs_open": price_vs_open,
            "gap_pct": gap_pct,
            "premarket_gap_pct": premarket_gap_pct,
            "intraday_range_pct": intraday_range_pct,
            "news_age_days": news_age_days,
        }
    except Exception as exc:
        log.debug(f"{symbol}: enrich failed — {exc}")
        return None


def _get_news_age(ticker) -> float:
    """Return days since most recent news item (0 = today). Returns 99 on error."""
    try:
        news = ticker.news or []
        if not news:
            return 99.0
        # news items have 'providerPublishTime' as Unix timestamp
        timestamps = [n.get("providerPublishTime", 0) for n in news if n.get("providerPublishTime")]
        if not timestamps:
            return 99.0
        latest = max(timestamps)
        age_sec = time.time() - latest
        return max(0.0, age_sec / 86400)
    except Exception:
        return 99.0


# ---------------------------------------------------------------------------
# Scoring engine
# ---------------------------------------------------------------------------

def score_ticker(data: dict) -> tuple[int, dict]:
    """
    Score a ticker on SIDU-style spike criteria.
    Returns (total_score, breakdown_dict).

    Base scores (max ~100):
      vol_surge          0-25 pts
      price_momentum     0-25 pts
      float_quality      0-20 pts
      gap_continuation   0-15 pts
      catalyst_freshness 0-15 pts

    Bonus signals (can push score above 100):
      premarket_gap      +10 or +15 pts
      halt_resume_proxy  +10 pts
    """
    breakdown: dict[str, int] = {}

    # 1. Volume surge (0-25 pts)
    vr = data["vol_ratio"]
    if vr >= 5.0:
        vs = 25
    elif vr >= 2.0:
        vs = 15
    elif vr >= 1.0:
        vs = 8
    else:
        vs = 0
    breakdown["vol_surge"] = vs

    # 2. Price momentum — day change % (0-25 pts)
    dc = data["day_change_pct"]
    if dc >= 50:
        pm = 25
    elif dc >= 20:
        pm = 15
    elif dc >= 10:
        pm = 8
    elif dc >= 5:
        pm = 3
    else:
        pm = 0
    breakdown["price_momentum"] = pm

    # 3. Float quality (0-20 pts)
    fl = data["float_shares"]
    if 0 < fl < 1_000_000:
        fq = 20
    elif fl < 5_000_000:
        fq = 15
    elif fl < 10_000_000:
        fq = 10
    elif fl < 50_000_000:
        fq = 5
    else:
        fq = 0  # also 0 if unknown (fl==0)
    breakdown["float_quality"] = fq

    # 4. Gap continuation — price vs open (0-15 pts)
    pvo = data["price_vs_open"]
    if pvo >= 0:
        gc = 15
    elif pvo >= -5:
        gc = 5
    else:
        gc = 0
    breakdown["gap_continuation"] = gc

    # 5. Catalyst freshness — news age (0-15 pts)
    na = data["news_age_days"]
    if na < 1:
        cf = 15
    elif na < 2:
        cf = 8
    else:
        cf = 0
    breakdown["catalyst_freshness"] = cf

    # --- Bonus signals ---

    # 6. Pre-market gap detection
    gap = data["premarket_gap_pct"]
    if gap > 50:
        breakdown["premarket_gap_bonus"] = 15   # massive gap = halt candidate
    elif gap > 20:
        breakdown["premarket_gap_bonus"] = 10   # strong pre-market catalyst
    else:
        breakdown["premarket_gap_bonus"] = 0

    # 7. Halt/resume detection proxy:
    #    intraday range > 30% of open AND volume > 300% avg ⟹ likely halted+resumed
    ir = data["intraday_range_pct"]
    if ir > 30 and vr > 3.0:
        breakdown["halt_resume_proxy"] = 10
    else:
        breakdown["halt_resume_proxy"] = 0

    total = sum(breakdown.values())
    return total, breakdown


# ---------------------------------------------------------------------------
# Pick builder
# ---------------------------------------------------------------------------

def build_pick(data: dict, score: int, breakdown: dict) -> dict:
    entry = data["current_price"]
    tp_price = round(entry * (1 + TP_PCT), 4)
    sl_price = round(entry * (1 - SL_PCT), 4)
    risk_reward = round(TP_PCT / SL_PCT, 2)
    # score normalised to 0-1 for confidence field (may exceed 1.0 with bonuses)
    confidence = round(min(score / 100, 1.0), 4)

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    now_et_str = _now_et().strftime("%Y-%m-%d %H:%M:%S %Z") if _TZ_ET else (
        datetime.now(timezone(timedelta(hours=-4))).strftime("%Y-%m-%d %H:%M:%S EDT")
    )
    expiry = (datetime.now(timezone.utc) + timedelta(days=2)).strftime("%Y-%m-%d")

    float_shares = data["float_shares"]
    float_str = f"{float_shares / 1_000_000:.1f}M" if float_shares > 0 else "unknown"
    vol_surge_str = f"{data['vol_ratio'] * 100:.0f}%" if data["vol_ratio"] > 0 else "n/a"
    day_gain_str = f"{data['day_change_pct']:.1f}%"

    reasons: dict = {
        "vol_surge": vol_surge_str,
        "float": float_str,
        "day_gain": day_gain_str,
        "gap_pct": f"{data['gap_pct']:.1f}%",
        "price_vs_open": f"{data['price_vs_open']:.1f}%",
    }

    # Short squeeze fuel flag — low float = elevated squeeze potential
    if 0 < float_shares < 10_000_000:
        reasons["squeeze_potential"] = "HIGH — float < 10M shares"

    if data["intraday_range_pct"] > 30 and data["vol_ratio"] > 3.0:
        reasons["halt_resume"] = f"Likely halted+resumed (range {data['intraday_range_pct']:.0f}%)"

    if data["premarket_gap_pct"] > 20:
        reasons["premarket_gap"] = f"{data['premarket_gap_pct']:.1f}% gap at open"

    pick_id = f"top_gainers_momentum_penny_stocks_{data['symbol']}_{today}"

    return {
        # Schema aligned with forward_picks.json
        "id": pick_id,
        "algorithm": "Top Gainers Momentum",
        "algo_type": "Momentum",
        "asset_class": "penny_stocks",
        "asset_label": "Penny / Micro-Cap Stocks",
        "ticker": data["symbol"],
        "action": "BUY",
        "entry_price": round(entry, 4),
        "tp_price": tp_price,
        "sl_price": sl_price,
        "tp_pct": round(TP_PCT * 100, 1),
        "sl_pct": round(SL_PCT * 100, 1),
        "score": confidence,
        "score_raw": score,
        "score_breakdown": breakdown,
        "reasons": reasons,
        "generated_at": now_et_str,
        "generated_date": today,
        "expiry_date": expiry,
        "hold_days_max": 2,
        "status": "OPEN",
        "risk_reward": risk_reward,
        # Extra context preserved for resolution tracking
        "prev_close": data["prev_close"],
        "market_cap": data["market_cap"],
        "float_shares": float_shares,
        "day_change_pct": round(data["day_change_pct"], 2),
        "vol_ratio": round(data["vol_ratio"], 2),
    }


# ---------------------------------------------------------------------------
# Forward picks integration
# ---------------------------------------------------------------------------

def _load_forward_picks() -> dict:
    try:
        with open(FORWARD_PICKS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"picks": []}


def _save_forward_picks(payload: dict) -> None:
    with open(FORWARD_PICKS_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def append_to_forward_picks(picks: list[dict]) -> int:
    """Append new picks to forward_picks.json; skip duplicates by id. Returns count added."""
    payload = _load_forward_picks()
    existing_ids: set[str] = {p.get("id", "") for p in payload.get("picks", [])}
    added = 0
    for pick in picks:
        pick_id = pick.get("id", "")
        if pick_id and pick_id not in existing_ids:
            payload["picks"].append(pick)
            existing_ids.add(pick_id)
            added += 1
    if added:
        _save_forward_picks(payload)
    return added


# ---------------------------------------------------------------------------
# Main scan logic
# ---------------------------------------------------------------------------

def _write_picks_file(picks: list[dict]) -> None:
    """Write picks to PICKS_FILE (always, even when empty)."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    scan_output = {
        "scan_time": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "picks_count": len(picks),
        "picks": picks,
    }
    with open(PICKS_FILE, "w", encoding="utf-8") as f:
        json.dump(scan_output, f, indent=2)
    log.info(f"Saved {len(picks)} picks → {PICKS_FILE}")


def run_scan(dry_run: bool = False) -> list[dict]:
    """
    Run a full top-gainers scan.
    Returns list of picks that scored above threshold.
    """
    candidates = get_gainer_candidates()
    if not candidates:
        log.warning("No gainer candidates found — nothing to score.")
        if not dry_run:
            _write_picks_file([])
        return []

    log.info(f"Enriching {len(candidates)} candidates …")
    picks: list[dict] = []

    for symbol in candidates:
        data = enrich_ticker(symbol)
        if data is None:
            continue

        price = data["current_price"]
        vol_ratio = data["vol_ratio"]
        day_gain = data["day_change_pct"] / 100  # as fraction

        # Runner profile pre-filter
        if price > RUNNER_PROFILE["max_price"]:
            log.debug(f"{symbol}: price ${price:.2f} > ${RUNNER_PROFILE['max_price']}, skipping")
            continue
        if price < RUNNER_PROFILE["min_price"]:
            log.debug(f"{symbol}: price ${price:.4f} < ${RUNNER_PROFILE['min_price']}, skipping")
            continue
        if vol_ratio < RUNNER_PROFILE["min_vol_surge"]:
            log.debug(f"{symbol}: vol_ratio {vol_ratio:.1f}x < {RUNNER_PROFILE['min_vol_surge']}x, skipping")
            continue
        if day_gain < RUNNER_PROFILE["min_day_gain"]:
            log.debug(f"{symbol}: day_gain {day_gain*100:.1f}% < {RUNNER_PROFILE['min_day_gain']*100:.0f}%, skipping")
            continue

        score, breakdown = score_ticker(data)
        float_m = data["float_shares"] / 1e6 if data["float_shares"] > 0 else 0.0
        log.info(
            f"{symbol}: score={score} | "
            f"vol={vol_ratio:.1f}x | "
            f"day={data['day_change_pct']:.1f}% | "
            f"float={float_m:.1f}M | "
            f"price=${price:.2f} | "
            f"gap={data['premarket_gap_pct']:.1f}%"
        )

        if score >= MIN_SCORE_FOR_PICK:
            pick = build_pick(data, score, breakdown)
            picks.append(pick)

    picks.sort(key=lambda p: p["score_raw"], reverse=True)

    if picks:
        log.info(f"\n{'='*60}")
        log.info(f"TOP GAINERS PICKS ({len(picks)} found, min score {MIN_SCORE_FOR_PICK})")
        log.info("="*60)
        for p in picks:
            log.info(
                f"  {p['ticker']:8s} score={p['score_raw']:3d} | "
                f"entry=${p['entry_price']:.2f} | "
                f"TP=${p['tp_price']:.2f} | "
                f"SL=${p['sl_price']:.2f} | "
                f"vol={p['reasons']['vol_surge']} | "
                f"float={p['reasons']['float']} | "
                f"day={p['reasons']['day_gain']}"
            )
    else:
        log.info("No picks met the minimum score threshold.")

    if dry_run:
        log.info("[DRY RUN] Not writing any files.")
        return picks

    # Always write the picks file (even 0 picks) so downstream jobs can rely on its existence
    _write_picks_file(picks)

    # Append to forward picks if file exists
    if FORWARD_PICKS_FILE.exists():
        added = append_to_forward_picks(picks)
        log.info(f"Appended {added} new picks → {FORWARD_PICKS_FILE}")
    else:
        log.warning(f"forward_picks.json not found at {FORWARD_PICKS_FILE}, skipping append")

    return picks


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="Top Gainers / Spike Detector (SIDU-style)")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print picks but do not write any files",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Run even when market is closed (for testing)",
    )
    args = parser.parse_args()

    if not args.force and not market_is_open():
        log.info("Market is currently closed. Use --force to override. Exiting cleanly.")
        return 0

    picks = run_scan(dry_run=args.dry_run)

    if picks:
        log.info(f"Scan complete — {len(picks)} actionable picks found.")
    else:
        log.info("Scan complete — no picks this cycle.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
