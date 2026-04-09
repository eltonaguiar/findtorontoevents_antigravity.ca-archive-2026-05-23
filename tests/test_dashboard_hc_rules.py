"""Mirror of dashboard passesHighConvictionPick — keep aligned with template.html."""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_TOOLS = _ROOT / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

from dashboard_hc_rules import passes_high_conviction_pick  # noqa: E402


def test_hf_tier_short_circuit():
    assert passes_high_conviction_pick({"symbol": "X", "hf_conviction_tier": "A"})


def test_crypto_sym_strat():
    assert passes_high_conviction_pick(
        {
            "symbol": "DOTUSDT",
            "asset_class": "CRYPTO",
            "strategy": "st_fear_greed_contrarian",
        }
    )


def test_crypto_trust_fwd():
    assert passes_high_conviction_pick(
        {
            "symbol": "ZZUSDT",
            "asset_class": "CRYPTO",
            "trust_score": 6,
            "strat_fwd_wr": 0.6,
        }
    )


def test_equity_score_path():
    assert passes_high_conviction_pick(
        {
            "symbol": "AAPL",
            "asset_class": "EQUITY",
            "score": 66,
            "trust_score": 4,
            "strat_fwd_wr": 0.1,
        }
    )


def test_empty_asset_defaults_crypto():
    assert passes_high_conviction_pick(
        {"symbol": "BTCUSDT", "strategy": "x", "trust_score": 6, "strat_fwd_wr": 0.6}
    )
