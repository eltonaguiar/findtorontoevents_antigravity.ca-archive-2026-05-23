# 2026-04-20 audit scoring + tiering review

## What was broken

- `/audit` was still treating raw `PROVEN` trust tier as if it were standalone edge in two places:
  - `calculate_smart_score()` gave a large unconditional `PROVEN` boost.
  - active-pick `strong` / `display_tier` routing treated `PROVEN` as a direct conviction signal.
- Confidence handling was inconsistent:
  - `quality_gates.py` did not normalize percent-style confidence inputs (`85`) into unit-scale values (`0.85`).
  - Smart-score confidence logic was still effectively global, even though the latest closed-book review showed confidence behaving very differently by asset class and especially poorly in crypto.
- The `/audit` help copy still contained stale claims that implied `PROVEN` and fixed confidence bands were direct edges.

## What changed

- Added `audit_trail/display_tiering.py` to centralize active-pick conviction counting and user-facing `display_tier` routing.
- Updated `audit_trail/dashboard_generator.py` so:
  - `strong` now comes from multiple independent signals via `conviction_signal_count()`, not raw `PROVEN` alone.
  - `display_tier` now keys off score + forward evidence + non-negative trust state, instead of requiring `PROVEN` / `RELIABLE` labels directly.
- Updated `audit_trail/quality_gates.py` so:
  - confidence is normalized to `0-1` before Smart-gate and Smart-score checks.
  - trust contributes only as confirmation when forward evidence exists.
  - confidence contributes lightly and in an asset-aware way, with extra penalty for unsupported overconfidence.
- Updated `audit_dashboard/template.html` copy to remove stale “trust tier = edge” / fixed confidence-band messaging and point users toward forward validation plus High Conviction / Smart filters.

## Verification

- `python -m py_compile audit_trail\\quality_gates.py audit_trail\\dashboard_generator.py audit_trail\\display_tiering.py tests\\test_audit_asset_aware_scoring.py`
- `python -m pytest tests\\test_audit_asset_aware_scoring.py tests\\test_calculate_smart_score_recalibration.py tests\\test_dashboard_hc_rules.py -q`
- `node tests\\test_hc_filter.js`
- `git diff --check`

## Notes

- Local rerun of `python tools\\analyze_audit_scores_vs_pnl.py` after the scorer change showed `smart_score` Spearman on `recent_closed_all` improving from about `0.121` to about `0.167` on the current snapshot.
- The same rerun still showed crypto confidence as anti-predictive (`spearman ~= -0.225`), which supports shrinking confidence weight there instead of promoting it.
