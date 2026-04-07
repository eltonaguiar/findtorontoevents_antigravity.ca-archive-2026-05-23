"""Tests for alpha_engine.conviction_stack."""

from alpha_engine.conviction_stack import (
    audit_smart_gate_institutional_fail,
    compute_conviction_score,
    fear_greed_loser_symbol_reject,
    institutional_filter_reason,
    load_conviction_stack_config,
)


def test_fear_greed_universe():
    assert fear_greed_loser_symbol_reject("st_fear_greed_contrarian", "UNIUSDT")
    assert not fear_greed_loser_symbol_reject("st_rsi_vol_bounce", "UNIUSDT")
    assert not fear_greed_loser_symbol_reject("st_fear_greed_contrarian", "DOTUSDT")


def test_institutional_disabled():
    cfg = load_conviction_stack_config()
    assert cfg.get("institutional_filter_enabled") is False
    assert (
        institutional_filter_reason(
            {"trust_tier": "BANNED"},
            rr=1.5,
            pick_mode="SWING",
            asset_class="crypto",
            now=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
            cfg=cfg,
        )
        is None
    )


def test_institutional_trust_block():
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    cfg = {
        "institutional_filter_enabled": True,
        "blocked_trust_tiers": ["BANNED"],
        "block_crypto_shorts": False,
        "block_scalp_mode": False,
        "reject_elite_above_max": False,
        "reject_rr_above_max": False,
        "min_forward_trades_for_wr_rule": 999,
        "reject_when_forward_wr_unknown": False,
        "require_buy_technical_verdict": False,
        "utc_reject_hours": [],
    }
    assert (
        institutional_filter_reason(
            {"trust_tier": "BANNED"},
            rr=1.5,
            pick_mode="SWING",
            asset_class="crypto",
            now=now,
            cfg=cfg,
        )
        == "inst_trust_tier_blocked"
    )


def test_audit_fear_greed_symbol_always():
    pick = {"strategy": "st_fear_greed_contrarian", "symbol": "UNIUSDT"}
    assert audit_smart_gate_institutional_fail(pick) == "fear_greed_loser_symbol"


def test_conviction_score_positive():
    pick = {
        "strategy": "st_fear_greed_contrarian",
        "symbol": "DOTUSDT",
        "direction": "LONG",
        "timeframe": "INTRADAY",
        "trust_tier": "PROVEN",
        "strat_fwd_wr": 60,
        "strat_fwd_trades": 50,
        "strat_fwd_pf": 2.0,
    }
    total, br = compute_conviction_score(pick, {"elite_score": 55})
    assert total >= 40
    assert br.get("trust", 0) >= 30
