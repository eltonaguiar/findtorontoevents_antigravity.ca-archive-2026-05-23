from audit_trail.stamp_pick_quality import stamp_picks


def _base_pick():
    return {
        "strategy": "s1",
        "symbol": "AAPL",
        "entry_price": 100.0,
        "take_profit": 106.0,
        "stop_loss": 97.0,
        "direction": "LONG",
        "confidence": 0.85,
        "elite_score": 70,
    }


def test_dsr_negative_blocks_proven_promotion():
    p = _base_pick()
    p["dsr"] = -0.25
    stats = {"s1": {"n": 20, "wr": 0.70, "avg_pnl": 0.02}}
    summary = stamp_picks([p], stats, dry_run=True)
    assert p["trust_tier"] == "WATCH"
    assert "dsr_lt_zero" in p["trust_promotion_block_reason"]
    assert summary["dsr_promotions_blocked"] == 1


def test_dsr_non_negative_keeps_proven_promotion():
    p = _base_pick()
    p["dsr"] = 0.10
    stats = {"s1": {"n": 20, "wr": 0.70, "avg_pnl": 0.02}}
    summary = stamp_picks([p], stats, dry_run=True)
    assert p["trust_tier"] == "PROVEN"
    assert summary["dsr_promotions_blocked"] == 0

