"""P0 (data-integrity): unit tests for active_picks_sync.compute_verdict().

compute_verdict is the per-pick TP / SL / time-exit decision that
active_picks_sync uses to close ACTIVE picks into closed_picks.json. It had
NO tests — yet it is the function that decides WON vs LOST and the realized
pnl_pct that every downstream aggregate (pf_registry, asset_class_health,
money_ready_verdict) reads. These tests pin its contract before the writer
is flipped from DRY-RUN to live.
"""
from datetime import datetime, timedelta, timezone

from alpha_engine.active_picks_sync import (
    PNL_WIN_THRESHOLD_BY_CLASS,
    compute_verdict,
)

CRYPTO_THR = PNL_WIN_THRESHOLD_BY_CLASS["CRYPTO"]


def _pick(**kw):
    base = {
        "id": 1, "symbol": "BTCUSDT", "asset_class": "CRYPTO",
        "strategy": "t", "direction": "LONG",
        "entry_price": 100.0, "take_profit": 110.0, "stop_loss": 95.0,
        "signal_timestamp": datetime.now(timezone.utc),
    }
    base.update(kw)
    return base


# --- still-open / guard paths -------------------------------------------------

def test_open_pick_returns_none():
    # price between SL and TP, fresh timestamp -> not closed
    assert compute_verdict(_pick(), live_price=102.0, max_hold_hours=48,
                           win_threshold=CRYPTO_THR) is None


def test_none_price_returns_none():
    assert compute_verdict(_pick(), live_price=None, max_hold_hours=48,
                           win_threshold=CRYPTO_THR) is None


def test_nonpositive_entry_returns_none():
    assert compute_verdict(_pick(entry_price=0), live_price=110.0,
                           max_hold_hours=48, win_threshold=CRYPTO_THR) is None


# --- TP / SL hits -------------------------------------------------------------

def test_long_tp_hit_is_won():
    v = compute_verdict(_pick(), live_price=111.0, max_hold_hours=48,
                        win_threshold=CRYPTO_THR)
    assert v["new_status"] == "WON" and v["exit_reason"] == "TP_HIT"
    assert v["pnl_pct"] == 11.0  # (111-100)/100, reported as percent


def test_long_sl_hit_is_lost():
    v = compute_verdict(_pick(), live_price=94.0, max_hold_hours=48,
                        win_threshold=CRYPTO_THR)
    assert v["new_status"] == "LOST" and v["exit_reason"] == "SL_HIT"
    assert v["pnl_pct"] == -6.0


def test_short_tp_hit_is_won():
    v = compute_verdict(_pick(direction="SHORT", take_profit=90.0,
                               stop_loss=105.0), live_price=89.0,
                        max_hold_hours=48, win_threshold=CRYPTO_THR)
    assert v["new_status"] == "WON" and v["exit_reason"] == "TP_HIT"
    assert v["pnl_pct"] == 11.0  # (100-89)/100 for SHORT


def test_short_sl_hit_is_lost():
    v = compute_verdict(_pick(direction="SHORT", take_profit=90.0,
                               stop_loss=105.0), live_price=106.0,
                        max_hold_hours=48, win_threshold=CRYPTO_THR)
    assert v["new_status"] == "LOST" and v["exit_reason"] == "SL_HIT"


# --- WON-vs-PnL contradiction handling (the P0 #2 concern, in-flight) ---------

def test_tp_hit_with_negative_pnl_is_contradiction_lost():
    # Malformed pick: TP set BELOW entry on a LONG. live >= TP triggers tp_hit
    # but the realized pnl is negative -> trust the pnl sign, status LOST.
    v = compute_verdict(_pick(take_profit=90.0), live_price=91.0,
                        max_hold_hours=48, win_threshold=CRYPTO_THR)
    assert v["new_status"] == "LOST"
    assert v["exit_reason"] == "TP_HIT_CONTRADICTION"
    assert v["pnl_pct"] < 0


def test_sl_hit_with_positive_pnl_is_contradiction_won():
    # Malformed pick: SL set ABOVE entry on a LONG. live (104) <= SL (105)
    # triggers sl_hit, but live > entry (100) so realized pnl is positive ->
    # trust the pnl sign, status WON.
    v = compute_verdict(_pick(stop_loss=105.0), live_price=104.0,
                        max_hold_hours=48, win_threshold=CRYPTO_THR)
    assert v["new_status"] == "WON"
    assert v["exit_reason"] == "SL_HIT_CONTRADICTION"
    assert v["pnl_pct"] > 0


# --- time-exit ----------------------------------------------------------------

def _stale(**kw):
    return _pick(signal_timestamp=datetime.now(timezone.utc) - timedelta(hours=200),
                 **kw)


def test_time_exit_win():
    # stale pick, no TP/SL hit, price up -> WON via TIME_EXIT
    v = compute_verdict(_stale(take_profit=999.0, stop_loss=1.0),
                        live_price=103.0, max_hold_hours=48,
                        win_threshold=CRYPTO_THR)
    assert v["new_status"] == "WON" and v["exit_reason"] == "TIME_EXIT"


def test_time_exit_loss():
    v = compute_verdict(_stale(take_profit=999.0, stop_loss=1.0),
                        live_price=97.0, max_hold_hours=48,
                        win_threshold=CRYPTO_THR)
    assert v["new_status"] == "LOST" and v["exit_reason"] == "TIME_EXIT"


def test_time_exit_flat_is_expired():
    # price within +/- win_threshold of entry -> EXPIRED, not WON/LOST
    v = compute_verdict(_stale(take_profit=999.0, stop_loss=1.0),
                        live_price=100.0, max_hold_hours=48,
                        win_threshold=CRYPTO_THR)
    assert v["new_status"] == "EXPIRED" and v["exit_reason"] == "TIME_EXIT"


def test_buy_sell_aliases_normalized():
    # direction "BUY"/"SELL" must normalize to LONG/SHORT
    v = compute_verdict(_pick(direction="BUY"), live_price=111.0,
                        max_hold_hours=48, win_threshold=CRYPTO_THR)
    assert v["direction"] == "LONG"
