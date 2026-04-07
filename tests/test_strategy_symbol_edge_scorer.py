"""Elite scorer: strategy×symbol edge separates DOT vs UNI on st_fear_greed_contrarian."""

from alpha_engine.elite_scorer import compute_elite_score


def test_fear_greed_dot_beats_uni_elite_with_registry():
    base = {
        "strategy": "st_fear_greed_contrarian",
        "source_system": "claude_gainer_st",
        "direction": "LONG",
        "confidence": 0.76,
        "forward_wr": 0.556,
        "forward_trades": 100,
        "asset_class": "crypto",
    }
    d = compute_elite_score({**base, "symbol": "DOTUSDT"})
    u = compute_elite_score({**base, "symbol": "UNIUSDT"})
    assert d["elite_score"] > u["elite_score"]
    assert d["elite_breakdown"].get("ml_score", 0) == 0
    assert d["elite_breakdown"].get("strategy_symbol_edge", 0) > 0
    assert u["elite_breakdown"].get("strategy_symbol_edge", 0) < 0
