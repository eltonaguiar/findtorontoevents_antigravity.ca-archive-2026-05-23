"""Toggle tests for the dashboard meme-class routing env flag.

Cross-AI PR review (2026-04-28) HIGH item:
The `ASSET_CLASS_MAP_MEME_TO_CRYPTO` env var was introduced to align
`audit_trail.dashboard_generator._ASSET_CLASS_HINTS` with the staged
rollout in `alpha_engine/asset_class.py` (commit 8b554d10f2). Previously
the dashboard hardcoded `meme -> CRYPTO`, bypassing the env flag and
making the rollout in alpha_engine half-effective.

This test pins the contract:
  - Default / unset / "1" / "true" / "yes" / "on" -> meme routes to CRYPTO
  - "0" / "false" / "no" / "off" -> meme stays as MEME

The module reads the env var at import time, so each parametrized case
calls `importlib.reload(dg)` after setting the env var via `monkeypatch`.
"""

from __future__ import annotations

import importlib
import os

import pytest

import audit_trail.dashboard_generator as dg


@pytest.mark.parametrize(
    "env_val",
    [None, "1", "true", "True", "TRUE", "yes", "YES", "on"],
    ids=[
        "unset-default",
        "explicit-1",
        "true-lower",
        "true-mixed",
        "true-upper",
        "yes-lower",
        "yes-upper",
        "on-lower",
    ],
)
def test_meme_routes_to_crypto_default(monkeypatch, env_val):
    """Default + truthy values -> meme is mapped to CRYPTO (legacy behavior preserved)."""
    if env_val is None:
        monkeypatch.delenv("ASSET_CLASS_MAP_MEME_TO_CRYPTO", raising=False)
    else:
        monkeypatch.setenv("ASSET_CLASS_MAP_MEME_TO_CRYPTO", env_val)
    importlib.reload(dg)
    assert dg._ASSET_CLASS_HINTS["meme"] == "CRYPTO", (
        f"With ASSET_CLASS_MAP_MEME_TO_CRYPTO={env_val!r} the dashboard must "
        f"route meme -> CRYPTO, got {dg._ASSET_CLASS_HINTS['meme']!r}"
    )
    assert dg._MEME_ROUTES_TO_CRYPTO is True


@pytest.mark.parametrize(
    "env_val",
    ["0", "false", "False", "FALSE", "no", "NO", "off", "Off"],
    ids=[
        "zero",
        "false-lower",
        "false-mixed",
        "false-upper",
        "no-lower",
        "no-upper",
        "off-lower",
        "off-mixed",
    ],
)
def test_meme_unmaps_when_env_falsy(monkeypatch, env_val):
    """Falsy values surface MEME as its own asset class."""
    monkeypatch.setenv("ASSET_CLASS_MAP_MEME_TO_CRYPTO", env_val)
    importlib.reload(dg)
    assert dg._ASSET_CLASS_HINTS["meme"] == "MEME", (
        f"With ASSET_CLASS_MAP_MEME_TO_CRYPTO={env_val!r} the dashboard must "
        f"surface meme -> MEME, got {dg._ASSET_CLASS_HINTS['meme']!r}"
    )
    assert dg._MEME_ROUTES_TO_CRYPTO is False


def test_meme_normalize_round_trip_default(monkeypatch):
    """`_normalize_asset_class_hint('meme')` honors the toggle (default ON)."""
    monkeypatch.delenv("ASSET_CLASS_MAP_MEME_TO_CRYPTO", raising=False)
    importlib.reload(dg)
    assert dg._normalize_asset_class_hint("meme") == "CRYPTO"


def test_meme_normalize_round_trip_off(monkeypatch):
    """`_normalize_asset_class_hint('meme')` returns MEME when toggle is off."""
    monkeypatch.setenv("ASSET_CLASS_MAP_MEME_TO_CRYPTO", "0")
    importlib.reload(dg)
    assert dg._normalize_asset_class_hint("meme") == "MEME"


def test_os_import_hoisted_to_top(monkeypatch):
    """Ensure the `import os as _os` per-call alias was hoisted to module top.

    Cross-AI PR review HIGH cleanup: the meme-bypass block previously had
    a top-level `import os as _os` line redundant with the file-level
    `import os`. After the hoist, `_os` should NOT be in the module namespace
    and `os` should still be there.
    """
    importlib.reload(dg)
    assert hasattr(dg, "os"), "module-level `os` import is missing"
    # `_os` is a peer-cron canary: if someone re-introduces the alias in
    # the meme block, this test catches it.
    # (The name does still appear in the unrelated atomic-write helper at
    # line ~301; that's a function-local alias and won't pollute module ns.)
    if hasattr(dg, "_os"):
        # Only fail if the alias is at module scope (not a local rebind).
        # importlib.reload guarantees we see top-level only.
        pytest.fail(
            "Module-level `_os` alias still present — meme-bypass block "
            "was not hoisted. Use plain `os` instead."
        )
