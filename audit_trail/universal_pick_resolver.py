#!/usr/bin/env python3
"""
Universal Pick Resolver — checks TP/SL/time exits for ALL systems.

This script runs as part of the audit trail pipeline and resolves active picks
across ALL trading systems by checking live prices against TP/SL levels.
Systems that already have their own tracker (rapid_fire, alpha_engine) are skipped
unless they have stale active picks.

The resolver writes resolved (closed) picks to a unified file that the
dashboard_generator reads during payload generation.

Usage:  python -m audit_trail.universal_pick_resolver
"""
import json
import logging
import os
import sys
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parent.parent
MAX_HOLD_HOURS = 48  # Auto-expire picks older than 48h
RESOLVED_FILE = ROOT / "audit_trail" / "data" / "universal_resolved_picks.json"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log = logging.getLogger("universal_resolver")

# Systems that have their own tracker and should skip universal resolution
# (unless their picks are stale > 48h)
SELF_TRACKED_SYSTEMS = {"alpha_engine", "alpha_engine_fast", "rapid_fire", "paper_trading"}

# All system JSON pick sources (active_path, system_name)
# NOTE: Only systems with active picks but no closed picks mechanism
SYSTEM_SOURCES = [
    ("ai_challenge_claude",        "audit_dashboard/data/ai_challenge_claude_active_picks.json"),
    ("ai_challenge_grok",          "audit_dashboard/data/ai_challenge_grok_active_picks.json"),
    ("ai_challenge_kimi_moonshot", "audit_dashboard/data/ai_challenge_kimi_moonshot_active_picks.json"),
    ("ai_challenge_antigravity",   "audit_dashboard/data/ai_challenge_antigravity_active_picks.json"),
    ("ai_challenge_mercury",       "audit_dashboard/data/ai_challenge_mercury_active_picks.json"),
    ("ai_challenge_predictable",   "audit_dashboard/data/ai_challenge_predictable_active_picks.json"),
    ("ai_challenge_scanner",       "audit_dashboard/data/ai_challenge_scanner_active_picks.json"),
    ("chatgpt_combined",           "battleground/data/chatgpt_combined_signals.json"),
    ("coinglass",                  "coinglass_strategies/data/active_picks.json"),
    ("dna_winner_picks",           "genome/data/dna_winner_picks.json"),
    ("fc_crypto_pro",              "data/fc_crypto_pro_picks.json"),
    ("incubator_gainer",           "incubator/agents/claude_code_01/data/gainer_scores_latest.json"),
    ("kimi_live_signals",          "KIMI_RISEOFTHECLAW/data/live_signals_now.json"),
    ("mega_mutation",              "genome/data/mega_mutation_picks.json"),
    ("regime_terminal",            "regime_terminal/data/active_signals.json"),
    ("rl_agent",                   "rl_agent/data/active_picks.json"),
    ("signal_engine_mutations",    "genome/data/signal_engine_mutation_picks.json"),
    ("quan_engine",                "quan_engine/data/active_signals.json"),
    ("crypto_ml_edge",             "crypto_ml_edge/data/active_picks.json"),
    ("ml_crypto_pred",             "ml_crypto_predictor/enhanced_models/live_picks/active_picks.json"),
    ("genome",                     "genome/data/universal_picks.json"),
    ("mercury2",                   "mercury2/data/active_picks.json"),
    ("battleground",               "battleground/data/active_picks.json"),
    ("breakout_a_sr",              "breakout_arena/approach_a_sr_breakout/data/active_picks.json"),
    ("breakout_b_ml",              "breakout_arena/approach_b_ml_breakout/data/active_picks.json"),
    ("breakout_c_spike",           "breakout_arena/approach_c_spike_reverse/data/active_picks.json"),
    ("crypto_signal_engine",       "crypto_signal_engine/data/active_picks.json"),
    ("predictions",                "predictions/data/active_predictions.json"),
    ("super_signals",              "cross_aggregation/data/super_signals.json"),
    ("crypto_gainer_ml",           "crypto_gainer_ml/tracker/live_picks.json"),
    ("claude_gainer_st",           "claude_gainer_ml/tracker/short_term_active.json"),
]


def _float(v):
    try:
        return float(v) if v else 0.0
    except (ValueError, TypeError):
        return 0.0


def _fetch_binance_prices():
    """Fetch all ticker prices from Binance."""
    for host in ("api.binance.com", "api1.binance.com", "api2.binance.com"):
        try:
            req = urllib.request.Request(
                f"https://{host}/api/v3/ticker/price",
                headers={"User-Agent": "UniversalResolver/1.0"}
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read())
            prices = {t["symbol"]: float(t["price"]) for t in data if "symbol" in t and "price" in t}
            log.info("Binance prices: %d tickers from %s", len(prices), host)
            return prices
        except Exception as e:
            log.warning("Binance %s failed: %s", host, e)
    return {}


def _normalize_symbol(sym):
    """Normalize symbol for price lookup (BTC-USD → BTCUSDT)."""
    if not sym:
        return sym
    s = sym.strip().upper().replace("-", "").replace("_", "").replace("/", "")
    if s.endswith("USD") and not s.endswith("USDT") and not s.endswith("BUSD"):
        s += "T"
    return s


def _parse_timestamp(ts_str):
    """Parse various timestamp formats."""
    if not ts_str:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ",
                "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f%z",
                "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M:%S"):
        try:
            dt = datetime.strptime(str(ts_str)[:26].rstrip('Z'), fmt.rstrip('Z').replace('%z', ''))
            return dt.replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            continue
    return None


def _extract_pick_fields(raw, system_name):
    """Extract normalized pick fields from any source format."""
    symbol = raw.get("symbol", raw.get("pair", raw.get("ticker", "")))
    
    direction = str(raw.get("direction", raw.get("signal_type",
                    raw.get("signal", raw.get("action", ""))))).upper()
    if "BUY" in direction or "LONG" in direction:
        direction = "LONG"
    elif "SELL" in direction or "SHORT" in direction:
        direction = "SHORT"
    else:
        direction = "LONG"  # default

    entry = _float(raw.get("entry_price", raw.get("entryPrice",
                    raw.get("entry", raw.get("price", 0)))))
    tp = _float(raw.get("take_profit", raw.get("targetPrice",
                 raw.get("tp", raw.get("tp_price", raw.get("tp1_price",
                 raw.get("tp_price_1_5", 0)))))))
    sl = _float(raw.get("stop_loss", raw.get("stopPrice",
                 raw.get("sl", raw.get("sl_price", 0)))))
    
    # Timestamp
    ts = ""
    for k in ("timestamp", "entry_date", "created_at", "generated_at",
              "signal_time", "opened_at", "scan_time", "entry_time"):
        if raw.get(k):
            ts = str(raw[k])
            break

    strategy = raw.get("strategy", raw.get("strategy_name",
                raw.get("algorithm", "unknown")))

    return {
        "symbol": symbol,
        "direction": direction,
        "entry_price": entry,
        "take_profit": tp,
        "stop_loss": sl,
        "timestamp": ts,
        "strategy": strategy,
        "source_system": system_name,
    }


def check_tp_sl(pick, current_price):
    """Check if a pick has hit TP or SL. Returns (reason, exit_price, pnl_pct) or None."""
    direction = pick["direction"]
    entry = pick["entry_price"]
    tp = pick["take_profit"]
    sl = pick["stop_loss"]
    
    if not entry or (not tp and not sl):
        return None
    
    if direction == "LONG":
        if tp and current_price >= tp:
            pnl = round((tp - entry) / entry * 100, 2) if entry else 0
            return ("TP_HIT", tp, pnl)
        if sl and current_price <= sl:
            pnl = round((sl - entry) / entry * 100, 2) if entry else 0
            return ("SL_HIT", sl, pnl)
    else:  # SHORT
        if tp and current_price <= tp:
            pnl = round((entry - tp) / entry * 100, 2) if entry else 0
            return ("TP_HIT", tp, pnl)
        if sl and current_price >= sl:
            pnl = round((entry - sl) / entry * 100, 2) if entry else 0
            return ("SL_HIT", sl, pnl)
    return None


def load_existing_resolved():
    """Load previously resolved picks to avoid duplicates."""
    if RESOLVED_FILE.exists():
        try:
            data = json.loads(RESOLVED_FILE.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else data.get("resolved", [])
        except Exception:
            return []
    return []


def make_pick_id(pick):
    """Create a unique ID for a pick to detect duplicates."""
    return f"{pick['source_system']}_{pick['symbol']}_{pick['direction']}_{pick.get('timestamp', '')[:19]}"


def main():
    now = datetime.now(timezone.utc)
    log.info("=== Universal Pick Resolver starting ===")
    
    # Load live prices
    prices = _fetch_binance_prices()
    if not prices:
        log.error("No prices available — aborting")
        return
    
    # Load existing resolved picks
    existing_resolved = load_existing_resolved()
    resolved_ids = {make_pick_id(r) for r in existing_resolved if isinstance(r, dict)}
    
    newly_resolved = []
    stats = defaultdict(lambda: {"checked": 0, "tp_hit": 0, "sl_hit": 0, "expired": 0, "no_price": 0, "no_entry": 0})
    
    for system_name, rel_path in SYSTEM_SOURCES:
        path = ROOT / rel_path
        if not path.exists():
            continue
        
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            log.warning("Failed to load %s: %s", rel_path, e)
            continue
        
        # Extract picks list from various formats
        if isinstance(data, list):
            picks_list = data
        elif isinstance(data, dict):
            picks_list = (data.get("active_picks") or data.get("picks") or
                         data.get("signals") or data.get("open_picks") or
                         data.get("activePicks") or [])
            if not isinstance(picks_list, list):
                picks_list = []
        else:
            continue
        
        if not picks_list:
            continue
        
        for raw in picks_list:
            if not isinstance(raw, dict):
                continue
            
            pick = _extract_pick_fields(raw, system_name)
            pick_id = make_pick_id(pick)
            
            # Skip if already resolved
            if pick_id in resolved_ids:
                continue
            
            stats[system_name]["checked"] += 1
            
            # Normalize symbol for price lookup
            norm_sym = _normalize_symbol(pick["symbol"])
            current_price = prices.get(norm_sym)
            
            if current_price is None:
                stats[system_name]["no_price"] += 1
                continue
            
            if not pick["entry_price"] or pick["entry_price"] == 0:
                stats[system_name]["no_entry"] += 1
                continue
            
            # Auto-compute missing TP/SL
            entry = pick["entry_price"]
            if not pick["take_profit"] and not pick["stop_loss"]:
                if pick["direction"] == "LONG":
                    pick["take_profit"] = round(entry * 1.025, 8)  # 2.5% TP
                    pick["stop_loss"] = round(entry * 0.985, 8)    # 1.5% SL
                else:
                    pick["take_profit"] = round(entry * 0.975, 8)
                    pick["stop_loss"] = round(entry * 1.015, 8)
            elif not pick["take_profit"] and pick["stop_loss"]:
                sl_dist = abs(entry - pick["stop_loss"])
                if pick["direction"] == "LONG":
                    pick["take_profit"] = round(entry + sl_dist * 1.67, 8)
                else:
                    pick["take_profit"] = round(entry - sl_dist * 1.67, 8)
            elif pick["take_profit"] and not pick["stop_loss"]:
                tp_dist = abs(pick["take_profit"] - entry)
                if pick["direction"] == "LONG":
                    pick["stop_loss"] = round(entry - tp_dist / 1.67, 8)
                else:
                    pick["stop_loss"] = round(entry + tp_dist / 1.67, 8)
            
            # Check TP/SL
            result = check_tp_sl(pick, current_price)
            if result:
                reason, exit_price, pnl_pct = result
                resolved = {
                    **pick,
                    "exit_price": exit_price,
                    "pnl_pct": pnl_pct,
                    "exit_reason": reason,
                    "status": "CLOSED",
                    "resolved_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "current_price_at_resolve": current_price,
                }
                newly_resolved.append(resolved)
                resolved_ids.add(pick_id)
                
                if reason == "TP_HIT":
                    stats[system_name]["tp_hit"] += 1
                else:
                    stats[system_name]["sl_hit"] += 1
                
                log.info("  %s %s %s %s pnl=%+.2f%%", reason, system_name, pick["symbol"], pick["direction"], pnl_pct)
                continue
            
            # Check for time expiry
            pick_dt = _parse_timestamp(pick["timestamp"])
            if pick_dt and (now - pick_dt).total_seconds() > MAX_HOLD_HOURS * 3600:
                # Time exit — compute PnL at current price
                if pick["direction"] == "SHORT":
                    pnl = round((entry - current_price) / entry * 100, 2) if entry else 0
                else:
                    pnl = round((current_price - entry) / entry * 100, 2) if entry else 0
                
                # Cap PnL at ±500%
                pnl = max(-500, min(500, pnl))
                
                resolved = {
                    **pick,
                    "exit_price": current_price,
                    "pnl_pct": pnl,
                    "exit_reason": "TIME_EXIT",
                    "status": "CLOSED",
                    "resolved_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "hold_hours": round((now - pick_dt).total_seconds() / 3600, 1),
                }
                newly_resolved.append(resolved)
                resolved_ids.add(pick_id)
                stats[system_name]["expired"] += 1
                log.info("  TIME_EXIT %s %s %s pnl=%+.2f%% (held %.0fh)",
                        system_name, pick["symbol"], pick["direction"], pnl,
                        (now - pick_dt).total_seconds() / 3600)
    
    # Save resolved picks
    all_resolved = existing_resolved + newly_resolved
    
    # Cap resolved picks at 5000 (LRU)
    if len(all_resolved) > 5000:
        all_resolved = all_resolved[-5000:]
    
    RESOLVED_FILE.parent.mkdir(parents=True, exist_ok=True)
    RESOLVED_FILE.write_text(
        json.dumps(all_resolved, indent=2, default=str),
        encoding="utf-8"
    )
    
    # Print summary
    log.info("")
    log.info("=" * 70)
    log.info("UNIVERSAL PICK RESOLVER — Summary")
    log.info("=" * 70)
    
    total_checked = sum(s["checked"] for s in stats.values())
    total_tp = sum(s["tp_hit"] for s in stats.values())
    total_sl = sum(s["sl_hit"] for s in stats.values())
    total_expired = sum(s["expired"] for s in stats.values())
    total_resolved = total_tp + total_sl + total_expired
    
    log.info("Systems scanned: %d", len(stats))
    log.info("Active picks checked: %d", total_checked)
    log.info("Newly resolved: %d (TP: %d, SL: %d, Expired: %d)", total_resolved, total_tp, total_sl, total_expired)
    log.info("Total resolved (cumulative): %d", len(all_resolved))
    
    if stats:
        log.info("")
        log.info("Per-system breakdown:")
        for sys_name in sorted(stats):
            s = stats[sys_name]
            resolved = s["tp_hit"] + s["sl_hit"] + s["expired"]
            log.info("  %-30s checked=%d resolved=%d (TP:%d SL:%d EXP:%d) no_price=%d",
                    sys_name, s["checked"], resolved, s["tp_hit"], s["sl_hit"], s["expired"], s["no_price"])
    
    log.info("=" * 70)
    log.info("Resolved picks saved to: %s", RESOLVED_FILE)
    return all_resolved


if __name__ == "__main__":
    main()
