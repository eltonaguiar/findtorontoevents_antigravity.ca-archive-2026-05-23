"""Tests for alpha_engine.risk_policy_loader."""

import json
from pathlib import Path

from alpha_engine.risk_policy_loader import get_atr_stop_multiplier, load_risk_policy


def test_load_default_from_repo_file(tmp_path: Path) -> None:
    p = load_risk_policy()
    assert p["version"] == 1
    assert p["crypto"]["per_trade_cap_pct"] == 5
    assert p["hf_portfolio"]["atr_stop_multiplier"] == 2.0
    assert p["hf_portfolio"]["max_daily_var_pct_cap"] == 5


def test_load_missing_file_uses_fallback(tmp_path: Path) -> None:
    p = load_risk_policy(tmp_path / "nope.json")
    assert p["crypto"]["per_trade_cap_pct"] == 5


def test_load_custom_override(tmp_path: Path) -> None:
    f = tmp_path / "rp.json"
    f.write_text(
        json.dumps({"version": 2, "crypto": {"per_trade_cap_pct": 3}}),
        encoding="utf-8",
    )
    p = load_risk_policy(f)
    assert p["version"] == 2
    assert p["crypto"]["per_trade_cap_pct"] == 3
    assert p["crypto"]["max_equity_pct_per_symbol"] == 10


def test_atr_multiplier_helper(tmp_path: Path) -> None:
    assert get_atr_stop_multiplier() == 2.0
    f = tmp_path / "rp2.json"
    f.write_text(
        json.dumps({"hf_portfolio": {"atr_stop_multiplier": 2.5}}),
        encoding="utf-8",
    )
    assert abs(get_atr_stop_multiplier(load_risk_policy(f)) - 2.5) < 1e-9
