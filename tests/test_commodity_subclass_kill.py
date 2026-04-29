"""
Tests for the COMMODITY sub-class kill (Phase 2-D panel verdict 2026-04-29).

Per Phase 2-D COMMODITY panel
(reports/HFPA_PHASE-2-findings-COMMODITY-2026-04-29.md):

  - COMMODITY 7/7 BELOW Tier 3 all windows
  - Sub-class decomposition (verified locally against
    audit_dashboard/data/dashboard_data.json recent_closed):
      Metals  HG=F (copper):    n=168 WR 47.0% sum +6.64%  KEEP
      Metals  PL=F (platinum):  n=138 WR 44.9% sum +5.15%  KEEP
      Metals  GC=F (gold):      n= 91 WR 39.6% sum -0.52%  KILL (safety)
      Metals  SI=F (silver):    n=181 WR 44.2% sum -4.47%  KILL (6/7)
      Energy  CL=F (crude):     n=  6 WR 16.7% sum -5.25%  KILL (5/7)
      Soft    CT=F (cotton):    n= 12 WR  8.3% sum -8.41%  KILL
      Soft    KC=F (coffee):    n= 12 WR  8.3% sum -6.02%  KILL (7/7 agro)

Behavior: default-on; rollback via COMMODITY_SUBCLASS_KILL_DISABLED=1.
"""

import os
from datetime import datetime, timezone

import pytest

import audit_trail.quality_gates as qg
from audit_trail.quality_gates import (
    COMMODITY_BLACKLIST,
    passes_active_gate,
    passes_smart_gate,
)


def _commodity_pick(**overrides):
    """Build a COMMODITY pick that would otherwise pass the active gate."""
    pick = {
        "id": "com-1",
        "symbol": "HG=F",
        "asset_class": "COMMODITY",
        "source_system": "alpha_engine",
        "strategy": "alpha_engine_momo_v3",
        "status": "OPEN",
        "direction": "LONG",
        "entry_price": 4.50,
        "take_profit": 4.70,
        "stop_loss": 4.30,
        "score": 65,
        "elite_score": None,
        "trust_score": 6,
        "trust_label": "MODERATE",
        "trust_tier": "RELIABLE",
        "confidence": 0.85,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_tier": "PROVEN",
    }
    pick.update(overrides)
    return pick


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    """Ensure rollback flag is unset for each test (default-on behavior)."""
    monkeypatch.delenv("COMMODITY_SUBCLASS_KILL_DISABLED", raising=False)


# ─────────────────────────────────────────────────────────────────────
# Constant integrity
# ─────────────────────────────────────────────────────────────────────

def test_blacklist_is_frozenset():
    """COMMODITY_BLACKLIST must be immutable to prevent runtime tampering."""
    assert isinstance(COMMODITY_BLACKLIST, frozenset)


def test_blacklist_contains_killed_subclasses():
    """All sub-classes flagged by Phase 2-D panel must be present."""
    expected = {
        # Energy (5/7 KILL)
        "CL=F", "BZ=F", "HO=F", "RB=F", "NG=F",
        # Agro (7/7 KILL)
        "ZC=F", "ZS=F", "ZW=F", "LE=F", "HE=F", "KC=F", "CT=F",
        # Silver (6/7) + Gold (safety)
        "SI=F", "GC=F",
    }
    assert expected.issubset(COMMODITY_BLACKLIST)


def test_blacklist_excludes_keep_set():
    """HG=F (copper) and PL=F (platinum) must NOT be on the blacklist."""
    assert "HG=F" not in COMMODITY_BLACKLIST
    assert "PL=F" not in COMMODITY_BLACKLIST


# ─────────────────────────────────────────────────────────────────────
# passes_active_gate — KILL set rejected
# ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("symbol", [
    "CL=F",  # crude
    "ZW=F",  # wheat (agro)
    "SI=F",  # silver
    "GC=F",  # gold (safety cut)
    "KC=F",  # coffee
    "CT=F",  # cotton (verified negative)
    "NG=F",  # natural gas
    "ZC=F",  # corn
])
def test_active_gate_blocks_killed_commodity(symbol):
    """Each blacklisted COMMODITY symbol is rejected by the active gate."""
    # GC=F has special entry-price sanity guard (must be 800 < entry < 12000)
    # so use a valid gold price for that case to ensure rejection comes from
    # the new sub-class kill, not the legacy bad-data block.
    entry = 2400.0 if symbol == "GC=F" else 4.50
    pick = _commodity_pick(symbol=symbol, entry_price=entry,
                           take_profit=entry * 1.04, stop_loss=entry * 0.96)
    assert passes_active_gate(pick) is False


# ─────────────────────────────────────────────────────────────────────
# passes_active_gate — KEEP set NOT affected
# ─────────────────────────────────────────────────────────────────────

def test_active_gate_allows_copper_hg():
    """HG=F (copper, n=168 WR 47.0% sum +6.64%) must pass."""
    pick = _commodity_pick(symbol="HG=F")
    assert passes_active_gate(pick) is True


def test_active_gate_allows_platinum_pl():
    """PL=F (platinum, n=138 WR 44.9% sum +5.15%) must pass."""
    pick = _commodity_pick(symbol="PL=F", entry_price=950.0,
                           take_profit=985.0, stop_loss=925.0)
    assert passes_active_gate(pick) is True


# ─────────────────────────────────────────────────────────────────────
# Regression guard — non-COMMODITY classes unaffected
# ─────────────────────────────────────────────────────────────────────

def test_crypto_btc_not_affected():
    """A CRYPTO pick whose symbol coincidentally equals a blacklist entry
    is still gated only by CRYPTO rules, not the COMMODITY blacklist.

    (Defensive — none of HG=F/CL=F/etc. are valid crypto tickers, but the
    asset-class guard should be the ONLY gate that triggers this kill.)
    """
    pick = _commodity_pick(
        symbol="BTCUSDT",
        asset_class="CRYPTO",
        entry_price=60000.0,
        take_profit=62000.0,
        stop_loss=58000.0,
    )
    assert passes_active_gate(pick) is True


def test_equity_aapl_not_affected():
    """EQUITY picks bypass the COMMODITY blacklist entirely."""
    pick = _commodity_pick(
        symbol="AAPL",
        asset_class="EQUITY",
        entry_price=180.0,
        take_profit=190.0,
        stop_loss=175.0,
    )
    assert passes_active_gate(pick) is True


def test_forex_eurusd_not_affected():
    """FOREX picks bypass the COMMODITY blacklist entirely."""
    pick = _commodity_pick(
        symbol="EURUSD=X",
        asset_class="FOREX",
        entry_price=1.08,
        take_profit=1.09,
        stop_loss=1.075,
    )
    assert passes_active_gate(pick) is True


# ─────────────────────────────────────────────────────────────────────
# Rollback flag
# ─────────────────────────────────────────────────────────────────────

def test_rollback_flag_re_enables_silver(monkeypatch):
    """COMMODITY_SUBCLASS_KILL_DISABLED=1 restores legacy permissive behavior."""
    monkeypatch.setenv("COMMODITY_SUBCLASS_KILL_DISABLED", "1")
    pick = _commodity_pick(symbol="SI=F", entry_price=28.0,
                           take_profit=29.0, stop_loss=27.0)
    assert passes_active_gate(pick) is True


def test_rollback_flag_re_enables_crude(monkeypatch):
    """Rollback flag also re-admits oil/energy picks."""
    monkeypatch.setenv("COMMODITY_SUBCLASS_KILL_DISABLED", "1")
    pick = _commodity_pick(symbol="CL=F", entry_price=78.0,
                           take_profit=80.0, stop_loss=76.0)
    assert passes_active_gate(pick) is True


def test_rollback_flag_zero_does_not_disable(monkeypatch):
    """Only the literal value '1' rolls back — '0' keeps the kill active."""
    monkeypatch.setenv("COMMODITY_SUBCLASS_KILL_DISABLED", "0")
    pick = _commodity_pick(symbol="KC=F")
    assert passes_active_gate(pick) is False


# ─────────────────────────────────────────────────────────────────────
# Asset-class label normalization
# ─────────────────────────────────────────────────────────────────────

def test_commodities_plural_label_blocked():
    """Some upstream paths emit 'COMMODITIES' (plural); both forms must block."""
    pick = _commodity_pick(symbol="ZS=F", asset_class="COMMODITIES")
    assert passes_active_gate(pick) is False


def test_lowercase_commodity_label_blocked():
    """asset_class is normalized to upper before comparison."""
    pick = _commodity_pick(symbol="ZW=F", asset_class="commodity")
    assert passes_active_gate(pick) is False


# ─────────────────────────────────────────────────────────────────────
# Smart gate — defensive duplicate check
# ─────────────────────────────────────────────────────────────────────

def test_smart_gate_blocks_killed_commodity():
    """Smart gate rejects blacklisted COMMODITY symbols."""
    pick = _commodity_pick(symbol="SI=F", score=70)
    assert passes_smart_gate(pick) is False


def test_smart_gate_allows_keep_set():
    """Smart gate must still admit HG=F/PL=F when other criteria pass."""
    # passes_smart_gate has many additional gates (score thresholds,
    # source provenance, etc.); we only assert the COMMODITY blacklist
    # itself does not reject the pick. Use a well-formed pick.
    pick = _commodity_pick(symbol="HG=F", score=80)
    # Whether smart gate ultimately passes depends on many other checks;
    # the contract here is "not rejected BY THE COMMODITY BLACKLIST".
    # Verified by toggling the rollback flag — both branches must agree
    # for a KEEP-set symbol.
    result_default = passes_smart_gate(pick)
    os.environ["COMMODITY_SUBCLASS_KILL_DISABLED"] = "1"
    try:
        result_rollback = passes_smart_gate(pick)
    finally:
        del os.environ["COMMODITY_SUBCLASS_KILL_DISABLED"]
    assert result_default == result_rollback
