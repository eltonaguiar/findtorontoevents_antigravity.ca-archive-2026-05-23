"""Mercury2 P1/#7 — net-of-cost slippage gate contract.

Pins fields stamped by audit_trail/dashboard_generator.py:
  cost_bps, total_cost_pct, net_total_pnl_pct, net_avg_pnl_pct,
  net_promotion_pass.

Net values must be internally consistent: net_total + total_cost ≈ gross
total_pnl_pct. Shadow lifecycle state cannot coexist with
net_promotion_pass=False.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = REPO_ROOT / "audit_dashboard" / "data" / "dashboard_data.json"

REQUIRED = {
    "cost_bps", "total_cost_pct", "net_total_pnl_pct",
    "net_avg_pnl_pct", "net_promotion_pass",
}


def _load_payload():
    if not PAYLOAD.is_file():
        pytest.skip(f"dashboard_data.json absent at {PAYLOAD}")
    return json.loads(PAYLOAD.read_text(encoding="utf-8"))


def test_net_of_cost_fields_present():
    d = _load_payload()
    ach = d.get("performance", {}).get("asset_class_health") or {}
    if not ach:
        pytest.skip("asset_class_health empty")
    stamped = [ac for ac, c in ach.items() if isinstance(c, dict) and "cost_bps" in c]
    if not stamped:
        pytest.skip(
            "No card carries cost_bps yet. Will populate after the "
            "Mercury2 P1/#7 commit lands + one dashboard refresh runs."
        )
    for ac, card in ach.items():
        if not isinstance(card, dict):
            continue
        missing = REQUIRED - set(card.keys())
        assert not missing, f"{ac}: missing net-of-cost fields {sorted(missing)}"


def test_net_total_is_internally_consistent():
    d = _load_payload()
    ach = d.get("performance", {}).get("asset_class_health") or {}
    if not ach:
        pytest.skip("asset_class_health empty")
    if not any("cost_bps" in (c if isinstance(c, dict) else {}) for c in ach.values()):
        pytest.skip("net-of-cost not yet stamped")
    violations = []
    for ac, card in ach.items():
        if not isinstance(card, dict) or "cost_bps" not in card:
            continue
        gross = card.get("total_pnl_pct") or 0
        cost = card.get("total_cost_pct") or 0
        net = card.get("net_total_pnl_pct") or 0
        if abs((gross - cost) - net) > 0.01:
            violations.append(
                f"{ac}: gross={gross} - cost={cost} = {gross-cost} != net={net}"
            )
    assert not violations, "\n  ".join(violations)


def test_shadow_state_requires_net_positive():
    """If lifecycle_state is 'shadow', net_promotion_pass must be True."""
    d = _load_payload()
    ach = d.get("performance", {}).get("asset_class_health") or {}
    if not ach:
        pytest.skip("asset_class_health empty")
    if not any("lifecycle_state" in (c if isinstance(c, dict) else {}) for c in ach.values()):
        pytest.skip("lifecycle_state not stamped")
    if not any("cost_bps" in (c if isinstance(c, dict) else {}) for c in ach.values()):
        pytest.skip("net-of-cost not stamped")
    violations = []
    for ac, card in ach.items():
        if not isinstance(card, dict):
            continue
        if card.get("lifecycle_state") == "shadow" and not card.get("net_promotion_pass"):
            violations.append(
                f"{ac}: shadow state but net_promotion_pass=False "
                f"(net_total={card.get('net_total_pnl_pct')})"
            )
    assert not violations, "\n  ".join(violations)


def test_cost_bps_within_known_ranges():
    """Each class's cost_bps must match the Foolproof v2.1 table.
    Catches accidental drift on the cost table."""
    d = _load_payload()
    ach = d.get("performance", {}).get("asset_class_health") or {}
    if not ach:
        pytest.skip("asset_class_health empty")
    if not any("cost_bps" in (c if isinstance(c, dict) else {}) for c in ach.values()):
        pytest.skip("net-of-cost not yet stamped")
    expected = {
        "CRYPTO": 23.0, "MEME": 53.0, "FOREX": 3.0, "EQUITY": 3.0,
        "BOND": 5.0, "COMMODITY": 10.0, "FUTURES": 8.0, "ETF": 3.0,
        "INDEX_STOCK": 3.0,
    }
    violations = []
    for ac, card in ach.items():
        if not isinstance(card, dict) or "cost_bps" not in card:
            continue
        exp = expected.get(ac.upper())
        if exp is not None and abs(card["cost_bps"] - exp) > 0.01:
            violations.append(f"{ac}: cost_bps={card['cost_bps']} expected {exp}")
    assert not violations, "\n  ".join(violations)
