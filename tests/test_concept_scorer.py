"""Tests for alpha_engine.concept_scorer (B5 — Cursor Phase 3).

Covers:
  - Shadow flag gate: returns pts=0 when CONCEPT_SCORING_SHADOW=0 (default)
  - All 8 concept families produce pts in [-3, +3]
  - Skyrocket / tradingagents forward-test gate (n<30 → gated, n>=30 WR>=50% → pts)
  - long_term_value unconditional positive modifier
  - Negative modifiers (penny_stock, meme_coin, reverse_engineer)
  - Neutral families (standard, mercury2) return 0
  - Pick missing concept_family field handled gracefully
  - Pre/post score distribution check: shadow ON adds ≤3 pts vs shadow OFF
"""

import importlib.util
import os
import sys
import types

import pytest

# ---------------------------------------------------------------------------
# Direct import helpers that bypass alpha_engine/__init__.py (numpy dep)
# ---------------------------------------------------------------------------

_ROOT = os.path.join(os.path.dirname(__file__), "..")


def _import_direct(module_name: str, file_path: str) -> types.ModuleType:
    """Load a single .py file directly, bypassing package __init__.py."""
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _load_modules(concept_shadow: int):
    """(Re-)load concept_registry and concept_scorer with the given flag."""
    os.environ["CONCEPT_SCORING_SHADOW"] = str(concept_shadow)
    for key in list(sys.modules.keys()):
        if "concept_registry" in key or "concept_scorer" in key:
            sys.modules.pop(key, None)
    registry = _import_direct(
        "alpha_engine.concept_registry",
        os.path.join(_ROOT, "alpha_engine", "concept_registry.py"),
    )
    scorer = _import_direct(
        "alpha_engine.concept_scorer",
        os.path.join(_ROOT, "alpha_engine", "concept_scorer.py"),
    )
    return registry, scorer


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _pick(concept_family: str = "standard", strategy: str = "test_strat",
          forward_trades: int = 0, forward_wr: float = 0.0) -> dict:
    return {
        "concept_family": concept_family,
        "strategy": strategy,
        "forward_trades": forward_trades,
        "forward_wr": forward_wr,
    }


def _strategy_perf(strategy: str, closed: int, wr: float) -> dict:
    return {strategy: {"closed_picks": closed, "win_rate": wr}}


def _call(shadow: int, pick: dict, strategy_perf=None) -> dict:
    _, scorer = _load_modules(shadow)
    result = scorer.compute_concept_modifier(pick, strategy_perf)
    os.environ.pop("CONCEPT_SCORING_SHADOW", None)
    return result


# ---------------------------------------------------------------------------
# Shadow flag gate
# ---------------------------------------------------------------------------

def test_shadow_off_always_zero():
    """When CONCEPT_SCORING_SHADOW=0, pts must be 0 regardless of pick."""
    for family in ["skyrocket", "tradingagents", "long_term_value",
                   "penny_stock", "meme_coin", "mercury2", "reverse_engineer", "standard"]:
        result = _call(0, _pick(family))
        assert result["pts"] == 0, f"{family}: expected 0 pts when shadow OFF, got {result['pts']}"
        assert result["shadow_on"] is False


def test_shadow_off_is_noop_for_scoring():
    """Shadow-off result can be safely added to any score without effect."""
    score_before = 55
    result = _call(0, _pick("skyrocket"))
    score_after = score_before + result["pts"]
    assert score_after == score_before


# ---------------------------------------------------------------------------
# All families produce pts in [-3, +3]
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("family", [
    "skyrocket", "tradingagents", "long_term_value",
    "penny_stock", "meme_coin", "mercury2", "reverse_engineer", "standard",
])
def test_all_families_bounded(family):
    """All concept families must produce pts in [-3, +3]."""
    result = _call(1, _pick(family))
    assert -3 <= result["pts"] <= 3, (
        f"{family}: pts={result['pts']} out of bounds [-3, +3]"
    )
    assert isinstance(result["pts"], int)


# ---------------------------------------------------------------------------
# Skyrocket gating
# ---------------------------------------------------------------------------

def test_skyrocket_gated_when_n_low():
    """Skyrocket modifier is 0 when strategy has < 30 closed picks."""
    pick = _pick("skyrocket", strategy="skyrocket_detector")
    sp = _strategy_perf("skyrocket_detector", closed=10, wr=0.70)
    result = _call(1, pick, sp)
    assert result["pts"] == 0
    assert result["gated"] is True


def test_skyrocket_gated_when_wr_low():
    """Skyrocket modifier is 0 when WR < 50% even with n >= 30."""
    pick = _pick("skyrocket", strategy="skyrocket_detector")
    sp = _strategy_perf("skyrocket_detector", closed=35, wr=0.40)
    result = _call(1, pick, sp)
    assert result["pts"] == 0
    assert result["gated"] is True


def test_skyrocket_bonus_when_validated():
    """Skyrocket modifier is +3 when n >= 30 and WR >= 50%."""
    pick = _pick("skyrocket", strategy="skyrocket_detector")
    sp = _strategy_perf("skyrocket_detector", closed=30, wr=0.55)
    result = _call(1, pick, sp)
    assert result["pts"] == 3
    assert result["gated"] is False


def test_skyrocket_no_strategy_perf_stays_gated():
    """Skyrocket modifier is 0 when strategy_perf is None (unvalidated)."""
    pick = _pick("skyrocket", strategy="skyrocket_detector")
    result = _call(1, pick, strategy_perf=None)
    assert result["pts"] == 0
    assert result["gated"] is True


# ---------------------------------------------------------------------------
# TradingAgents gating
# ---------------------------------------------------------------------------

def test_tradingagents_gated_when_n_low():
    pick = _pick("tradingagents", strategy="tradingagents_consensus")
    sp = _strategy_perf("tradingagents_consensus", closed=5, wr=0.70)
    result = _call(1, pick, sp)
    assert result["pts"] == 0
    assert result["gated"] is True


def test_tradingagents_bonus_when_validated():
    pick = _pick("tradingagents", strategy="tradingagents_consensus")
    sp = _strategy_perf("tradingagents_consensus", closed=30, wr=0.60)
    result = _call(1, pick, sp)
    assert result["pts"] == 2
    assert result["gated"] is False


# ---------------------------------------------------------------------------
# Unconditional modifiers
# ---------------------------------------------------------------------------

def test_long_term_value_unconditional_positive():
    result = _call(1, _pick("long_term_value"))
    assert result["pts"] == 1
    assert result["gated"] is False


def test_penny_stock_unconditional_negative():
    result = _call(1, _pick("penny_stock"))
    assert result["pts"] == -1
    assert result["gated"] is False


def test_meme_coin_unconditional_negative():
    result = _call(1, _pick("meme_coin"))
    assert result["pts"] == -2
    assert result["gated"] is False


def test_reverse_engineer_unconditional_negative():
    result = _call(1, _pick("reverse_engineer"))
    assert result["pts"] == -1
    assert result["gated"] is False


def test_standard_zero():
    result = _call(1, _pick("standard"))
    assert result["pts"] == 0


def test_mercury2_zero():
    result = _call(1, _pick("mercury2"))
    assert result["pts"] == 0


# ---------------------------------------------------------------------------
# Robustness
# ---------------------------------------------------------------------------

def test_missing_concept_family_defaults_standard():
    """A pick without concept_family key should behave as standard."""
    pick = {"strategy": "unknown_strat"}
    result = _call(1, pick)
    assert result["pts"] == 0
    assert result["family"] == "standard"


def test_unknown_concept_family_defaults_standard():
    """An unknown concept_family value should fall back to standard."""
    pick = _pick("futuristic_ai_concept")
    result = _call(1, pick)
    assert result["pts"] == 0
    assert result["family"] == "standard"


def test_result_has_required_keys():
    """compute_concept_modifier always returns the required keys."""
    result = _call(0, _pick("skyrocket"))
    required = {"pts", "family", "gated", "reason", "shadow_on"}
    assert required.issubset(result.keys()), f"Missing keys: {required - result.keys()}"


# ---------------------------------------------------------------------------
# Pre/post score distribution check
# ---------------------------------------------------------------------------

def test_score_delta_bounded_across_families():
    """With shadow ON, score delta vs shadow OFF is in [-3, +3] for every family."""
    families = [
        "skyrocket", "tradingagents", "long_term_value",
        "penny_stock", "meme_coin", "mercury2", "reverse_engineer", "standard",
    ]
    for family in families:
        pick = _pick(family)
        off_pts = _call(0, pick)["pts"]
        on_pts = _call(1, pick)["pts"]
        delta = on_pts - off_pts
        assert -3 <= delta <= 3, (
            f"{family}: shadow delta={delta} out of allowed [-3, +3] range"
        )


# ---------------------------------------------------------------------------
# concept_gate_shadow_audit (quality_gates.py)
# ---------------------------------------------------------------------------

def test_concept_gate_shadow_audit_returns_dict():
    """concept_gate_shadow_audit returns a dict with required keys."""
    _load_modules(0)  # ensure shadow is off for default test
    try:
        spec = importlib.util.spec_from_file_location(
            "audit_trail.quality_gates",
            os.path.join(_ROOT, "audit_trail", "quality_gates.py"),
        )
        mod = importlib.util.module_from_spec(spec)
        sys.modules["audit_trail.quality_gates"] = mod
        spec.loader.exec_module(mod)
        result = mod.concept_gate_shadow_audit(
            {"concept_family": "skyrocket", "strategy": "x"}
        )
        required = {"concept_family", "concept_pts", "shadow_on", "gated", "reason"}
        assert required.issubset(result.keys())
        assert result["concept_pts"] == 0  # shadow OFF by default
    except (ImportError, ModuleNotFoundError):
        pytest.skip("quality_gates deps unavailable in test env")
