#!/usr/bin/env python3
"""
Continuous Improvement Monitor
==============================

Reference style: hedge-fund risk desk plus SRE observability.

This module sits above the existing alpha_engine, copy_trader_intel,
and paper_trading subsystems. It consolidates open-position health,
realized performance, regime context, and benchmark lag into one
reporting loop without disabling strategies. Underperformers are routed
toward inverse or mutation workflows instead.

Usage:
    python alpha_engine/continuous_improvement_monitor.py
    python -m alpha_engine.continuous_improvement_monitor
    python -m alpha_engine.continuous_improvement_monitor --loop --interval-seconds 1200
    python -m alpha_engine.continuous_improvement_monitor --loop --interval-seconds 30
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
ALPHA_DIR = Path(__file__).resolve().parent
DATA_DIR = ALPHA_DIR / "data"

CONFIG_PATH = DATA_DIR / "continuous_improvement_config.json"
REPORT_PATH = DATA_DIR / "continuous_improvement_report.json"
REPORT_MD_PATH = DATA_DIR / "continuous_improvement_report.md"
HISTORY_PATH = DATA_DIR / "continuous_improvement_history.json"

PEER_INPUTS = {
    "alpha_engine": ROOT / "alpha_engine" / "data" / "active_picks.json",
    "copy_trader_intel": ROOT / "copy_trader_intel" / "data" / "active_picks.json",
    "paper_trading": ROOT / "paper_trading" / "data" / "active_picks.json",
}

PEER_STATUS_FILES = {
    "alpha_engine": ROOT / "alpha_engine" / "data" / "performance_snapshot.json",
    "copy_trader_intel": ROOT / "copy_trader_intel" / "data" / "portfolio_tracker.json",
    "paper_trading": ROOT / "paper_trading" / "data" / "performance.json",
}

BINANCE_BASES = [
    "https://api.binance.com",
    "https://api1.binance.com",
    "https://api2.binance.com",
    "https://api3.binance.com",
    "https://data-api.binance.vision",
    "https://api.binance.us",
]

SAFE_ACTIONS = {
    "refresh_pick_quality": [sys.executable, str(ROOT / "alpha_engine" / "pick_quality_monitor.py")],
    "refresh_portfolio_monitor": [sys.executable, str(ROOT / "alpha_engine" / "portfolio_monitor.py")],
    "refresh_kpis": [sys.executable, str(ROOT / "alpha_engine" / "kpi_monitor.py")],
}

MUTATION_ACTIONS = {
    "alpha_mutation_scan": [sys.executable, str(ROOT / "alpha_engine" / "mutation_forward_scanner.py")],
    "kimi_inverse_scan": [sys.executable, str(ROOT / "alpha_engine" / "kimi_inverse_scanner.py")],
    "copytrader_mutation_extract": [sys.executable, str(ROOT / "copy_trader_intel" / "copytrader_lesson_extractor.py")],
}


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now_utc().isoformat()


def _safe_float(value: Any, default: float | None = None) -> float | None:
    if value is None:
        return default
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(parsed) or math.isinf(parsed):
        return default
    return parsed


def _safe_int(value: Any, default: int = 0) -> int:
    parsed = _safe_float(value)
    if parsed is None:
        return default
    return int(parsed)


def _sanitize(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {key: _sanitize(val) for key, val in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(val) for val in obj]
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    return obj


def _load_json(path: Path, default: Any = None) -> Any:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return default


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(_sanitize(payload), handle, indent=2, ensure_ascii=False)


def _parse_timestamp(value: Any) -> datetime | None:
    if not value:
        return None
    text = str(value).strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    for fmt in (None, "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            if fmt is None:
                return datetime.fromisoformat(text)
            return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def _minutes_since(dt_value: datetime | None) -> float | None:
    if dt_value is None:
        return None
    if dt_value.tzinfo is None:
        dt_value = dt_value.replace(tzinfo=timezone.utc)
    return round((_now_utc() - dt_value).total_seconds() / 60.0, 2)


def _normalize_win_rate(value: Any) -> float | None:
    parsed = _safe_float(value)
    if parsed is None:
        return None
    if parsed <= 1.0:
        return round(parsed * 100.0, 2)
    return round(parsed, 2)


def _normalize_percent(value: Any) -> float | None:
    parsed = _safe_float(value)
    if parsed is None:
        return None
    if abs(parsed) <= 5.0:
        return round(parsed * 100.0, 4)
    return round(parsed, 4)


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    return round(statistics.median(values), 4)


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    defaults = {
        "history_limit": 720,
        "peer_stale_minutes": 45,
        "price_coverage_floor_pct": 80.0,
        "portfolio_drawdown_limit_pct": 8.0,
        "open_position_drawdown_limit_pct": 5.0,
        "directional_correctness_floor_pct": 45.0,
        "confidence_inversion_gap_pct": 10.0,
        "strategy_min_closed_trades": 5,
        "strategy_win_rate_floor_pct": 42.0,
        "strategy_profit_factor_floor": 1.0,
        "strategy_sharpe_floor": 0.5,
        "benchmark_alpha_floor_pct": 0.0,
        "regime_change_pnl_drop_pct": 1.5,
        "micro_cycle_seconds": 30,
        "full_cycle_seconds": 1200,
    }
    payload = _load_json(path, {}) or {}
    defaults.update(payload)
    return defaults


def classify_asset(symbol: str, category_hint: str = "", portfolio_type: str = "") -> str:
    sym = (symbol or "").upper().strip()
    category = (category_hint or "").lower()
    portfolio_type = (portfolio_type or "").lower()

    if category in {"forex", "fx"} or sym.endswith("=X"):
        return "forex"
    if category in {"commodity", "commodities"}:
        return "commodities"
    if sym.endswith("=F") or sym in {"GC=F", "SI=F", "HG=F", "ZC=F", "ZW=F", "ZS=F"}:
        return "commodities"
    if category in {"equity", "stock", "stocks", "etf"}:
        return "equities"
    if portfolio_type in {"macro", "technical", "verified", "correlation", "leap"} and not sym.endswith("USDT"):
        return "equities"
    if (
        category in {"crypto", "meme", "penny", "derivatives"}
        or sym.endswith("USDT")
        or sym.endswith("-USD")
        or sym.endswith("USD") and "=" not in sym and len(sym) <= 12
    ):
        return "crypto"
    return "equities"


def classify_monitor_bucket(raw_pick: dict[str, Any], asset_class: str) -> str:
    portfolio_type = (raw_pick.get("portfolio_type") or "").lower()
    source = (raw_pick.get("source") or "").lower()
    position_sizing = (raw_pick.get("position_sizing") or "").lower()
    category = (raw_pick.get("category") or "").lower()
    derivative_sources = {"hyperliquid", "bybit", "bitget", "bingx", "okx", "gmx", "dydx", "drift"}
    if (
        portfolio_type == "derivatives"
        or category == "derivatives"
        or position_sizing == "copy_trader"
        or _safe_float(raw_pick.get("max_safe_leverage")) is not None
        or source in derivative_sources
    ):
        return "derivatives"
    return asset_class


def normalize_direction(value: Any) -> str:
    text = str(value or "").upper().strip()
    if text in {"BUY", "LONG"}:
        return "LONG"
    if text in {"SELL", "SHORT"}:
        return "SHORT"
    return "LONG"


def confidence_bucket(confidence: float | None) -> str:
    if confidence is None:
        return "UNKNOWN"
    if confidence >= 0.80:
        return "HIGH"
    if confidence >= 0.65:
        return "MEDIUM"
    return "LOW"


def normalize_pick(raw_pick: dict[str, Any], peer_name: str) -> dict[str, Any] | None:
    symbol = str(raw_pick.get("symbol") or "").strip()
    entry_price = _safe_float(
        raw_pick.get("entry_price")
        or raw_pick.get("entryPrice")
        or raw_pick.get("original_trader_entry")
    )
    if not symbol or entry_price in (None, 0.0):
        return None

    current_price = _safe_float(raw_pick.get("current_price") or raw_pick.get("price") or raw_pick.get("exit_price"))
    confidence = _safe_float(
        raw_pick.get("confidence")
        or raw_pick.get("ml_score")
        or raw_pick.get("signalProbability")
    )
    if confidence is not None and confidence > 1.0:
        confidence = confidence / 100.0

    direction = normalize_direction(
        raw_pick.get("direction")
        or raw_pick.get("signal_type")
        or raw_pick.get("signal")
    )

    portfolio_type = str(raw_pick.get("portfolio_type") or "")
    category = str(raw_pick.get("category") or "")
    asset_class = classify_asset(symbol, category, portfolio_type)
    monitor_bucket = classify_monitor_bucket(raw_pick, asset_class)
    take_profit = _safe_float(
        raw_pick.get("take_profit")
        or raw_pick.get("tp")
        or raw_pick.get("targetPrice")
        or raw_pick.get("grossTargetPrice")
    )
    stop_loss = _safe_float(raw_pick.get("stop_loss") or raw_pick.get("sl") or raw_pick.get("stopPrice"))
