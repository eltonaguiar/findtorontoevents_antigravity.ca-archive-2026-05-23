"""Mirror of dashboard passesHighConvictionPick v3 — keep aligned with hc_filter.js."""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_TOOLS = _ROOT / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

from dashboard_hc_rules import (  # noqa: E402
    filter_high_conviction_ordered,
    passes_high_conviction_pick,
)


def _base(**kwargs):
    d = {
        "symbol": "BTCUSDT",
        "asset_class": "CRYPTO",
        "strategy": "keltner",
        "trust_score": 6,
        "strat_fwd_wr": 0.55,
        "strat_fwd_trades": 10,
        "elite_score": 0,
        "trust_tier": "PROVEN",
        "direction": "LONG",
        "regime": "neutral",
        "confidence": 0.5,
        "score": 55,
    }
    d.update(kwargs)
    return d


def test_v3_proven_passes():
    assert passes_high_conviction_pick(_base(trust_tier="PROVEN"))


def test_sandbox_blocked():
    assert not passes_high_conviction_pick(_base(trust_tier="SANDBOX"))


def test_probation_blocked_matches_backend():
    assert not passes_high_conviction_pick(_base(trust_tier="PROBATION"))


def test_crypto_sym_strat():
    assert passes_high_conviction_pick(
        _base(
            symbol="DOTUSDT",
            strategy="st_fear_greed_contrarian_v1",
        )
    )


def test_equity_nvda_symbol():
    assert passes_high_conviction_pick(_base(symbol="NVDA", asset_class="EQUITY", strategy="x"))


def test_fwd_trades_gate():
    assert not passes_high_conviction_pick(_base(strat_fwd_trades=3, trust_tier="PROVEN"))


def test_score_floor():
    assert not passes_high_conviction_pick(_base(score=35, trust_tier="PROVEN"))


def test_short_bull_non_proven():
    assert not passes_high_conviction_pick(
        _base(direction="SHORT", regime="strong_bull", trust_tier="DEVELOPING")
    )


def test_wf_failing_blocked():
    assert not passes_high_conviction_pick(
        _base(wf_verdict="FAILING", trust_tier="PROVEN")
    )


def test_independent_groups_min_three(monkeypatch):
    import dashboard_hc_rules as mod

    base = mod.get_hc_gate_params()
    p = dict(base)
    p["independentGroupsMin"] = 3
    monkeypatch.setattr(mod, "get_hc_gate_params", lambda: p)
    assert mod.passes_high_conviction_pick(
        _base(
            source_systems="alpha_engine, luxalgo_filters, regime_terminal",
        )
    )
    assert not mod.passes_high_conviction_pick(
        _base(
            source_systems="alpha_engine, luxalgo_filters",
        )
    )


def test_stamped_tier_a_path_bypasses_gate8_when_contract_matches(monkeypatch):
    import dashboard_hc_rules as mod

    base = mod.get_hc_gate_params()
    p = dict(base)
    p["independentGroupsMin"] = 3
    p["tierSABypassIndependentConsensus"] = True
    monkeypatch.setattr(mod, "get_hc_gate_params", lambda: p)

    assert mod.passes_high_conviction_pick(
        _base(
            symbol="LINKUSDT",
            strategy="st_fear_greed_contrarian_v1",
            hf_conviction_tier="A",
            source_systems="alpha_engine",
        )
    )


def test_stamped_tier_b_path_still_requires_gate8_consensus(monkeypatch):
    import dashboard_hc_rules as mod

    base = mod.get_hc_gate_params()
    p = dict(base)
    p["independentGroupsMin"] = 3
    p["tierSABypassIndependentConsensus"] = True
    monkeypatch.setattr(mod, "get_hc_gate_params", lambda: p)

    assert not mod.passes_high_conviction_pick(
        _base(
            symbol="BTCUSDT",
            hf_conviction_tier="B",
            source_systems="alpha_engine",
        )
    )


def test_stamped_tier_b_bypass_reason_is_accepted_outside_legacy_contract():
    assert passes_high_conviction_pick(
        _base(
            symbol="ARBUSDT",
            hf_conviction_tier="B",
            hf_conviction_reasons=["bypass_tier_b_3of5_criteria_conf0.82"],
        )
    )


def test_gate9_correlation_registry():
    reg: dict[str, str] = {}
    eth = _base(symbol="ETHUSDT", trust_tier="PROVEN")
    sol = _base(symbol="SOLUSDT", trust_tier="PROVEN")
    assert passes_high_conviction_pick(eth, passed_registry=reg)
    reg["ETHUSDT"] = "LONG"
    assert not passes_high_conviction_pick(sol, passed_registry=reg)


def test_filter_ordered_matches_js_batch():
    rows = filter_high_conviction_ordered(
        [
            _base(symbol="ETHUSDT", trust_tier="PROVEN"),
            _base(symbol="SOLUSDT", trust_tier="PROVEN"),
        ]
    )
    assert len(rows) == 1
    assert rows[0]["symbol"] == "ETHUSDT"
