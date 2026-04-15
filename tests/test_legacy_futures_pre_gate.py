from __future__ import annotations

from audit_trail.dashboard_generator import _is_legacy_futures_scanner_book


def test_pre_gate_band_30_36_futures_always_legacy() -> None:
    assert _is_legacy_futures_scanner_book(
        {"asset_class": "FUTURES", "score": 33, "source_system": "foo"}
    )
    assert _is_legacy_futures_scanner_book(
        {"asset_class": "FUTURE", "score": 36, "strategy": "bar"}
    )
    assert not _is_legacy_futures_scanner_book(
        {"asset_class": "FUTURES", "score": 37, "source_system": "foo"}
    )


def test_scanner_lt_55_still_legacy() -> None:
    assert _is_legacy_futures_scanner_book(
        {
            "asset_class": "FUTURES",
            "score": 40,
            "source_system": "multi_asset_scanner_x",
        }
    )
    assert not _is_legacy_futures_scanner_book(
        {
            "asset_class": "FUTURES",
            "score": 40,
            "source_system": "clean_source",
            "strategy": "mean_reversion_macd",
        }
    )


def test_non_futures_not_legacy() -> None:
    assert not _is_legacy_futures_scanner_book(
        {"asset_class": "CRYPTO", "score": 33, "source_system": "x"}
    )
