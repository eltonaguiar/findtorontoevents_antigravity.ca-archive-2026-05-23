"""Tests for M-061: money_ready_verdict() unified edge verdict."""
import pytest
from unittest.mock import patch


def _make_picks(n_won, n_lost, asset_class="COMMODITY", strategy="test_strat",
                symbols=None, win_pnl=0.05, loss_pnl=-0.02):
    """Build synthetic picks. `symbols` round-robins so the default sample is
    diversified (no single-symbol concentration); pass a 1-element list to
    build a concentrated sample for the M-070 guard tests."""
    syms = symbols or ["AAA", "BBB", "CCC", "DDD", "EEE"]
    picks = []
    for i in range(n_won):
        picks.append({
            "strategy": strategy, "asset_class": asset_class,
            "status": "WON", "pnl_pct": win_pnl, "symbol": syms[i % len(syms)],
        })
    for i in range(n_lost):
        picks.append({
            "strategy": strategy, "asset_class": asset_class,
            "status": "LOST", "pnl_pct": loss_pnl, "symbol": syms[i % len(syms)],
        })
    return picks


class TestMoneyReadyVerdict:
    def test_insufficient_data_below_min_n(self):
        from alpha_engine.money_ready_verdict import money_ready_verdict, MIN_N_CLASS
        picks = _make_picks(10, 5, asset_class="BOND")
        with patch("alpha_engine.money_ready_verdict._load_picks", return_value=picks):
            with patch("alpha_engine.money_ready_verdict._load_blocked", return_value=set()):
                results = money_ready_verdict()
        assert results["BOND"]["verdict"] == "INSUFFICIENT_DATA"
        assert results["BOND"]["n_resolved"] == 15
        assert results["BOND"]["n_ok"] is False

    def test_not_ready_poor_wr(self):
        from alpha_engine.money_ready_verdict import money_ready_verdict
        picks = _make_picks(10, 90, asset_class="FOREX")
        with patch("alpha_engine.money_ready_verdict._load_picks", return_value=picks):
            with patch("alpha_engine.money_ready_verdict._load_blocked", return_value=set()):
                results = money_ready_verdict()
        assert results["FOREX"]["verdict"] in ("NOT_READY", "INSUFFICIENT_DATA")
        assert results["FOREX"]["wr"] < 0.50

    def test_money_ready_high_edge(self):
        from alpha_engine.money_ready_verdict import money_ready_verdict
        # High WR, high PF, sufficient n — should be MONEY_READY or at minimum WATCH
        picks = _make_picks(n_won=400, n_lost=100, asset_class="COMMODITY", strategy="cot_positioning")
        with patch("alpha_engine.money_ready_verdict._load_picks", return_value=picks):
            with patch("alpha_engine.money_ready_verdict._load_blocked", return_value=set()):
                results = money_ready_verdict()
        assert results["COMMODITY"]["wr"] == pytest.approx(0.80, abs=0.01)
        assert results["COMMODITY"]["pf"] > 1.5
        assert results["COMMODITY"]["verdict"] in ("MONEY_READY", "WATCH")

    def test_blocked_strategies_excluded(self):
        from alpha_engine.money_ready_verdict import money_ready_verdict
        picks = _make_picks(200, 50, strategy="bad_strat")
        with patch("alpha_engine.money_ready_verdict._load_picks", return_value=picks):
            with patch("alpha_engine.money_ready_verdict._load_blocked", return_value={"bad_strat"}):
                with patch("alpha_engine.money_ready_verdict._load_dashboard_health", return_value={}):
                    results = money_ready_verdict()
        assert "COMMODITY" not in results or results["COMMODITY"]["n_resolved"] == 0

    def test_asset_class_filter(self):
        from alpha_engine.money_ready_verdict import money_ready_verdict
        picks = (
            _make_picks(100, 50, asset_class="COMMODITY")
            + _make_picks(100, 50, asset_class="EQUITY")
        )
        with patch("alpha_engine.money_ready_verdict._load_picks", return_value=picks):
            with patch("alpha_engine.money_ready_verdict._load_blocked", return_value=set()):
                results = money_ready_verdict(asset_class="COMMODITY")
        assert "COMMODITY" in results
        assert "EQUITY" not in results

    def test_returns_expected_keys(self):
        from alpha_engine.money_ready_verdict import money_ready_verdict
        picks = _make_picks(60, 40, asset_class="ETF")
        with patch("alpha_engine.money_ready_verdict._load_picks", return_value=picks):
            with patch("alpha_engine.money_ready_verdict._load_blocked", return_value=set()):
                results = money_ready_verdict()
        r = results["ETF"]
        for key in ("n_resolved", "wr", "pf", "n_ok", "wr_ok", "pf_ok", "dsr_ok",
                    "pbo_ok", "spa_ok", "verdict", "top_symbol", "top_symbol_share",
                    "concentration_capped"):
            assert key in r, f"Missing key: {key}"
        assert r["verdict"] in ("MONEY_READY", "WATCH", "NOT_READY", "INSUFFICIENT_DATA")

    def test_m070_single_symbol_concentration_caps_to_watch(self):
        # M-070: a strong-edge class whose resolved picks are all ONE symbol
        # is a single-name bet — must be capped at WATCH, never MONEY_READY.
        from alpha_engine.money_ready_verdict import money_ready_verdict
        picks = _make_picks(400, 100, asset_class="COMMODITY",
                            strategy="cot_positioning", symbols=["CT=F"])
        with patch("alpha_engine.money_ready_verdict._load_picks", return_value=picks):
            with patch("alpha_engine.money_ready_verdict._load_blocked", return_value=set()):
                results = money_ready_verdict()
        r = results["COMMODITY"]
        assert r["top_symbol"] == "CT=F"
        assert r["top_symbol_share"] == pytest.approx(1.0, abs=0.01)
        assert r["concentration_capped"] is True
        assert r["verdict"] == "WATCH"  # NOT MONEY_READY despite strong edge

    def test_m070_diversified_symbols_allow_money_ready(self):
        # Same strong edge spread across 5 symbols — concentration guard does
        # not trip, so the class can reach MONEY_READY.
        from alpha_engine.money_ready_verdict import money_ready_verdict
        picks = _make_picks(400, 100, asset_class="COMMODITY",
                            strategy="cot_positioning")
        with patch("alpha_engine.money_ready_verdict._load_picks", return_value=picks):
            with patch("alpha_engine.money_ready_verdict._load_blocked", return_value=set()):
                results = money_ready_verdict()
        r = results["COMMODITY"]
        assert r["top_symbol_share"] <= 0.60
        assert r["concentration_capped"] is False
        assert r["verdict"] in ("MONEY_READY", "WATCH")

    def test_m076_dsr_nb_trials_passed_to_deflated_sharpe_ratio(self):
        # M-076: _dsr_gate() must pass nb_trials through to
        # deflated_sharpe_ratio() — not hardcode nb_trials=1.
        # This is the plumbing test: verify nb_trials reaches the
        # Bailey & Lopez de Prado formula, where higher nb_trials
        # increases the expected-max-SR penalty.
        from unittest.mock import patch
        from alpha_engine.money_ready_verdict import _dsr_gate

        returns = [0.001] * 100 + [-0.0005] * 50

        with patch("alpha_engine.deflated_sharpe.deflated_sharpe_ratio") as mock_dsr:
            mock_dsr.return_value = 0.95
            result = _dsr_gate(returns, nb_trials=14)

        # Verify deflated_sharpe_ratio was called with nb_trials=14
        call_kwargs = mock_dsr.call_args.kwargs
        assert call_kwargs["nb_trials"] == 14, (
            f"deflated_sharpe_ratio called with nb_trials="
            f"{call_kwargs.get('nb_trials')}, expected 14"
        )

        # Verify the old hardcoded nb_trials=1 is gone
        assert call_kwargs["nb_trials"] != 1, (
            "nb_trials=1 is the old bug — should use the parameter value"
        )

        # nb_trials should be reported in the output for audit trail
        assert result.get("nb_trials") == 14

    def test_m076_per_class_nb_trials_mapping(self):
        # M-076: Verify that money_ready_verdict() passes per-class
        # nb_trials to _dsr_gate via ASSET_CLASS_SOURCE_SYSTEMS.
        from alpha_engine.money_ready_verdict import (
            money_ready_verdict, ASSET_CLASS_SOURCE_SYSTEMS,
        )
        picks = []
        for ac, _nb in ASSET_CLASS_SOURCE_SYSTEMS.items():
            picks.extend(_make_picks(n_won=80, n_lost=20, asset_class=ac))

        with patch("alpha_engine.money_ready_verdict._load_picks", return_value=picks):
            with patch("alpha_engine.money_ready_verdict._load_blocked", return_value=set()):
                results = money_ready_verdict()

        for ac, expected_nb in ASSET_CLASS_SOURCE_SYSTEMS.items():
            assert ac in results, f"{ac} missing from verdict results"
            r = results[ac]
            actual_nb = r.get("details", {}).get("dsr", {}).get("nb_trials")
            assert actual_nb == expected_nb, (
                f"{ac}: expected nb_trials={expected_nb}, got {actual_nb}"
            )

        # Verify the known user-specified values are exact
        assert ASSET_CLASS_SOURCE_SYSTEMS["COMMODITY"] == 3
        assert ASSET_CLASS_SOURCE_SYSTEMS["CRYPTO"] == 14
        assert ASSET_CLASS_SOURCE_SYSTEMS["FOREX"] == 6

    def test_m069_slippage_flips_sub_cost_win_to_net_loss(self):
        # M-069: a "WON" pick whose gross edge is below the round-trip cost is
        # a real-money LOSS. COMMODITY round-trip = 12bp = 0.0012; a 7bp gross
        # "win" (0.0007) must count as a loss after slippage.
        from alpha_engine.money_ready_verdict import _class_stats
        picks = _make_picks(100, 0, asset_class="COMMODITY",
                            win_pnl=0.0007)  # 7bp gross "wins"
        stats = _class_stats(picks)
        # Every gross win is net-negative -> WR collapses to 0.
        assert stats["COMMODITY"]["wr"] == pytest.approx(0.0, abs=0.01)
