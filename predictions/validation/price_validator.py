"""Validate active predictions against live Binance prices."""
import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent.parent))
from db import get_db, get_active_predictions, resolve_prediction, export_leaderboard_json

MAX_HOLD_HOURS = 168  # 7 days
LEADERBOARD_JSON = Path(__file__).parent.parent / "data" / "leaderboard.json"
ACTIVE_JSON = Path(__file__).parent.parent / "data" / "active_predictions.json"


def fetch_binance_prices(symbols: list[str]) -> dict[str, float]:
    try:
        # Binance API requires compact JSON (no spaces) for the symbols parameter
        resp = requests.get("https://api.binance.com/api/v3/ticker/price",
                           params={"symbols": json.dumps(symbols, separators=(',', ':'))},
                           timeout=10)
        resp.raise_for_status()
        return {t["symbol"]: float(t["price"]) for t in resp.json()}
    except Exception:
        return {}


def validate_all() -> dict:
    conn = get_db()
    active = get_active_predictions(conn)
    if not active:
        print("No active predictions to validate.")
        export_leaderboard_json(conn, LEADERBOARD_JSON)
        conn.close()
        return {"validated": 0, "closed": 0}

    symbols = list(set(p["symbol"] for p in active))
    prices = fetch_binance_prices(symbols)
    closed_count = 0
    still_active = []

    for pred in active:
        sym = pred["symbol"]
        if sym not in prices:
            still_active.append(pred)
            continue
        current = prices[sym]
        entry = pred.get("entry_price")
        tp = pred.get("take_profit")
        sl = pred.get("stop_loss")
        direction = pred["direction"]

        # ── Auto-fill missing entry price with current price on first validation ──
        if not entry:
            entry = current
            conn.execute(
                "UPDATE predictions SET entry_price = ? WHERE id = ? AND entry_price IS NULL",
                (current, pred["id"])
            )
            conn.commit()
            # Also auto-fill TP/SL if missing (default 5% TP, 3% SL)
            if not tp:
                if direction == "LONG":
                    tp = round(current * 1.05, 8)
                else:
                    tp = round(current * 0.95, 8)
                conn.execute("UPDATE predictions SET take_profit = ? WHERE id = ? AND take_profit IS NULL",
                             (tp, pred["id"]))
            if not sl:
                if direction == "LONG":
                    sl = round(current * 0.97, 8)
                else:
                    sl = round(current * 1.03, 8)
                conn.execute("UPDATE predictions SET stop_loss = ? WHERE id = ? AND stop_loss IS NULL",
                             (sl, pred["id"]))
            conn.commit()

        # Time exit
        scraped = pred.get("scraped_at", "")
        if scraped:
            try:
                age = datetime.now(timezone.utc) - datetime.fromisoformat(scraped)
                if age > timedelta(hours=MAX_HOLD_HOURS):
                    pnl = _calc_pnl(direction, entry, current)
                    status = "EXPIRED_WIN" if pnl > 0 else "EXPIRED_LOSS"
                    resolve_prediction(conn, pred["id"], status, current, pnl)
                    _update_predictor_stats(conn, pred["predictor_id"], pnl > 0, pnl)
                    closed_count += 1
                    continue
            except Exception:
                pass

        # TP check
        if tp and entry:
            hit = (current >= tp) if direction == "LONG" else (current <= tp)
            if hit:
                pnl = _calc_pnl(direction, entry, tp)
                resolve_prediction(conn, pred["id"], "TP_HIT", tp, pnl)
                _update_predictor_stats(conn, pred["predictor_id"], True, pnl)
                closed_count += 1
                continue

        # SL check
        if sl and entry:
            hit = (current <= sl) if direction == "LONG" else (current >= sl)
            if hit:
                pnl = _calc_pnl(direction, entry, sl)
                resolve_prediction(conn, pred["id"], "SL_HIT", sl, pnl)
                _update_predictor_stats(conn, pred["predictor_id"], False, pnl)
                closed_count += 1
                continue

        still_active.append(pred)

    export_leaderboard_json(conn, LEADERBOARD_JSON)
    ACTIVE_JSON.parent.mkdir(parents=True, exist_ok=True)
    ACTIVE_JSON.write_text(json.dumps(still_active, indent=2, default=str))
    conn.close()
    print(f"Validated {len(active)}: {closed_count} closed, {len(still_active)} active")
    return {"validated": len(active), "closed": closed_count, "still_active": len(still_active)}


def _calc_pnl(direction: str, entry: float, exit_price: float) -> float:
    if not entry or entry == 0:
        return 0.0
    if direction == "LONG":
        return round((exit_price - entry) / entry * 100, 4)
    return round((entry - exit_price) / entry * 100, 4)


def _update_predictor_stats(conn, predictor_id: str, won: bool, pnl: float) -> None:
    col = "wins" if won else "losses"
    conn.execute(f"""
        UPDATE predictors SET {col} = {col} + 1,
            win_rate = CAST(wins AS REAL) / CASE WHEN total_predictions > 0 THEN total_predictions ELSE 1 END
        WHERE predictor_id = ?
    """, (predictor_id,))
    # Update tier
    row = conn.execute("SELECT * FROM predictors WHERE predictor_id = ?", (predictor_id,)).fetchone()
    if row:
        t = row["total_predictions"]
        wr = row["win_rate"]
        s = row["sharpe"]
        tier = "UNRANKED"
        if t >= 5:
            if wr >= 0.65 and t >= 20 and s > 1.5:
                tier = "ELITE"
            elif wr >= 0.55 and t >= 10 and s > 0.5:
                tier = "PROVEN"
            elif wr >= 0.45:
                tier = "MIXED"
            else:
                tier = "LOSING"
        conn.execute("UPDATE predictors SET tier = ? WHERE predictor_id = ?", (tier, predictor_id))
    conn.commit()


if __name__ == "__main__":
    validate_all()
