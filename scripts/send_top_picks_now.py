#!/usr/bin/env python3
"""
Send top picks to Discord channels immediately.
Run this to manually trigger picks sending.

Hardened behavior:
- Uses symbol-level consensus (one pick per symbol)
- Preserves consensus metadata (agreeing systems, consensus score)
- Never force-sends to #master-picks; routing gates decide
"""

import sys
import json
from datetime import datetime, timezone
sys.path.insert(0, '.')

from signal_aggregator.picks_router import PicksRouter

# Import portfolio circuit breaker for pre-send gate
try:
    from risk_management.portfolio_circuit_breaker import PortfolioCircuitBreaker
    _CB_AVAILABLE = True
except ImportError:
    _CB_AVAILABLE = False


def _check_circuit_breaker_pre_send():
    """
    Check circuit breaker before sending any picks.

    Returns (level, reasons) where level is one of GREEN/YELLOW/RED/HALT.
    Falls back to ("GREEN", []) when the breaker is unavailable so sending
    proceeds normally.
    """
    if not _CB_AVAILABLE:
        return "GREEN", []
    try:
        from pathlib import Path
        tracker_path = Path("signal_aggregator/data/master_picks_tracker.json")
        equity_curve = []
        if tracker_path.exists():
            with open(tracker_path) as f:
                data = json.load(f)
            closed = [
                p for p in data.get("active_picks", []) + data.get("closed_picks", [])
                if p.get("status") == "closed" and p.get("pnl_percent") is not None
            ]
            closed.sort(key=lambda p: p.get("exit_time") or "")
            equity = 100.0
            equity_curve = [equity]
            for pick in closed:
                pnl_pct = float(pick["pnl_percent"]) / 100.0
                equity = equity * (1.0 + pnl_pct)
                equity_curve.append(round(equity, 4))

        breaker = PortfolioCircuitBreaker(portfolio_value=100.0)
        status = breaker.check(equity_curve)
        return status.level, status.reasons
    except Exception as e:
        print(f"[circuit-breaker] Check failed ({e}), proceeding with GREEN default")
        return "GREEN", []


def load_consensus_signals():
    """Load signals from consensus output."""
    try:
        with open('signal_aggregator/data/consensus_output.json') as f:
            data = json.load(f)

        signals = []
        for symbol, consensus in data.get('signals', {}).items():
            raw_signals = consensus.get('signals', [])
            if not raw_signals:
                continue

            direction = str(consensus.get('direction', 'NEUTRAL')).upper()
            directional = [
                s for s in raw_signals
                if str(s.get('direction', '')).upper() == direction
            ]
            pool = directional or raw_signals
            best = max(pool, key=lambda x: x.get('confidence', 0))

            agreeing_systems = consensus.get('agreeing_systems', [])
            if not isinstance(agreeing_systems, list):
                agreeing_systems = []
            unique_systems = sorted(
                {str(s).strip() for s in agreeing_systems if s}
                or {str(s.get('system', 'unknown')).strip() for s in pool}
            )

            total_systems = consensus.get('total_systems', len(unique_systems))
            try:
                total_systems = max(1, int(total_systems))
            except Exception:
                total_systems = max(1, len(unique_systems))

            consensus_score = consensus.get('consensus_score')
            if consensus_score is None:
                conf = float(best.get('confidence', 0))
                consensus_score = (len(unique_systems) / total_systems) * conf

            signals.append({
                'symbol': best.get('symbol', symbol),
                'direction': direction,
                'confidence': best.get('confidence', 0.5),
                'system': best.get('system', 'consensus'),
                'entry_price': best.get('entry_price'),
                'tp_price': best.get('tp_price'),
                'sl_price': best.get('sl_price'),
                'timeframe': best.get('timeframe', '1h'),
                'quality_score': best.get('quality_score', 0),
                'consensus_score': consensus_score,
                'consensus_count': len(unique_systems),
                'total_systems': total_systems,
                'agreeing_systems': unique_systems,
                'systems': unique_systems,
            })

        # Sort by joint confidence (consensus quality first, then confidence)
        signals.sort(
            key=lambda x: (x.get('consensus_score', 0), x.get('confidence', 0)),
            reverse=True,
        )
        return signals
    except Exception as e:
        print(f"Error loading consensus: {e}")
        return []


# Maximum signal age in seconds (must match picks_router.SIGNAL_FRESHNESS_MAX_SECONDS)
SIGNAL_FRESHNESS_MAX_SECONDS = 900  # 15 minutes


def _compute_rr(signal: dict) -> float | None:
    """Return risk:reward ratio or None if not computable."""
    entry = signal.get('entry_price')
    tp = signal.get('tp_price')
    sl = signal.get('sl_price')
    if not all([entry, tp, sl]):
        return None
    risk = abs(entry - sl)
    reward = abs(tp - entry)
    if risk <= 0:
        return None
    return reward / risk


def _is_fresh(signal: dict) -> bool:
    """Return True if signal timestamp is within freshness window."""
    ts_raw = signal.get('timestamp')
    if ts_raw is None:
        return True  # no timestamp -> assume fresh
    try:
        if isinstance(ts_raw, (int, float)):
            sig_time = datetime.fromtimestamp(ts_raw, tz=timezone.utc)
        else:
            ts_str = str(ts_raw)
            if ts_str.endswith('Z'):
                ts_str = ts_str[:-1] + '+00:00'
            sig_time = datetime.fromisoformat(ts_str)
            if sig_time.tzinfo is None:
                sig_time = sig_time.replace(tzinfo=timezone.utc)
        age = (datetime.now(tz=timezone.utc) - sig_time).total_seconds()
        return age <= SIGNAL_FRESHNESS_MAX_SECONDS
    except Exception:
        return True  # unparseable -> assume fresh


def _apply_safety_filters(signals: list[dict]) -> list[dict]:
    """
    Apply safety filters before sending signals to Discord.

    Filters:
    - RR sanity: skip signals with risk_reward < 1.0
    - Freshness: skip signals older than 15 minutes
    """
    filtered = []
    skipped_rr = 0
    skipped_stale = 0

    for sig in signals:
        # Freshness check
        if not _is_fresh(sig):
            skipped_stale += 1
            continue

        # RR sanity check (only when TP/SL are available)
        rr = _compute_rr(sig)
        if rr is not None and rr < 1.0:
            skipped_rr += 1
            continue

        filtered.append(sig)

    total_skipped = skipped_rr + skipped_stale
    if total_skipped > 0:
        print(
            f"Safety filters: {total_skipped} signals removed "
            f"(stale={skipped_stale}, bad_rr={skipped_rr}), "
            f"{len(filtered)} remaining"
        )

    return filtered


def send_top_picks():
    """Send top picks to Discord."""
    # --- Circuit breaker pre-send gate ---
    cb_level, cb_reasons = _check_circuit_breaker_pre_send()
    if cb_level in ("RED", "HALT"):
        reason_str = ", ".join(cb_reasons) if cb_reasons else "drawdown/volatility threshold exceeded"
        print(
            f"\n[CIRCUIT BREAKER {cb_level}] Sending BLOCKED. Reasons: {reason_str}\n"
            f"No picks will be sent to Discord until the portfolio recovers."
        )
        return
    if cb_level == "YELLOW":
        reason_str = ", ".join(cb_reasons) if cb_reasons else "elevated drawdown/volatility"
        print(f"[CIRCUIT BREAKER YELLOW] Caution: {reason_str}. Max picks reduced by 50%.")

    router = PicksRouter()

    signals = load_consensus_signals()
    if not signals:
        print("No signals found!")
        return

    # Apply safety filters before sending
    signals = _apply_safety_filters(signals)
    if not signals:
        print("All signals filtered out by safety checks!")
        return

    print(f"Loaded {len(signals)} signals (post-filter)")

    # Show top 10
    print("\n=== TOP 10 SIGNALS ===")
    for i, sig in enumerate(signals[:10], 1):
        channel = router.route_signal(sig)
        print(
            f"{i}. {sig['symbol']} {sig['direction']} "
            f"(conf: {sig['confidence']:.1%}, "
            f"consensus: {sig.get('consensus_count', 1)}/{sig.get('total_systems', 1)})"
            f" -> #{channel}"
        )

    print(f"\n=== SENDING TO DISCORD ===")
    # YELLOW circuit breaker: cut max picks per channel by 50%
    if cb_level == "YELLOW":
        max_master = 2
        max_fresh = 5
    else:
        max_master = 5
        max_fresh = 10
    sent = {"master_picks": 0, "freshpicks": 0, "sandbox": 0, "failed": 0}

    for sig in signals:
        channel = router.route_signal(sig)
        if channel == "sandbox":
            sent["sandbox"] += 1
            continue
        if channel == "master_picks" and sent["master_picks"] >= max_master:
            continue
        if channel == "freshpicks" and sent["freshpicks"] >= max_fresh:
            continue

        success = router.send_signal(sig, channel)
        if success:
            sent[channel] += 1
            print(f"  [OK] {sig['symbol']} to #{channel}")
        else:
            sent["failed"] += 1
            print(f"  [FAIL] {sig['symbol']} to #{channel}")

    print("\nSummary:")
    print(f"  master_picks sent: {sent['master_picks']}")
    print(f"  freshpicks sent:   {sent['freshpicks']}")
    print(f"  sandbox skipped:   {sent['sandbox']}")
    print(f"  failed sends:      {sent['failed']}")

    print("\nDone!")


if __name__ == '__main__':
    send_top_picks()
