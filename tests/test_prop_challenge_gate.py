"""Tests for alpha_engine.prop_challenge_gate."""
from __future__ import annotations

import pytest

from alpha_engine.prop_challenge_gate import prop_challenge_gate, GateResult


@pytest.fixture
def challenge():
    return {
        "account_size_usdt": 5000,
        "max_daily_loss_usdt": 250,
        "max_overall_loss_usdt": 500,
        "hyro_max_risk_per_trade_usdt": 150,
        "recommended_conservative_risk_usdt": 37.5,
        "stop_loss_obligatory": True,
        "consistency_max_profit_day_phase1_usdt": 200,
        "consistency_max_profit_day_phase2_usdt": 100,
        "prohibited_strategy_keywords": [],
        "forbid_news_only_trading": False,
        "no_consistency_rule": False,
    }


@pytest.fixture
def healthy_state():
    return {
        "equity_usdt": 5000,
        "day_start_equity_usdt": 5000,
        "high_water_equity_usdt": 5000,
        "cumulative_pnl_usdt": 0,
        "eval_phase": 1,
        "today_realized_pnl_usdt": 0,
        "today_unrealized_pnl_usdt": 0,
    }


def _pick(**kw):
    base = {
        "id": "p1",
        "symbol": "BTCUSDT",
        "entry_price": 65000.0,
        "stop_loss": 64500.0,
        "direction": "LONG",
    }
    base.update(kw)
    return base


def test_accepts_healthy_pick(challenge, healthy_state):
    picks = [_pick(position_size_usdt=30.0)]
    result = prop_challenge_gate(picks, challenge, healthy_state)
    assert result.accepted_count == 1
    assert result.rejected_count == 0


def test_rejects_missing_stop_loss(challenge, healthy_state):
    picks = [_pick(stop_loss=None)]
    result = prop_challenge_gate(picks, challenge, healthy_state)
    assert result.accepted_count == 0
    assert result.rejected[0]["reason"] == "stop_loss_missing"


def test_rejects_over_conservative_risk_cap(challenge, healthy_state):
    picks = [_pick(position_size_usdt=50.0)]
    result = prop_challenge_gate(picks, challenge, healthy_state, conservative=True)
    assert result.accepted_count == 0
    assert result.rejected[0]["reason"] == "per_trade_risk_exceeded"
    assert result.breach_alerts[0]["key"] == "hyrotrader:breach:max_risk_per_trade"


def test_accepts_under_hyro_max_but_over_conservative(challenge, healthy_state):
    picks = [_pick(position_size_usdt=100.0)]
    result = prop_challenge_gate(picks, challenge, healthy_state, conservative=False)
    assert result.accepted_count == 1


def test_rejects_when_daily_dd_near_limit(challenge, healthy_state):
    healthy_state["today_realized_pnl_usdt"] = -230
    picks = [_pick(position_size_usdt=50.0)]
    result = prop_challenge_gate(picks, challenge, healthy_state, conservative=False)
    assert result.accepted_count == 0
    assert result.rejected[0]["reason"] == "daily_dd_would_exceed"


def test_rejects_when_overall_dd_near_limit(challenge, healthy_state):
    healthy_state["equity_usdt"] = 4520
    healthy_state["high_water_equity_usdt"] = 5000
    healthy_state["day_start_equity_usdt"] = 4520
    picks = [_pick(position_size_usdt=30.0)]
    result = prop_challenge_gate(picks, challenge, healthy_state)
    assert result.accepted_count == 0
    assert result.rejected[0]["reason"] == "overall_dd_would_exceed"


def test_rejects_consistency_rule_phase1(challenge, healthy_state):
    healthy_state["today_realized_pnl_usdt"] = 180
    healthy_state["eval_phase"] = 1
    picks = [_pick(position_size_usdt=30.0, expected_profit_usdt=50.0)]
    result = prop_challenge_gate(picks, challenge, healthy_state)
    assert result.accepted_count == 0
    assert result.rejected[0]["reason"] == "consistency_cap_would_exceed"


def test_summary_aggregates_rejections(challenge, healthy_state):
    picks = [
        _pick(id="good", position_size_usdt=30.0),
        _pick(id="no_sl", stop_loss=None),
        _pick(id="oversize", position_size_usdt=200.0),
    ]
    result = prop_challenge_gate(picks, challenge, healthy_state, conservative=False)
    summary = result.summary()
    assert summary["accepted_count"] == 1
    assert summary["rejected_count"] == 2
    assert summary["rejections_by_reason"]["stop_loss_missing"] == 1
    assert summary["rejections_by_reason"]["per_trade_risk_exceeded"] == 1


def test_rejects_prohibited_strategy_keyword(challenge, healthy_state):
    challenge["prohibited_strategy_keywords"] = ["martingale"]
    picks = [_pick(id="bad-strat", position_size_usdt=20.0, strategy="btc_martingale_ladder")]
    result = prop_challenge_gate(picks, challenge, healthy_state)
    assert result.accepted_count == 0
    assert result.rejected[0]["reason"] == "prohibited_strategy"


def test_rejects_news_only_when_profile_forbids(challenge, healthy_state):
    challenge["forbid_news_only_trading"] = True
    picks = [_pick(id="news-pick", position_size_usdt=20.0, news_driven=True)]
    result = prop_challenge_gate(picks, challenge, healthy_state)
    assert result.accepted_count == 0
    assert result.rejected[0]["reason"] == "news_only_forbidden"


def test_skips_consistency_when_firm_has_no_consistency_rule(challenge, healthy_state):
    challenge["no_consistency_rule"] = True
    healthy_state["today_realized_pnl_usdt"] = 190
    picks = [_pick(id="velo-style", position_size_usdt=20.0, expected_profit_usdt=100.0)]
    result = prop_challenge_gate(picks, challenge, healthy_state)
    assert result.accepted_count == 1
