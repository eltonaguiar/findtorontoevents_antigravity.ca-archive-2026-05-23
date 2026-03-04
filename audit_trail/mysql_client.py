"""
MySQL Audit Client — Fire-and-forget Discord audit logging to ejaguiar1_stocks.
================================================================================

Writes to:
  - at_discord_notifications  (every Discord send: picks, TP/SL hits, updates)
  - at_discord_gate_log       (every gate decision: pass/reject with reason)
  - consensus_tracked         (marks discord_sent=1 after successful post)

Design principles:
  - NEVER blocks Discord sends — all DB writes wrapped in try/except
  - Connection pooling via a singleton queue (reuses connections)
  - Exponential backoff on transient failures (max 2 retries)
  - Idempotent: UNIQUE index on (symbol, direction, event_type, created_at)

Usage:
    from audit_trail.mysql_client import log_discord_send, log_gate_decision

    # After Discord _post() succeeds:
    log_discord_send(pick_data, channel="consensus", event_type="PICK_POSTED")

    # Inside each gate check:
    log_gate_decision("BTCUSDT", "LONG", "alpha_engine", "rsi_2", "G2_CONFIDENCE",
                      "REJECT", "confidence 0.55 < 0.65", confidence=0.55)
"""

import json
import logging
import os
import queue
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

logger = logging.getLogger("audit_trail.mysql")

# ── Configuration ────────────────────────────────────────────────────────────

DB_HOST = os.getenv("AUDIT_DB_HOST", "mysql.50webs.com")
DB_PORT = int(os.getenv("AUDIT_DB_PORT", "3306"))
DB_USER = os.getenv("AUDIT_DB_USER", "ejaguiar1_stocks")
DB_PASS = os.getenv("AUDIT_DB_PASS", "stocks")
DB_NAME = os.getenv("AUDIT_DB_NAME", "ejaguiar1_stocks")

MAX_RETRIES = 2
RETRY_BASE_DELAY = 0.5  # seconds, doubles each retry
CONNECT_TIMEOUT = 10
POOL_SIZE = 3

# ── Connection Pool ──────────────────────────────────────────────────────────

_pool: queue.Queue = queue.Queue(maxsize=POOL_SIZE)
_pool_lock = threading.Lock()
_pool_initialized = False


def _ensure_pymysql():
    """Lazy-import pymysql, install if missing."""
    try:
        import pymysql
        return pymysql
    except ImportError:
        import subprocess, sys
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "pymysql"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        import pymysql
        return pymysql


def _create_connection():
    """Create a new pymysql connection."""
    pymysql = _ensure_pymysql()
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASS,
        database=DB_NAME,
        connect_timeout=CONNECT_TIMEOUT,
        read_timeout=10,
        write_timeout=10,
        charset="utf8mb4",
        autocommit=True,
    )


def _get_conn():
    """Get a connection from the pool (or create one)."""
    try:
        conn = _pool.get_nowait()
        # Verify connection is still alive
        try:
            conn.ping(reconnect=True)
            return conn
        except Exception:
            try:
                conn.close()
            except Exception:
                pass
    except queue.Empty:
        pass
    return _create_connection()


def _return_conn(conn):
    """Return a connection to the pool (or close if pool is full)."""
    try:
        _pool.put_nowait(conn)
    except queue.Full:
        try:
            conn.close()
        except Exception:
            pass


def _execute_with_retry(sql: str, params: tuple = (), retries: int = MAX_RETRIES) -> Optional[int]:
    """Execute SQL with retry and connection pooling. Returns rows affected or None."""
    for attempt in range(retries + 1):
        conn = None
        try:
            conn = _get_conn()
            cur = conn.cursor()
            cur.execute(sql, params)
            affected = cur.rowcount
            _return_conn(conn)
            return affected
        except Exception as e:
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass
            if attempt < retries:
                delay = RETRY_BASE_DELAY * (2 ** attempt)
                logger.warning(f"MySQL write failed (attempt {attempt + 1}/{retries + 1}): {e}. Retrying in {delay:.1f}s")
                time.sleep(delay)
            else:
                logger.error(f"MySQL write failed after {retries + 1} attempts: {e}")
                return None
    return None


# ── Helpers ──────────────────────────────────────────────────────────────────

def _derive_asset_class(symbol: str) -> str:
    """Derive asset class from symbol name."""
    s = symbol.upper().replace("-", "")
    forex_bases = {"EUR", "GBP", "JPY", "AUD", "NZD", "CAD", "CHF", "USD", "SEK", "NOK"}
    equity_syms = {"SPY", "QQQ", "IWM", "TLT", "GLD", "SLV", "COPX", "VIX", "DIA", "AAPL", "MSFT", "TSLA", "NVDA", "AMZN", "META", "GOOG"}
    memecoins = {"DOGE", "SHIB", "PEPE", "BONK", "FLOKI", "WIF", "BOME", "MEME", "TURBO", "BABYDOGE"}

    if any(s.startswith(e) for e in equity_syms) or s in equity_syms:
        return "EQUITY"
    for b in forex_bases:
        if s.startswith(b) and len(s) >= 6 and not s.endswith("USDT"):
            partner = s[3:6] if s.startswith(b) and len(b) == 3 else ""
            if partner in forex_bases:
                return "FOREX"
    for mc in memecoins:
        if mc in s:
            return "MEMECOIN"
    if s.endswith("USDT") or s.endswith("USD") or s.endswith("BTC"):
        return "CRYPTO"
    return "UNKNOWN"


def _json_dumps(obj: Any) -> Optional[str]:
    """Safe JSON serialization."""
    if obj is None:
        return None
    try:
        return json.dumps(obj, default=str, ensure_ascii=False)
    except Exception:
        return None


def _safe_float(val: Any) -> Optional[float]:
    """Convert to float safely, return None on failure."""
    if val is None:
        return None
    try:
        f = float(val)
        return None if f != f else f  # NaN → None
    except (ValueError, TypeError):
        return None


# ── Public API ───────────────────────────────────────────────────────────────

def log_discord_send(
    pick_data: Dict,
    channel: str,
    event_type: str = "PICK_POSTED",
    message_id: Optional[str] = None,
    webhook_name: Optional[str] = None,
    pnl_pct: Optional[float] = None,
    extra_payload: Optional[Dict] = None,
) -> Optional[int]:
    """
    Log a Discord send event to at_discord_notifications.

    Args:
        pick_data: Pick dict with symbol, direction, entry_price, etc.
        channel: Channel name (consensus, freshpicks, portfolio, sandbox, dna_master)
        event_type: PICK_POSTED, TP_HIT, SL_HIT, POSITION_UPDATE, REVERSAL, PORTFOLIO_SUMMARY
        message_id: Discord message ID (if available from API response)
        webhook_name: Env var name (DISCORD_WEBHOOK_URL, etc.)
        pnl_pct: Realized P/L for TP/SL events
        extra_payload: Additional context to store in payload JSON
    """
    symbol = pick_data.get("symbol", "UNKNOWN")
    direction = pick_data.get("direction", pick_data.get("signal", "LONG"))
    if isinstance(direction, str):
        direction = direction.upper()
        if direction in ("BUY",):
            direction = "LONG"
        elif direction in ("SELL",):
            direction = "SHORT"

    # Build payload: merge pick_data + extra
    payload = dict(pick_data)
    if extra_payload:
        payload.update(extra_payload)

    # Extract source_systems
    source_systems = pick_data.get("source_systems", pick_data.get("sources", []))
    if isinstance(source_systems, str):
        source_systems = [source_systems]

    sql = """
        INSERT IGNORE INTO at_discord_notifications
        (symbol, direction, entry_price, take_profit, stop_loss,
         confidence, agreement_count, source_systems, strategy,
         signal_tier, asset_class, discord_channel, discord_webhook,
         discord_message_id, event_type, pnl_pct, payload, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    now = datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    params = (
        symbol,
        direction,
        _safe_float(pick_data.get("entry_price", pick_data.get("entry", pick_data.get("price")))),
        _safe_float(pick_data.get("tp_price", pick_data.get("take_profit", pick_data.get("tp")))),
        _safe_float(pick_data.get("sl_price", pick_data.get("stop_loss", pick_data.get("sl")))),
        _safe_float(pick_data.get("confidence")),
        pick_data.get("agreement_count", pick_data.get("consensus_count")),
        _json_dumps(source_systems) if source_systems else None,
        pick_data.get("strategy", pick_data.get("strategy_name", pick_data.get("algorithm"))),
        pick_data.get("signal_tier", pick_data.get("tier")),
        _derive_asset_class(symbol),
        channel,
        webhook_name,
        message_id,
        event_type,
        _safe_float(pnl_pct),
        _json_dumps(payload),
        now,
    )

    return _execute_with_retry(sql, params)


def log_gate_decision(
    symbol: str,
    direction: str,
    system_name: str,
    strategy: Optional[str],
    gate_name: str,
    gate_result: str,
    reason: Optional[str] = None,
    confidence: Optional[float] = None,
    entry_price: Optional[float] = None,
) -> Optional[int]:
    """
    Log a gate decision (PASS or REJECT) to at_discord_gate_log.

    Args:
        symbol: e.g. "BTCUSDT"
        direction: "LONG" or "SHORT"
        system_name: Source system name
        strategy: Strategy/algorithm name
        gate_name: Gate identifier (G1_DEDUP, G2_CONFIDENCE, etc.)
        gate_result: "PASS" or "REJECT"
        reason: Human-readable reason string
        confidence: Pick confidence at time of gate check
        entry_price: Entry price at time of gate check
    """
    sql = """
        INSERT INTO at_discord_gate_log
        (symbol, direction, system_name, strategy, gate_name, gate_result,
         reason, confidence, entry_price, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    now = datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    params = (
        symbol,
        direction.upper() if direction else "LONG",
        system_name,
        strategy,
        gate_name,
        gate_result,
        reason[:255] if reason and len(reason) > 255 else reason,
        _safe_float(confidence),
        _safe_float(entry_price),
        now,
    )

    return _execute_with_retry(sql, params)


def mark_consensus_discord_sent(
    symbol: str,
    direction: str,
    channel: str = "consensus",
    message_id: Optional[str] = None,
) -> Optional[int]:
    """
    Mark a consensus_tracked row as sent to Discord.
    Uses WHERE discord_sent=0 to avoid race conditions.

    Returns rows affected (0 = already sent by another process, 1 = updated).
    """
    sql = """
        UPDATE consensus_tracked
        SET discord_sent = 1,
            discord_channel = %s,
            discord_message_id = %s,
            discord_sent_at = %s
        WHERE ticker = %s
          AND direction = %s
          AND discord_sent = 0
        ORDER BY created_at DESC
        LIMIT 1
    """
    now = datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    # Normalize symbol for consensus_tracked (uses ticker field, may not have USDT suffix)
    ticker = symbol.upper().replace("USDT", "").replace("-USD", "").replace("USD", "")

    params = (channel, message_id, now, ticker, direction.upper() if direction else "LONG")
    return _execute_with_retry(sql, params)


def is_healthy() -> bool:
    """Quick health check — can we reach MySQL?"""
    try:
        conn = _get_conn()
        conn.ping(reconnect=False)
        _return_conn(conn)
        return True
    except Exception:
        return False
