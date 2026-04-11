from audit_trail.empirical_bayes_scorer import _apply_net_loser_cap


def test_no_cap_on_profitable_strategy():
    capped, reason = _apply_net_loser_cap(85.0, forward_wr=0.6, avg_pnl_pct=0.02)
    assert capped == 85.0
    assert reason is None


def test_cap_at_50_when_avg_pnl_below_minus_1pct():
    capped, reason = _apply_net_loser_cap(94.0, forward_wr=0.7, avg_pnl_pct=-0.0264)
    assert capped == 50.0
    assert reason is not None
    assert "net_loser" in reason


def test_cap_at_60_when_asymmetric_loss():
    # WR positive but avg pnl slightly negative (winners small, losers big)
    capped, reason = _apply_net_loser_cap(82.0, forward_wr=0.65, avg_pnl_pct=-0.005)
    assert capped == 60.0
    assert reason is not None
    assert "asymmetric_loss" in reason


def test_no_cap_when_score_already_below_threshold():
    # Score 45 < 50, no cap applies
    capped, reason = _apply_net_loser_cap(45.0, forward_wr=0.6, avg_pnl_pct=-0.02)
    assert capped == 45.0
    assert reason is None  # not capped because already below


def test_handles_none_inputs_gracefully():
    capped, reason = _apply_net_loser_cap(80.0, forward_wr=None, avg_pnl_pct=None)
    assert capped == 80.0
    assert reason is None


def test_handles_zero_avg_pnl():
    # WR=0.7 but avg_pnl=0 exactly (should NOT cap)
    capped, reason = _apply_net_loser_cap(85.0, forward_wr=0.7, avg_pnl_pct=0.0)
    assert capped == 85.0
    assert reason is None
