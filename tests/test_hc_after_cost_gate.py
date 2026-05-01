"""
tests/test_hc_after_cost_gate.py — B17

Tests for the after-cost shadow gate added to tools/hc_gates_python.py
and the after-cost field enrichment in audit_trail/dashboard_generator.py.
"""
import importlib
import os
import sys
import types
import unittest
from pathlib import Path

REPO = Path(__file__).parent.parent
sys.path.insert(0, str(REPO))


# ── Helpers ──────────────────────────────────────────────────────────────────

def _make_pick(**kwargs):
    defaults = {
        "symbol": "BTCUSDT",
        "direction": "LONG",
        "asset_class": "CRYPTO",
        "strat_fwd_wr": 60.0,
        "strat_fwd_trades": 30,
        "strat_fwd_expectancy": 0.50,
        "after_cost_net_per_trade": None,
        "wilson_lb_wr": None,
    }
    defaults.update(kwargs)
    return defaults


# ── Wilson lower bound (from dashboard_generator) ─────────────────────────

class TestWilsonLbWr(unittest.TestCase):

    def _call(self, fwd_wr_pct, fwd_trades):
        # Re-import to get fresh module state
        from audit_trail import dashboard_generator as dg
        return dg._wilson_lb_wr(fwd_wr_pct, fwd_trades)

    def test_returns_none_for_none_inputs(self):
        from audit_trail import dashboard_generator as dg
        self.assertIsNone(dg._wilson_lb_wr(None, 10))
        self.assertIsNone(dg._wilson_lb_wr(60.0, None))
        self.assertIsNone(dg._wilson_lb_wr(None, None))

    def test_zero_trades_returns_none(self):
        from audit_trail import dashboard_generator as dg
        self.assertIsNone(dg._wilson_lb_wr(60.0, 0))

    def test_100_wr_small_sample_lb_below_100(self):
        from audit_trail import dashboard_generator as dg
        lb = dg._wilson_lb_wr(100.0, 7)
        self.assertIsNotNone(lb)
        # Wilson LB on 7/7 is ~64.6% (0.646 in 0..1 scale)
        self.assertGreater(lb, 0.5)
        self.assertLess(lb, 1.0)

    def test_50_wr_large_sample_lb_near_50(self):
        from audit_trail import dashboard_generator as dg
        lb = dg._wilson_lb_wr(50.0, 200)
        self.assertIsNotNone(lb)
        # Should be close to 50% for large n
        self.assertGreater(lb, 0.40)
        self.assertLess(lb, 0.55)

    def test_result_in_0_to_1_range(self):
        from audit_trail import dashboard_generator as dg
        for wr in [0, 25, 50, 75, 100]:
            for n in [1, 5, 10, 50, 100]:
                lb = dg._wilson_lb_wr(float(wr), n)
                if lb is not None:
                    self.assertGreaterEqual(lb, 0.0, f"wr={wr} n={n}")
                    self.assertLessEqual(lb, 1.0, f"wr={wr} n={n}")


# ── _enrich_picks_with_after_cost_fields ──────────────────────────────────

class TestEnrichAfterCostFields(unittest.TestCase):

    def setUp(self):
        from audit_trail import dashboard_generator as dg
        self.dg = dg

    def test_crypto_after_cost_computed(self):
        pick = _make_pick(asset_class="CRYPTO", strat_fwd_expectancy=0.80)
        self.dg._enrich_picks_with_after_cost_fields([pick])
        # CRYPTO cost is 0.30%, so net = 0.80 - 0.30 = 0.50
        self.assertAlmostEqual(pick["after_cost_net_per_trade"], 0.50, places=3)

    def test_equity_after_cost_computed(self):
        pick = _make_pick(asset_class="EQUITY", strat_fwd_expectancy=0.15)
        self.dg._enrich_picks_with_after_cost_fields([pick])
        # EQUITY cost is 0.10%, so net = 0.15 - 0.10 = 0.05
        self.assertAlmostEqual(pick["after_cost_net_per_trade"], 0.05, places=3)

    def test_none_expectancy_gives_none_after_cost(self):
        pick = _make_pick(asset_class="CRYPTO", strat_fwd_expectancy=None)
        self.dg._enrich_picks_with_after_cost_fields([pick])
        self.assertIsNone(pick["after_cost_net_per_trade"])

    def test_wilson_lb_stamped(self):
        pick = _make_pick(strat_fwd_wr=60.0, strat_fwd_trades=30)
        self.dg._enrich_picks_with_after_cost_fields([pick])
        self.assertIsNotNone(pick["wilson_lb_wr"])
        self.assertGreater(pick["wilson_lb_wr"], 0.0)
        self.assertLess(pick["wilson_lb_wr"], 1.0)

    def test_after_cost_negative_when_cost_exceeds_expectancy(self):
        pick = _make_pick(asset_class="CRYPTO", strat_fwd_expectancy=0.10)
        self.dg._enrich_picks_with_after_cost_fields([pick])
        # 0.10 - 0.30 = -0.20
        self.assertLess(pick["after_cost_net_per_trade"], 0)

    def test_unknown_asset_class_uses_fallback(self):
        pick = _make_pick(asset_class="UNKNOWN_XYZ", strat_fwd_expectancy=0.25)
        self.dg._enrich_picks_with_after_cost_fields([pick])
        # Should not raise; fallback cost applies
        self.assertIsNotNone(pick["after_cost_net_per_trade"])

    def test_enriches_multiple_picks(self):
        picks = [
            _make_pick(asset_class="CRYPTO", strat_fwd_expectancy=1.0),
            _make_pick(asset_class="EQUITY", strat_fwd_expectancy=0.5),
            _make_pick(asset_class="FOREX", strat_fwd_expectancy=0.05),
        ]
        self.dg._enrich_picks_with_after_cost_fields(picks)
        for p in picks:
            # All should have the field stamped
            self.assertIn("after_cost_net_per_trade", p)
            self.assertIn("wilson_lb_wr", p)


# ── HC after-cost shadow gate ─────────────────────────────────────────────

class TestAfterCostGate(unittest.TestCase):

    def _reload_with_flag(self, enabled: bool):
        """Reload hc_gates_python with the env flag set."""
        os.environ["HC_AFTER_COST_GATE_ENABLED"] = "1" if enabled else "0"
        import tools.hc_gates_python as m
        # Force re-evaluation of the module-level flag
        m._HC_AFTER_COST_ENABLED = enabled
        return m

    def test_gate_disabled_by_default(self):
        os.environ.pop("HC_AFTER_COST_GATE_ENABLED", None)
        import importlib
        import tools.hc_gates_python as m
        importlib.reload(m)
        self.assertFalse(m._HC_AFTER_COST_ENABLED)

    def test_after_cost_gate_passes_when_positive(self):
        import tools.hc_gates_python as m
        pick = _make_pick(after_cost_net_per_trade=0.50, wilson_lb_wr=0.55)
        self.assertTrue(m._after_cost_gate_passes(pick))

    def test_after_cost_gate_fails_when_negative_net(self):
        import tools.hc_gates_python as m
        pick = _make_pick(after_cost_net_per_trade=-0.10, wilson_lb_wr=0.55)
        self.assertFalse(m._after_cost_gate_passes(pick))

    def test_after_cost_gate_fails_when_low_wilson_lb(self):
        import tools.hc_gates_python as m
        pick = _make_pick(after_cost_net_per_trade=0.50, wilson_lb_wr=0.30)
        self.assertFalse(m._after_cost_gate_passes(pick))

    def test_after_cost_gate_allows_through_when_no_data(self):
        import tools.hc_gates_python as m
        # No after_cost fields → don't penalise (new strategy with no history)
        pick = _make_pick(after_cost_net_per_trade=None, wilson_lb_wr=None)
        self.assertTrue(m._after_cost_gate_passes(pick))

    def test_after_cost_zero_net_fails(self):
        import tools.hc_gates_python as m
        pick = _make_pick(after_cost_net_per_trade=0.0, wilson_lb_wr=0.55)
        self.assertFalse(m._after_cost_gate_passes(pick))


# ── _build_honest_readout_summary ─────────────────────────────────────────

class TestHonestReadoutSummary(unittest.TestCase):

    def setUp(self):
        from audit_trail import dashboard_generator as dg
        self.dg = dg

    def _closed_pick(self, asset_class, pnl_pct, closed_at=None):
        return {
            "asset_class": asset_class,
            "pnl_pct": pnl_pct,
            "closed_at": closed_at or "2026-05-01T10:00:00Z",
        }

    def test_profitable_class_shows_profitable_verdict(self):
        closed = [self._closed_pick("EQUITY", 1.5) for _ in range(10)]
        result = self.dg._build_honest_readout_summary([], closed)
        self.assertIn("EQUITY", result)
        eq = result["EQUITY"]
        self.assertIsNotNone(eq)
        # 10 × 1.5% paper - 10 × 0.10% cost = 15 - 1 = +14%
        self.assertEqual(eq["verdict"], "profitable")

    def test_losing_class_shows_loss_verdict(self):
        closed = [self._closed_pick("CRYPTO", -1.0) for _ in range(10)]
        result = self.dg._build_honest_readout_summary([], closed)
        self.assertIn("CRYPTO", result)
        cr = result["CRYPTO"]
        self.assertIsNotNone(cr)
        self.assertEqual(cr["verdict"], "loss")

    def test_empty_class_returns_none(self):
        result = self.dg._build_honest_readout_summary([], [])
        # All classes with no data should be None
        for cls in ["CRYPTO", "EQUITY", "FOREX"]:
            self.assertIsNone(result.get(cls))

    def test_schema_completeness(self):
        closed = [self._closed_pick("FOREX", 0.5) for _ in range(5)]
        result = self.dg._build_honest_readout_summary([], closed)
        fx = result.get("FOREX")
        self.assertIsNotNone(fx)
        for key in ["n", "win_rate", "paper_sum_pct", "cost_deducted_pct", "after_cost_sum_pct", "verdict"]:
            self.assertIn(key, fx, f"missing key: {key}")

    def test_correct_cost_deduction(self):
        closed = [self._closed_pick("COMMODITY", 1.0) for _ in range(4)]
        result = self.dg._build_honest_readout_summary([], closed)
        cm = result.get("COMMODITY")
        self.assertIsNotNone(cm)
        # 4 × 1.0% paper = 4.0%; cost = 4 × 0.15% = 0.60%; net = 3.40%
        self.assertAlmostEqual(cm["paper_sum_pct"], 4.0, places=1)
        self.assertAlmostEqual(cm["cost_deducted_pct"], 0.60, places=2)
        self.assertAlmostEqual(cm["after_cost_sum_pct"], 3.40, places=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
