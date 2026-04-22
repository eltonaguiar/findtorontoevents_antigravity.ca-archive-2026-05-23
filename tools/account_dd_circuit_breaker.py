#!/usr/bin/env python3
"""Account-level drawdown circuit breaker (freqtrade-style).

Standalone tool — stdlib only. Watches a rolling-peak equity curve and
flips into a BLOCKED state when drawdown breaches `max_dd_pct`. After a
trip, no unblock signal is emitted until equity has recovered above the
prior peak AND `recovery_window_bars` have elapsed since the trip (cooldown).

State is persisted atomically (tmp + fsync + os.replace) to
`alpha_engine/data/circuit_breaker_state.json` so that the breaker survives
process restarts — essential because the circuit must stay latched on
even when the orchestrator is bounced.

This module is intentionally decoupled from the picks pipeline: callers
import `AccountDDCircuitBreaker` or shell out and consult
`get_breaker_status()` before emitting new picks. See
`docs/INTEGRATIONS_ACCOUNT_DD_BREAKER.md` for wiring guidance.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

# --- Paths ----------------------------------------------------------------
# Resolve repo root from this file's location: <repo>/tools/<this>.py
_THIS_FILE = Path(__file__).resolve()
_REPO_ROOT = _THIS_FILE.parent.parent
_DEFAULT_STATE_DIR = _REPO_ROOT / "alpha_engine" / "data"
_DEFAULT_STATE_PATH = _DEFAULT_STATE_DIR / "circuit_breaker_state.json"


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    """Atomically serialize `payload` as JSON to `path`.

    Writes to a sibling .tmp, fsync's, then os.replace's into place. This
    prevents readers from ever seeing a half-written state file if the
    process is killed mid-write.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    data = json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")
    # Write + fsync
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    try:
        os.write(fd, data)
        try:
            os.fsync(fd)
        except OSError:
            # Some platforms/filesystems don't support fsync on a fd — best effort.
            pass
    finally:
        os.close(fd)
    os.replace(str(tmp), str(path))


def _safe_read_json(path: Path) -> dict[str, Any]:
    """Read a JSON file; return {} on any error (corruption, missing, perms)."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            obj = json.load(fh)
        return obj if isinstance(obj, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}


class AccountDDCircuitBreaker:
    """Rolling-peak drawdown breaker with latched trip state + cooldown.

    Parameters
    ----------
    equity_curve:
        Optional list of equity values (oldest -> newest). If None, the
        breaker only has access to whatever was persisted last time; this
        is useful when you construct the breaker fresh in a process and
        then call update() externally.
    max_dd_pct:
        Drawdown threshold in PERCENT (positive float). E.g. 15.0 trips
        at -15% from rolling peak. freqtrade's MaxDrawdown protection
        defaults to 20% (see: freqtrade docs, Protections > MaxDrawdown).
    recovery_window_bars:
        Cooldown bars. `should_unblock()` stays False until this many
        `update()` calls (or equivalent `bars_since_trip` ticks) have
        elapsed past the trip AND current dd is back inside the band.
    state_path:
        Override for testing. Defaults to alpha_engine/data/circuit_breaker_state.json.
    """

    def __init__(
        self,
        equity_curve: list[float] | None = None,
        max_dd_pct: float = 15.0,
        recovery_window_bars: int = 24,
        state_path: Path | None = None,
    ) -> None:
        if max_dd_pct <= 0:
            raise ValueError("max_dd_pct must be > 0")
        if recovery_window_bars < 0:
            raise ValueError("recovery_window_bars must be >= 0")
        self.max_dd_pct = float(max_dd_pct)
        self.recovery_window_bars = int(recovery_window_bars)
        self.state_path = Path(state_path) if state_path else _DEFAULT_STATE_PATH

        # Load persisted state first (so restarts keep latched trip)
        persisted = _safe_read_json(self.state_path)
        self.peak: float = float(persisted.get("peak", 0.0))
        self.last_value: float = float(persisted.get("last_value", 0.0))
        self.last_tripped_at: float | None = persisted.get("last_tripped_at")
        self.bars_since_trip: int = int(persisted.get("bars_since_trip", 0))
        self.is_blocked: bool = bool(persisted.get("is_blocked", False))

        # Ingest provided curve on top of persisted state
        self._equity_curve: list[float] = list(equity_curve) if equity_curve else []
        if self._equity_curve:
            for v in self._equity_curve:
                self._ingest(float(v))
            self._persist()

    # --- Core compute -----------------------------------------------------
    def _ingest(self, v: float) -> None:
        """Advance the breaker one bar with new equity value `v`."""
        if v > self.peak:
            self.peak = v
        self.last_value = v
        # Bar counter only advances AFTER a trip has occurred
        if self.last_tripped_at is not None:
            self.bars_since_trip += 1
        # Check trip condition (latched: only set, never auto-cleared here)
        dd = self._dd_from(v)
        if dd > self.max_dd_pct and not self.is_blocked:
            self.is_blocked = True
            self.last_tripped_at = time.time()
            self.bars_since_trip = 0

    def _dd_from(self, v: float) -> float:
        if self.peak <= 0:
            return 0.0
        return max(0.0, (self.peak - v) / self.peak * 100.0)

    def update(self, equity_value: float) -> None:
        """Append a new equity observation and persist."""
        self._equity_curve.append(float(equity_value))
        self._ingest(float(equity_value))
        self._persist()

    def compute_current_dd(self) -> float:
        """Current % drawdown from the rolling peak (0.0 if at/above peak)."""
        return self._dd_from(self.last_value)

    def is_tripped(self) -> bool:
        """True if current_dd exceeds the threshold right now.

        Note: distinct from `is_blocked` — this is a live check against
        the threshold; `is_blocked` is the latched, persisted state.
        """
        return self.compute_current_dd() > self.max_dd_pct

    def should_unblock(self) -> bool:
        """True if we're blocked but dd has recovered AND cooldown elapsed.

        The unblock decision is intentionally a pure query — it does NOT
        mutate state. Call `clear_trip()` to actually flip `is_blocked`
        off once the caller is satisfied.
        """
        if not self.is_blocked:
            return False
        dd_ok = self.compute_current_dd() <= self.max_dd_pct
        cooldown_ok = self.bars_since_trip >= self.recovery_window_bars
        return dd_ok and cooldown_ok

    def clear_trip(self) -> None:
        """Explicitly lift the latch. Caller should check `should_unblock()` first."""
        self.is_blocked = False
        self.last_tripped_at = None
        self.bars_since_trip = 0
        self._persist()

    # --- Persistence ------------------------------------------------------
    def _persist(self) -> None:
        payload = {
            "peak": self.peak,
            "last_value": self.last_value,
            "last_tripped_at": self.last_tripped_at,
            "bars_since_trip": self.bars_since_trip,
            "is_blocked": self.is_blocked,
            "max_dd_pct": self.max_dd_pct,
            "recovery_window_bars": self.recovery_window_bars,
            "updated_at": time.time(),
        }
        _atomic_write_json(self.state_path, payload)

    # --- Public status API ------------------------------------------------
    def get_breaker_status(self) -> dict[str, Any]:
        return {
            "is_blocked": self.is_blocked,
            "current_dd_pct": round(self.compute_current_dd(), 4),
            "peak": self.peak,
            "last_value": self.last_value,
            "threshold": self.max_dd_pct,
            "last_tripped_at": self.last_tripped_at,
            "bars_since_trip": self.bars_since_trip,
            "should_unblock": self.should_unblock(),
        }


def get_breaker_status(state_path: Path | None = None) -> dict[str, Any]:
    """Module-level convenience: read latest persisted breaker status.

    Callers who only want to *check* the breaker (e.g. the HC filter
    precondition) should use this — it doesn't mutate or re-ingest the
    curve, just surfaces the last persisted state.
    """
    path = Path(state_path) if state_path else _DEFAULT_STATE_PATH
    persisted = _safe_read_json(path)
    if not persisted:
        return {
            "is_blocked": False,
            "current_dd_pct": 0.0,
            "peak": 0.0,
            "last_value": 0.0,
            "threshold": None,
            "last_tripped_at": None,
            "bars_since_trip": 0,
            "should_unblock": False,
            "note": "no state file — breaker is effectively open",
        }
    peak = float(persisted.get("peak", 0.0))
    last_value = float(persisted.get("last_value", 0.0))
    current_dd = 0.0 if peak <= 0 else max(0.0, (peak - last_value) / peak * 100.0)
    return {
        "is_blocked": bool(persisted.get("is_blocked", False)),
        "current_dd_pct": round(current_dd, 4),
        "peak": peak,
        "last_value": last_value,
        "threshold": persisted.get("max_dd_pct"),
        "last_tripped_at": persisted.get("last_tripped_at"),
        "bars_since_trip": int(persisted.get("bars_since_trip", 0)),
        "should_unblock": (
            bool(persisted.get("is_blocked", False))
            and current_dd <= float(persisted.get("max_dd_pct", 15.0))
            and int(persisted.get("bars_since_trip", 0))
            >= int(persisted.get("recovery_window_bars", 24))
        ),
    }


# -------------------------------------------------------------------------
# Smoke test
# -------------------------------------------------------------------------
def _run_smoke() -> int:
    """Run 4 scenarios and print a results table. Exit non-zero on failure."""
    import tempfile

    scenarios: list[tuple[str, list[float], float, int, dict[str, Any]]] = [
        # (name, curve, threshold, recovery_window, expected)
        (
            "a_no_dd",
            [10000, 10050, 10100, 10150, 10200],
            15.0,
            24,
            {"is_blocked": False, "tripped_any": False},
        ),
        (
            "b_minor_dd",
            [10000, 10100, 10200, 9500, 9180],  # peak 10200 -> 9180 = -10.0%
            15.0,
            24,
            {"is_blocked": False, "tripped_any": False},
        ),
        (
            "c_trip",
            [10000, 10100, 10200, 9500, 8160],  # peak 10200 -> 8160 = -20.0%
            15.0,
            24,
            {"is_blocked": True, "tripped_any": True},
        ),
        (
            "d_trip_then_recovery",
            # Trip at bar 4 (-20%), then 25 recovery bars back to peak ->
            # dd_ok AND cooldown elapsed => should_unblock True.
            [10000, 10100, 10200, 8160] + [8200 + i * 100 for i in range(25)],
            15.0,
            24,
            {"is_blocked": True, "should_unblock": True},
        ),
    ]

    rows: list[tuple[str, str, str, str, str, str]] = []
    all_pass = True

    for name, curve, thresh, window, expected in scenarios:
        # Isolate state per scenario with a temp file
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as tf:
            tmp_path = Path(tf.name)
        try:
            br = AccountDDCircuitBreaker(
                equity_curve=curve,
                max_dd_pct=thresh,
                recovery_window_bars=window,
                state_path=tmp_path,
            )
            status = br.get_breaker_status()
            # Assertions
            ok = True
            if "is_blocked" in expected:
                ok = ok and (status["is_blocked"] == expected["is_blocked"])
            if expected.get("tripped_any") is False:
                ok = ok and (status["last_tripped_at"] is None)
            if expected.get("tripped_any") is True:
                ok = ok and (status["last_tripped_at"] is not None)
            if "should_unblock" in expected:
                ok = ok and (status["should_unblock"] == expected["should_unblock"])

            rows.append(
                (
                    name,
                    f"{status['current_dd_pct']:.2f}%",
                    f"{status['peak']:.2f}",
                    str(status["is_blocked"]),
                    str(status["should_unblock"]),
                    "PASS" if ok else "FAIL",
                )
            )
            all_pass = all_pass and ok
        finally:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass

    # Print table
    hdr = ("scenario", "dd_now", "peak", "is_blocked", "should_unblock", "result")
    widths = [max(len(str(r[i])) for r in (rows + [hdr])) for i in range(len(hdr))]
    fmt = "  ".join("{:<" + str(w) + "}" for w in widths)
    print("=" * (sum(widths) + 2 * (len(hdr) - 1)))
    print("Account DD Circuit Breaker — Smoke Test")
    print("=" * (sum(widths) + 2 * (len(hdr) - 1)))
    print(fmt.format(*hdr))
    print("-" * (sum(widths) + 2 * (len(hdr) - 1)))
    for r in rows:
        print(fmt.format(*r))
    print("-" * (sum(widths) + 2 * (len(hdr) - 1)))
    print(f"Overall: {'ALL PASS' if all_pass else 'FAILURES DETECTED'}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(_run_smoke())
