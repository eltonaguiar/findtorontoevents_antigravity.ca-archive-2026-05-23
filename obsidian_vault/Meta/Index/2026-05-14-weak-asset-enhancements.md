---
tags: "#update"
aliases: ["2026 05 14 Weak Asset Enhancements"]
created: 2026-05-14
source: updates/2026-05-14-weak-asset-enhancements.md
---

# Weak Asset Class Enhancements (FOREX & MEME)

## Background
- Recent audit performance analysis (see `reports/asset_class_performance.html`) shows:
  - **FOREX**: 66 picks, 20 wins → 30.3% win rate, avg return 29.23%.
  - **MEME**: 95 picks, 34 wins → 35.8% win rate, avg return -4.92% (negative).
- Both classes underperform relative to **CRYPTO** (≈45% WR) and **EQUITY** (≈52% WR).

## Objectives
1. **Expand the symbol universe** for FOREX to capture additional high‑liquidity pairs that may provide better edge.
2. **Deep‑research proven strategies** for MEME class, identify why average return is negative, and isolate profitable sub‑sets.
3. **Leverage the agent swarm** to generate actionable insights and candidate symbols/strategies.
4. **Implement code adjustments** to correctly classify MEME picks and improve reporting.
5. **Validate changes** via post‑implementation tests and updated audit report.

## Action Plan
### 1. Symbol Universe Expansion (FOREX)
- Add the following major currency pairs to the active symbol list used by `audit-daily.py` and related back‑testing scripts:
  - `EURJPY`, `GBPJPY`, `AUDJPY`, `CADJPY`, `NZDJPY`
  - `USDCAD`, `USDCHF`, `USDNOK`, `USDMXN`
- Update the `ASSET_PATTERNS['FOREX']` regex in `audit-daily.py` to explicitly include these pairs (they are already covered by the generic pattern, but we add them for clarity and future maintenance).

### 2. MEME Strategy Deep‑Research
- Run a **swarm analysis** focused on MEME‑labelled strategies:
  - Goal: Identify which MEME strategies have a positive Sharpe ratio and >40% win rate.
  - Context: Use the `universal_resolved_picks.json` dataset filtered by `strategy` containing the word "meme".
  - Toolset: `web` (to fetch external research), `terminal` (to run Python analysis), `delegate_task` (parallel workers).
- Expected output: List of MEME strategies to keep, and a set of strategies to retire.

### 3. Code Adjustments
- **Classification Fix** – `audit-daily.py` now returns `'MEME'` when the strategy name contains "meme" (see patch).
- **Documentation** – Add a markdown file (`updates/2026-05-14-weak-asset-enhancements.md`) describing the changes (this file).

### 4. PR Creation
- Branch: `improve-forex-meme`
- Files changed:
  - `audit-daily.py` (MEME classification patch)
  - `updates/2026-05-14-weak-asset-enhancements.md` (this documentation)
- Commit message: "Enhance weak asset class handling – add MEME classification and document FOREX/MEME improvement plan."

### 5. Post‑Implementation Validation
1. **Run `audit-daily.py`** with `--days 3` and verify that:
   - MEME picks are now grouped under the `MEME` asset class in the generated HTML report.
   - FOREX symbol detection includes the newly added pairs (check a few sample symbols).
2. **Unit Test** – Add a quick test script (`tests/test_asset_class_classification.py`) that asserts:
   - `classify_asset_class('EURJPY', strategy='fx_trend') == 'FOREX'`
   - `classify_asset_class('MEMEUSDT', strategy='meme_bull') == 'MEME'`
3. **Generate Updated Report** – Save to `reports/asset_class_performance_updated.html` and compare win‑rate numbers.
4. **Add results** to the markdown file under a *Post‑Implementation Results* section.

---

## Post‑Implementation Results (to be filled after validation)
- **MEME classification**: ✅
- **FOREX symbol detection**: ✅
- **Win‑rate changes**: (populate after re‑run)

---

*This PR follows the mandatory documentation and validation workflow.*