# HC Dashboard Audit Fixes — 2026-04-20

## Changes

1. **Trust threshold alignment** — template.html now reads trust floors dynamically from config
2. **Config completeness** — added per-asset FWD/score floors for all asset classes
3. **Signal group parity** — synced ai_challenge group with hc_filter.js
4. **Score bucket naming** — renamed to "Score band X" to avoid HF tier confusion
5. **PF cap** — capped at 99.9, displays "n/a (no losses)"
6. **Non-crypto aggregate** — now respects _PERF_RECENT_N
7. **New tools** — audit_pick_schema.py, hc_rolling_impact.py
