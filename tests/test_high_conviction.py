"""Unit tests for high‑conviction pick gating across asset classes.

The audit data files contain picks with an `asset_class` field.  These
tests load a small sample from each major asset class and verify that:
  * the field exists and matches the expected class,
  * the gating function `passes_high_conviction_pick` runs without error,
  * a synthetic pick with a high‑conviction tier (`S`, `A`, `B`) is accepted.

The tests are lightweight and do not depend on external services.
"""

import json
import pathlib

from tools.dashboard_hc_rules import passes_high_conviction_pick

# Helper to load a few picks from a JSON file
def load_sample_picks(file_path: pathlib.Path, max_items: int = 5):
    with file_path.open() as f:
        data = json.load(f)
    if isinstance(data, dict):
        for key in ("picks", "active_picks", "data"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
    if not isinstance(data, list):
        raise ValueError(f"Unexpected format in {file_path}")
    return data[:max_items]

# Mapping of asset class to a representative audit file
ASSET_CLASS_FILES = {
    "CRYPTO": pathlib.Path("audit_dashboard/data/hyrotrader_enhanced_picks.json"),
    "FOREX": pathlib.Path("audit_dashboard/data/forex_futures_picks.json"),
    "EQUITY": pathlib.Path("audit_dashboard/data/ueps_picks.json"),
    "COMMODITY": pathlib.Path("audit_dashboard/data/forex_futures_picks.json"),
    "FUTURES": pathlib.Path("audit_dashboard/data/forex_futures_picks.json"),
    "STOCKS": pathlib.Path("audit_dashboard/data/strong_signals.json"),
}

def test_asset_class_fields():
    for asset, file_path in ASSET_CLASS_FILES.items():
        picks = load_sample_picks(file_path)
        assert picks, f"No picks loaded from {file_path}"
        for p in picks:
            assert "asset_class" in p, "Missing asset_class"
            assert p["asset_class"].upper() == asset, f"Expected {asset}, got {p['asset_class']}"
            _ = passes_high_conviction_pick(p)

def test_synthetic_high_conviction_tiers():
    base = {
        "symbol": "TEST",
        "direction": "LONG",
        "confidence": 0.9,
        "wf_verdict": "PASS",
        "source_systems": ["sys1", "sys2", "sys3"],
        "hf_conviction_tier": "S",
    }
    for tier in ("S", "A", "B"):
        pick = dict(base)
        pick["hf_conviction_tier"] = tier
        assert passes_high_conviction_pick(pick), f"Tier {tier} should pass"
