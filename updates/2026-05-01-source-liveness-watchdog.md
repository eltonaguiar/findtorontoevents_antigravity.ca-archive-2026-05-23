# Source Liveness Watchdog (B12) — 2026-05-01

**PR:** feat/source-liveness-watchdog-2026-04-30  
**Item:** B12 from `reports/REMAINING_ACTION_ITEMS_2026_04_30.md`

## What shipped

A new warn-only diagnostic tool `tools/source_liveness_watchdog.py` that
scans every source file registered in `JSON_PICK_SOURCES` and emits a daily
liveness report at `reports/source_liveness_<date>.json`.

### Per-source metrics

| Field | Description |
|---|---|
| `mtime_hours_ago` | File modification age in hours |
| `row_count` | Current pick count in the file |
| `row_delta` | Change vs previous run (from state file) |
| `stale` | True if not modified within stale threshold (default 36h) |
| `dropped` | True if row_count dropped >50% vs previous run |
| `warn` | Human-readable warning message if stale or dropped |

### Files changed

| File | Change |
|---|---|
| `tools/source_liveness_watchdog.py` | New warn-only watchdog tool |
| `tests/test_source_liveness_watchdog.py` | 12 unit tests — all PASS |
| `reports/source_liveness_state.json` | State file (auto-created on first run) |

## Wire-Up Rule compliance

Standalone tool — no production gate changes. Output artifact is a JSON
report in `reports/`. Does NOT exit non-zero; pure diagnostic output.

## Usage

```bash
python tools/source_liveness_watchdog.py --stale-hours 36 --drop-pct 50
```

## Why this matters

Detected silent failures (e.g., `gainer_reverse_engineering` stale 32 days,
`top_gainer_predictor` stale 32 days) were invisible without a systematic
mtime+row-count check. This tool makes silent pipeline failures immediately
visible before they cause false-Severity-1 alerts on the dashboard.

## Acceptance criteria met

- [x] Scans all JSON_PICK_SOURCES entries
- [x] Reports mtime_hours_ago + row_count + row_delta per source
- [x] stale flag when mtime > threshold (default 36h)
- [x] dropped flag when row_count drops >50%
- [x] Warn-only: no CI failure, no gate changes
- [x] 12 pytest tests passing
