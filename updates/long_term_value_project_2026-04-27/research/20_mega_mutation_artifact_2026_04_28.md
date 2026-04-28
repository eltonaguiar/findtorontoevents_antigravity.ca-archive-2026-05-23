# Mega Mutation Sub-Second Close Audit (Current Dataset)

**Date:** 2026-04-28  
**Scope:** Validate the previously reported `closed_at - entry_time < 1 second` artifact for `mega_mutation_macd_rsi_m048`.

## Method

- Source file: `alpha_engine/data/closed_picks.json`
- Script: `tools/check_subsecond_closes.py`
- Logic:
  - Parse `entry_time` and `closed_at` (fallbacks to `resolved_at` / `exit_time` / `timestamp`)
  - Compute duration in seconds for each closed row
  - Bucket counts by strategy for `<1s` and `<5s` closes

## Current Result

- Total closed rows scanned: **6,906**
- Sub-second closes found: **0** across all strategies in this dataset
- Strategy `mega_mutation_macd_rsi_m048`: **not present** in current closed-picks file

Top volume strategies (current file):
- `quan_engine_scalp`: 5,293 rows, 0 sub-second
- `unknown`: 468 rows, 0 sub-second
- `quan_engine_swing`: 109 rows, 0 sub-second

## Interpretation

The previously flagged sub-second artifact is **not reproducible on the current `closed_picks.json` snapshot**. This can happen when:

1. The dataset has since been re-resolved/deduped and artifact rows removed.
2. The prior finding came from a different window/export (e.g., per-strategy tooltip feed vs canonical closed ledger).
3. Mirror duplicates may still exist in downstream UI arrays even if canonical ledger is clean.

## Recommendation

Keep the detector script in-repo and run it as part of data-quality checks after major resolver or dashboard changes.  
If the artifact reappears, capture:

- exact strategy key,
- sample row IDs,
- source file/path and generation timestamp.

This ensures future debugging is tied to reproducible evidence.
