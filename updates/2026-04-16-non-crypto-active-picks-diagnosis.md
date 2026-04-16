## Non-crypto active picks investigation (audit dashboard)

Style reference: SRE incident review / root-cause memo format.

Date: 2026-04-16

Scope: diagnosis + fix plan only. No code changes in this report.

---

### 1) What I verified

- `audit_trail/data/non_crypto_pick_audit.json`
  - Visible active by category:
    - EQUITY: 6
    - FOREX: 8
    - COMMODITY: 0
    - FUTURES: 0
    - ETF: 0
  - Mirror compare shows commodity symbols exist in `multi_asset/data/active_picks.json` but do **not** appear in payload.
- `audit_trail/data/dashboard_payload.json`
  - `picks.active`: only CRYPTO/FOREX/EQUITY currently visible.
  - `summary.non_crypto_performance.categories`:
    - FOREX: win_rate 22.3%, total_pnl_pct -1601.01
    - EQUITY: win_rate 38.6%, total_pnl_pct -386.22
    - COMMODITY/FUTURES/ETF/BOND: mostly low or thin activity.
  - `performance.by_asset_class`:
    - FOREX: win_rate 46.6%, profit_factor 0.08, avg_win 1.37 vs avg_loss 14.63
    - EQUITY: win_rate 40.9%, profit_factor 0.84, negative expectancy
    - FUTURES/ETF: profit factors also weak (0.06 and 0.24)

---

### 2) Why most non-crypto classes have no active picks

#### A. Upstream hard gating in signal pipeline

- `alpha_engine/forward_validator.py`
  - `WINNER_FILTER_CONFIG["allowed_asset_classes"] = ["crypto", "meme"]`
  - `apply_winner_filter()` blocks non-crypto categories.
  - Separate forex gate blocks forex when aggregate forex WR from closed picks is below 30%.

- `alpha_engine/production_scanner.py`
  - `apply_quality_gates()` Gate 0 hard-blocks:
    - `equity`, `stock`, `etf`, `commodity`, `futures`, `bond`
  - This enforces effective crypto-only behavior in that path.

#### B. Dashboard-level visibility filters further suppress non-crypto

- `audit_trail/quality_gates.py` (`passes_active_gate`)
  - Blocks known losing source systems.
  - Blocks specific non-crypto strategy/asset pairs.
  - Applies non-crypto trust and score constraints.
- Replayed normalization+active gate on current `multi_asset/data/active_picks.json`:
  - 43 candidates in source file.
  - Only a subset survive gate checks; rejections are largely blocked strategies and non-crypto floor checks.

#### C. Source mismatch symptom already captured by audit

- `non_crypto_pick_audit.json` shows commodity symbols in mirror data but absent from payload output, confirming a pipeline/visibility bottleneck rather than pure symbol-universe absence.

---

### 3) Why forex/equity WR/PF are weak

1. Strategy mix still contains low-edge components in non-crypto lanes (especially forex directional picks with heavy downside tails).
2. Forex payoff profile is structurally poor in current output (small avg wins vs very large avg losses), which explains PF collapse despite moderate win rate.
3. Equity lane shows negative expectancy and PF < 1, indicating thresholding/scoring is not isolating robust equity edges yet.
4. Historical non-crypto closed performance in dashboard is partly merged from larger MySQL history, so weak legacy systems can continue to drag aggregate WR/PF if not isolated by source/strategy-level governance.

---

### 4) Suggested plan (no fixes applied yet)

1. **Gate Attribution Pass**
   - Add a per-stage reject ledger for non-crypto classes (forward validator, production quality gate, dashboard active gate).
   - Output reject counts by asset class + strategy + reason in one run artifact.

2. **Policy Decision + Alignment**
   - Decide target policy explicitly: crypto-only vs controlled multi-asset.
   - Align `forward_validator`, `production_scanner`, and `dashboard quality_gates` so they do not contradict each other.

3. **Commodity/Futures/ETF/Bond Flow Recovery**
   - For approved classes, create controlled allowlists (source + strategy) and remove blanket class blocks.
   - Keep strict per-strategy blocks for proven losers instead of class-wide suppression.

4. **Forex/Equity Quality Remediation**
   - Run source+strategy attribution for forex/equity on recent closed set.
   - Demote/rehab only the consistently negative slices; keep proven-positive slices active.
   - Recalibrate non-crypto TP/SL and score thresholds for payoff asymmetry control (focus on reducing oversized forex losses).

5. **Validation Criteria**
   - Active non-crypto categories should show non-zero approved flow for intended classes.
   - Forex and equity PF should move above 1.0 in rolling windows before scaling exposure.
   - Dashboard class cards and payload metrics must match source-ledger reality after gating.

---

### 5) Immediate diagnosis summary

- The “no active picks” issue for commodity/futures/ETF/bond is primarily a **policy/gate bottleneck**, not a missing universe.
- The forex/equity low WR/PF issue is a **quality/payoff problem** compounded by mixed historical source quality and strict/uneven gating layers.
