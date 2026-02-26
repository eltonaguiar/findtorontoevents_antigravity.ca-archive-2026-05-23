# -*- coding: utf-8 -*-
"""Mercury 2 — Live scanner (runs every 30 min via GitHub Actions).

Usage:
    python -m mercury2.scanner

Loads pre-trained models, fetches latest candles, runs inference through
the risk engine, outputs active_picks.json + top_gainers.json.
"""

import logging, json, sys, time, numpy as np, pandas as pd
from datetime import datetime, timezone

from .config import (
    SYMBOLS, TIMEFRAME, SCAN_BARS, FEATURE_COLS,
    MAX_CONCURRENT_PICKS, TOP_K, DATA_DIR, VERSION, SYSTEM_NAME,
    DISCORD_WEBHOOK, round_trip_cost,
    TRAILING_TRIGGER_ATR, TRAILING_BUFFER_ATR, MAX_HOLD_HOURS,
)
from .data_fetcher import (
    fetch_ohlcv, fetch_funding_rate, fetch_fear_greed, fetch_btc_dominance,
)
from .features import add_features
from .ensemble import load_ensemble, ensemble_predict
from .top_gainer import load_top_gainer, predict_top_gainers, TOP_GAINER_FEATURES
from .risk_engine import evaluate_signal
from .discord_notify import send_status, send_pick_alert, send_pick_exit

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("mercury2.scanner")


def load_active_picks() -> list[dict]:
    path = DATA_DIR / "active_picks.json"
    if path.exists():
        with open(path) as f:
            return json.load(f)
    return []


def load_closed_picks() -> list[dict]:
    path = DATA_DIR / "closed_picks.json"
    if path.exists():
        with open(path) as f:
            return json.load(f)
    return []


def save_json(data, filename: str):
    path = DATA_DIR / filename
    with open(path, "w") as f:
        json.dump(data, f, indent=2, default=str)


def resolve_picks(active: list[dict], latest_prices: dict[str, float],
                  now: datetime) -> tuple[list[dict], list[dict], list[str]]:
    """Check active picks against TP/SL, trailing stop, and time exit.

    Features:
        1. TP/SL hit detection
        2. Trailing stop: after price moves +1×ATR, lock SL at breakeven + buffer
        3. Time-based exit: close at market after MAX_HOLD_HOURS (24h)

    Returns:
        (still_active, newly_closed, resolution_messages)
    """
    still_active = []
    newly_closed = []
    messages = []

    for pick in active:
        sym = pick["symbol"]
        price = latest_prices.get(sym)
        if price is None:
            still_active.append(pick)
            continue

        entry = pick["entry_price"]
        tp = pick["take_profit"]
        sl = pick["stop_loss"]
        atr = pick.get("atr", 0)
        direction = pick.get("direction", "LONG")

        # ── Trailing stop: tighten SL after favorable move ──
        if atr > 0:
            trigger_dist = TRAILING_TRIGGER_ATR * atr
            buffer_dist = TRAILING_BUFFER_ATR * atr
            if direction == "LONG":
                if price >= entry + trigger_dist:
                    new_sl = entry + buffer_dist
                    if new_sl > sl:
                        old_sl = sl
                        sl = new_sl
                        pick["stop_loss"] = sl
                        pick["trailing_active"] = True
                        messages.append(f"  TRAIL: {sym} SL tightened {old_sl:.8g} -> {sl:.8g} (locked breakeven)")
            else:  # SHORT
                if price <= entry - trigger_dist:
                    new_sl = entry - buffer_dist
                    if new_sl < sl:
                        old_sl = sl
                        sl = new_sl
                        pick["stop_loss"] = sl
                        pick["trailing_active"] = True
                        messages.append(f"  TRAIL: {sym} SL tightened {old_sl:.8g} -> {sl:.8g} (locked breakeven)")

        # ── Compute P&L ──
        if direction == "LONG":
            pnl_pct = (price - entry) / entry * 100
            hit_tp = price >= tp
            hit_sl = price <= sl
        else:
            pnl_pct = (entry - price) / entry * 100
            hit_tp = price <= tp
            hit_sl = price >= sl

        pick["current_price"] = price
        pick["unrealized_pnl_pct"] = round(pnl_pct, 4)

        # ── Time-based exit check ──
        hours_held = 0
        pick_ts = pick.get("timestamp")
        if pick_ts:
            try:
                pick_dt = datetime.fromisoformat(pick_ts)
                hours_held = (now - pick_dt).total_seconds() / 3600
            except (ValueError, TypeError):
                pass

        # ── Resolution ──
        if hit_tp:
            pick["status"] = "WIN"
            pick["exit_price"] = tp
            pick["exit_time"] = now.isoformat()
            pick["realized_pnl_pct"] = round(abs(tp - entry) / entry * 100, 4)
            pick["exit_reason"] = "Take Profit (TP) hit: price reached target"
            pick["hours_held"] = round(hours_held, 1)
            newly_closed.append(pick)
            messages.append(f"  WIN: {sym} {direction} TP hit at {tp:.8g} (+{pick['realized_pnl_pct']:.2f}%) after {hours_held:.1f}h")
        elif hit_sl:
            trailing = " (trailing)" if pick.get("trailing_active") else ""
            pick["status"] = "LOSS" if pnl_pct < 0 else "WIN"
            pick["exit_price"] = sl
            pick["exit_time"] = now.isoformat()
            pick["realized_pnl_pct"] = round(pnl_pct, 4)
            pick["exit_reason"] = f"Stop Loss (SL){trailing} hit at {sl:.8g}"
            pick["hours_held"] = round(hours_held, 1)
            newly_closed.append(pick)
            result_tag = "WIN" if pnl_pct >= 0 else "LOSS"
            messages.append(f"  {result_tag}: {sym} {direction} SL{trailing} at {sl:.8g} ({pnl_pct:+.2f}%) after {hours_held:.1f}h")
        elif hours_held >= MAX_HOLD_HOURS:
            # Time-based exit: close at market price
            pick["status"] = "WIN" if pnl_pct > 0 else "LOSS"
            pick["exit_price"] = price
            pick["exit_time"] = now.isoformat()
            pick["realized_pnl_pct"] = round(pnl_pct, 4)
            pick["exit_reason"] = f"Time exit: held {hours_held:.1f}h > {MAX_HOLD_HOURS}h max"
            pick["hours_held"] = round(hours_held, 1)
            newly_closed.append(pick)
            result_tag = "WIN" if pnl_pct > 0 else "LOSS"
            messages.append(f"  {result_tag}: {sym} {direction} TIME EXIT at {price:.8g} ({pnl_pct:+.2f}%) after {hours_held:.1f}h")
        else:
            still_active.append(pick)

    return still_active, newly_closed, messages


def run_scan():
    """Main scan loop."""
    now = datetime.now(timezone.utc)
    log.info(f"=== Mercury 2 Scanner v{VERSION} — {now.isoformat()} ===")

    # ── 1. Load models ──
    models = load_ensemble()
    if models is None:
        log.error("No pre-trained ensemble found. Run trainer first: python -m mercury2.trainer")
        sys.exit(1)

    top_model = load_top_gainer()  # May be None if LightGBM not available

    # ── 2. Load existing picks ──
    active = load_active_picks()
    closed = load_closed_picks()
    active_symbols = {p["symbol"] for p in active}
    log.info(f"  Active picks: {len(active)}, Closed: {len(closed)}")

    # ── 3. Fetch sentiment (once for all symbols) ──
    fng = fetch_fear_greed()
    btc_dom = fetch_btc_dominance()
    log.info(f"  F&G={fng}, BTC dominance={btc_dom:.1f}%")

    # ── 4. Fetch data for all symbols ──
    latest_prices = {}
    symbol_data = {}
    for sym in SYMBOLS:
        df = fetch_ohlcv(sym, TIMEFRAME, limit=SCAN_BARS)
        if df.empty or len(df) < 200:
            log.warning(f"  {sym}: insufficient data ({len(df)} bars)")
            continue
        # Funding
        funding = fetch_funding_rate(sym, limit=100)
        if not funding.empty:
            df["funding"] = funding.reindex(df.index, method="ffill").fillna(0)
        else:
            df["funding"] = 0.0
        df["funding_z"] = 0.0
        roll_mean = df["funding"].rolling(48).mean()
        roll_std = df["funding"].rolling(48).std()
        mask = roll_std > 0
        df.loc[mask, "funding_z"] = (df.loc[mask, "funding"] - roll_mean[mask]) / roll_std[mask]
        df["funding_std_30d"] = df["funding"].rolling(min(720, len(df))).std().fillna(0)

        df = add_features(df, fng=fng, btc_dom=btc_dom)
        df["symbol"] = sym
        df["pair_id"] = SYMBOLS.index(sym)

        latest_prices[sym] = float(df["close"].iloc[-1])
        symbol_data[sym] = df
        time.sleep(0.05)

    log.info(f"  Fetched data for {len(symbol_data)} symbols")

    # ── 5. Resolve existing picks (TP/SL check) ──
    still_active, newly_closed, resolution_msgs = resolve_picks(active, latest_prices, now)
    for msg in resolution_msgs:
        log.info(msg)
    closed.extend(newly_closed)

    # ── 6. Generate new signals ──
    new_picks = []
    for sym, df in symbol_data.items():
        if sym in active_symbols:
            continue  # Already have an active pick
        if len(still_active) + len(new_picks) >= MAX_CONCURRENT_PICKS:
            log.info(f"  Max concurrent picks ({MAX_CONCURRENT_PICKS}) reached")
            break

        row = df.iloc[-1]
        # Prepare features for ensemble
        X = row[FEATURE_COLS].to_frame().T
        # Ensure all features are numeric (Binance API can return strings)
        for col in X.columns:
            X[col] = pd.to_numeric(X[col], errors="coerce")
        X = X.fillna(0)

        prob = float(ensemble_predict(models, X)[0])

        # Log the probability for visibility
        log.info(
            f"  [{sym}] prob={prob:.4f} rsi={row.get('rsi_14', 0):.1f} "
            f"above_200={row.get('above_200', 0)} funding_z={row.get('funding_z', 0):.2f}"
        )

        # Run through risk engine
        trade = evaluate_signal(
            symbol=sym,
            price=float(row["close"]),
            atr_val=float(row["atr"]) if pd.notna(row.get("atr")) else 0,
            prob=prob,
            rsi=float(row["rsi_14"]) if pd.notna(row.get("rsi_14")) else 50,
            sma_200=float(row["sma_200"]) if pd.notna(row.get("sma_200")) else float(row["close"]),
            above_200=int(row.get("above_200", 0)),
            fng=fng,
            funding_z=float(row.get("funding_z", 0)),
            strategy="ensemble",
        )

        if trade:
            trade["timestamp"] = now.isoformat()
            trade["timestamp_est"] = now.strftime("%Y-%m-%d %I:%M %p UTC")
            trade["system"] = SYSTEM_NAME
            trade["version"] = VERSION
            trade["status"] = "ACTIVE"
            new_picks.append(trade)
            log.info(
                f"  NEW: {sym} {trade['direction']} | "
                f"conf={trade['confidence']:.3f} | "
                f"R:R={trade['risk_reward']} | "
                f"TP={trade['take_profit']:.8g} SL={trade['stop_loss']:.8g}"
            )

    # ── 7. Top-gainer predictions ──
    top_gainers = []
    if top_model and symbol_data:
        # Build a single df with latest bar per symbol
        latest_rows = []
        for sym, df in symbol_data.items():
            row = df.iloc[[-1]].copy()
            row["symbol"] = sym
            latest_rows.append(row)
        latest_df = pd.concat(latest_rows)
        # Ensure pair_id and funding_std_30d
        latest_df["pair_id"] = latest_df["symbol"].apply(lambda s: SYMBOLS.index(s) if s in SYMBOLS else 0)
        for f in TOP_GAINER_FEATURES:
            if f not in latest_df.columns:
                latest_df[f] = 0.0

        top_df = predict_top_gainers(top_model, latest_df, TOP_GAINER_FEATURES)
        for _, row in top_df.iterrows():
            sym = row["symbol"]
            pred_ret = row.get("pred_next_ret", 0)
            top_gainers.append({
                "symbol": sym,
                "predicted_return_pct": round(float(pred_ret) * 100, 2),
                "current_price": latest_prices.get(sym, 0),
                "timestamp": now.isoformat(),
                "reason": (
                    f"LightGBM regressor predicts {pred_ret*100:.2f}% return over next 24h. "
                    f"Ranked by predicted next-day % return across all {len(SYMBOLS)} symbols. "
                    f"Features used: 12 causal indicators (momentum, RSI, MACD, ATR, BB width, "
                    f"volume ratio, 200-SMA trend, Fear & Greed, BTC dominance) + funding rate std."
                ),
            })
        log.info(f"  Top-{TOP_K} gainers: {[g['symbol'] for g in top_gainers]}")

    # ── 8. Merge and save ──
    all_active = still_active + new_picks
    # Update unrealized P&L for still-active picks
    for pick in all_active:
        sym = pick["symbol"]
        price = latest_prices.get(sym)
        if price:
            entry = pick["entry_price"]
            if pick.get("direction", "LONG") == "LONG":
                pick["unrealized_pnl_pct"] = round((price - entry) / entry * 100, 4)
            else:
                pick["unrealized_pnl_pct"] = round((entry - price) / entry * 100, 4)
            pick["current_price"] = price

    save_json(all_active, "active_picks.json")
    save_json(closed, "closed_picks.json")
    save_json(top_gainers, "top_gainers.json")

    # ── 9. Scan summary ──
    wins = sum(1 for p in closed if p.get("status") == "WIN")
    total_closed = len(closed)
    wr = wins / total_closed * 100 if total_closed > 0 else 0
    total_pnl = sum(p.get("realized_pnl_pct", 0) for p in closed)

    # Check DSR validation status from last training run
    dsr_validated = False
    try:
        vr_path = DATA_DIR / "validation_report.json"
        if vr_path.exists():
            with open(vr_path) as _vf:
                _vr = json.load(_vf)
                dsr_validated = bool(_vr.get("passed", False))
    except Exception:
        pass

    summary = {
        "timestamp": now.isoformat(),
        "version": VERSION,
        "system": SYSTEM_NAME,
        "fear_greed": fng,
        "btc_dominance": round(btc_dom, 2),
        "active_picks": len(all_active),
        "closed_picks": total_closed,
        "new_picks": len(new_picks),
        "resolved_this_scan": len(newly_closed),
        "top_gainers": len(top_gainers),
        "win_rate": round(wr, 1),
        "total_pnl_pct": round(total_pnl, 2),
        "symbols_scanned": len(symbol_data),
        "dsr_validated": dsr_validated,
    }
    save_json(summary, "scan_summary.json")

    log.info(f"  Active: {len(all_active)} | Closed: {total_closed} | New: {len(new_picks)}")
    log.info(f"  Stats: WR={wr:.1f}% P&L={total_pnl:.2f}%")

    # ── 10. Discord notification ──
    if DISCORD_WEBHOOK:
        # Always send status (top performing system — every scan cycle)
        send_status(
            active_picks=all_active,
            closed_count=total_closed,
            win_rate=wr,
            total_pnl=total_pnl,
            fng=fng,
            btc_dom=btc_dom,
            new_picks=new_picks,
            newly_closed=newly_closed,
            top_gainers=top_gainers,
        )
        # Individual pick alerts
        for p in new_picks:
            send_pick_alert(p, fng)
        for p in newly_closed:
            send_pick_exit(p)

    # ── 11. FreshPicks channel (new picks only, with performance stats) ──
    if new_picks:
        try:
            from cross_aggregation.freshpicks_notify import send_fresh_picks_batch
            # Build FORWARD-ONLY stats from closed/active picks (live TP/SL tracking)
            m2_stats = {"total": 0, "active": len(all_active), "wins": 0, "losses": 0,
                        "win_rate": 0, "realized_pnl_pct": 0, "unrealized_pnl_pct": 0,
                        "tracking_since": "", "recent_closed": []}
            try:
                import pathlib as _pl
                _cp = json.loads((_pl.Path(__file__).parent / "data" / "closed_picks.json").read_text())
                m2_stats["total"] = len(_cp)
                m2_stats["wins"] = sum(1 for c in _cp if c.get("status") == "WIN")
                m2_stats["losses"] = sum(1 for c in _cp if c.get("status") == "LOSS")
                m2_stats["win_rate"] = m2_stats["wins"] / len(_cp) * 100 if _cp else 0
                m2_stats["realized_pnl_pct"] = sum(c.get("realized_pnl_pct", 0) for c in _cp)
                # Tracking start date from earliest closed pick
                dates = [c.get("entry_time", "")[:10] for c in _cp if c.get("entry_time")]
                if dates:
                    m2_stats["tracking_since"] = min(dates)
                for c in _cp[-5:]:
                    m2_stats["recent_closed"].append({
                        "symbol": c.get("symbol", "?"),
                        "pnl_pct": c.get("realized_pnl_pct", 0) / 100,
                        "status": "WON" if c.get("status") == "WIN" else "LOST",
                        "strategy": c.get("strategy", ""),
                    })
            except Exception:
                pass
            if all_active:
                m2_stats["unrealized_pnl_pct"] = sum(
                    p.get("unrealized_pnl_pct", 0) for p in all_active
                ) / len(all_active)
            send_fresh_picks_batch(
                system=f"Mercury 2 v{VERSION}",
                picks=new_picks,
                dashboard_url="https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/mercury2/",
                stats=m2_stats,
            )
        except Exception as e:
            log.warning(f"FreshPicks notify failed: {e}")

    log.info("=== Scan complete ===")


if __name__ == "__main__":
    run_scan()
