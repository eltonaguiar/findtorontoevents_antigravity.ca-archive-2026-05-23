---
name: Audit HC dashboard PR
overview: "Audit the trading audit dashboard (findtorontoevents.ca/audit): prerequisite fail-closed backend fallback (Kimi); merge RooCode `fix/audit-scoring-optimizations` (ML scorer, breakdown weights, freshness, asset thresholds); integrate Codex PR #283 (smart_score + tiering); then HC manifest/`hc_filter.js`/JSON parity, Claude bundle, schema + rolling tooling, provenance bar, PRs with docs—not a greenfield sklearn pipeline."
todos:
  - id: baseline-validate
    content: Run validate_dashboard_parity.py, backtest_hc_filter.py, validate_hf_by_asset_class.py; capture baseline outputs
    status: pending
  - id: fix-trust-parity
    content: Align hcEdgeManifest + passesValidatedEdgePerClass trust with getHcGateParams; expand hc_gate_params.json; sync dashboard_hc_rules signalGroups with hc_filter.js
    status: pending
  - id: audit-scripts
    content: Add audit_pick_schema.py + hc_rolling_impact.py (last 10/20/30, HC vs all, 70/30 blend)
    status: pending
  - id: report-pr
    content: Write docs/reports/hc_audit_*.md; update MERCURY2_HC_VALIDATION_PIPELINE.md; run tests; open PR
    status: pending
  - id: crypto-perf-root-cause
    content: "Document & fix misleading crypto perf panel: sum(pnl_pct) headline, score-tier vs HF tier naming, isCrypto classification, win/flat threshold parity; stratify by source_system"
    status: pending
  - id: nc-recent-n-ux
    content: "Fix Non-Crypto aggregate header ignoring _PERF_RECENT_N; cap absurd PF when losses=0; document flat-rate (FLAT_PNL_THRESHOLD) for FX/commodities Last 10 vs 50"
    status: pending
  - id: freebuff-report-hygiene
    content: "Apply freebuff checklist to any audit markdown: cite sources for extreme pnl/WR claims; reconcile audit_active_book_analysis vs strategy_performance; correct adaptive_tp_sl.py refs; live vs JSON section; ΣPnL crypto vs all-classes; min-trade rec for small-sample strats; provenance bar — ≥1 reviewer must cite file+line (or key) an independent check can verify (do not treat ≥2 reviewer convergence alone as confirmation — see Codebuff provenance gaps)"
    status: pending
  - id: prereq-kimi-fail-closed
    content: "Merge/review Kimi fix/audit-data-quality-gates first — fail-closed passes_active_gate fallback in dashboard_generator when quality_gates import fails; prerequisite #0 before symbol-quality guard in quality_gates (fallback skips entire module)"
    status: pending
  - id: symbol-quality-hc-guard
    content: "Claude bundle — symbol-quality HC guard in quality_gates (e.g. high confidence + symbol historical WR below floor); blocks super_signal-style leaks AFTER fail-closed fallback is guaranteed"
    status: pending
  - id: copy-hl-lb-none-emitter
    content: "Claude bundle — fix copy_hl_lb_None parameter-serialization emitter (grep caller); n≈278 historical drag per multi_reviewer_feedback"
    status: pending
  - id: codex-pr-283-scoring-tiering
    content: "Review/merge draft PR #283 (branch codex/audit-all-asset-review): asset-aware calculate_smart_score, PROVEN requires forward evidence, display_tier/strong routing, template help copy; rebase after Kimi #0 if same files conflict; run pytest + test_hc_filter.js per PR note"
    status: pending
  - id: roocode-audit-scoring-pr
    content: "Review/merge RooCode branch fix/audit-scoring-optimizations (e.g. a1bfa6f6ae): deterministic ml_pick_scorer, score breakdown weight sync, freshness 10%→15%, exit price fmt in claudes_test, asset-class score floors + preferred-pair + confluence bonuses; ensure template.html parity if PR only touched index.html"
    status: pending
isProject: false
---

<!-- Git-tracked mirror of Cursor plan `audit_hc_dashboard_pr_8438e4b1.plan.md` for backup and multi-agent edits. Sync body edits here or copy back to `.cursor/plans/` as needed. -->

# Audit dashboard HIGH CONVICTION — errors, optimizations, PR

## Scope correction

The screenshot matches **[`audit_dashboard/template.html`](e:/findtorontoevents_antigravity.ca/audit_dashboard/template.html)** (`hcEdgeManifest`, `passesValidatedEdgePerClass`, `filterHcStrict`). The trading stack lives in this repository; a generic “Toronto events /audit” redirect is unrelated to **pick JSON** and **HC gates**. Work targets:

- **[`audit_dashboard/hc_filter.js`](e:/findtorontoevents_antigravity.ca/audit_dashboard/hc_filter.js)** — shared gates + embedded `HC_GATE_PARAMS_EMBEDDED`
- **[`config/hc_gate_params.json`](e:/findtorontoevents_antigravity.ca/config/hc_gate_params.json)** — shallow merge overrides (currently **missing** per-class keys like `forwardWRMinPctCrypto`; they exist only in JS/Python embedded defaults)
- **[`tools/dashboard_hc_rules.py`](e:/findtorontoevents_antigravity.ca/tools/dashboard_hc_rules.py)** — Python mirror for CI/backtests
- **[`tools/validate_hf_by_asset_class.py`](e:/findtorontoevents_antigravity.ca/tools/validate_hf_by_asset_class.py)**, **[`tools/backtest_hc_filter.py`](e:/findtorontoevents_antigravity.ca/tools/backtest_hc_filter.py)**, **[`tools/validate_dashboard_parity.py`](e:/findtorontoevents_antigravity.ca/tools/validate_dashboard_parity.py)** — existing validation surface
- Data: **[`audit_dashboard/data/dashboard_data.json`](e:/findtorontoevents_antigravity.ca/audit_dashboard/data/dashboard_data.json)** (or CI artifact), **`recent_closed`** / **`alpha_engine/data/closed_picks.json`** as fallbacks

```mermaid
flowchart LR
  subgraph ui [Browser]
    tmpl[template.html]
    hcJS[hc_filter.js]
    tmpl --> filterHcStrict
    filterHcStrict --> hcJS
    filterHcStrict --> perClass[passesValidatedEdgePerClass]
  end
  subgraph cfg [Config]
    json[hc_gate_params.json]
  end
  hcJS --> json
  py[dashboard_hc_rules.py] --> json
```

## Confirmed issues to fix in PR

1. **Trust threshold copy vs enforcement**  
   - [`template.html`](e:/findtorontoevents_antigravity.ca/audit_dashboard/template.html) `hcEdgeManifest()` and `passesValidatedEdgePerClass()` use **hardcoded `trust >= 3`** for CRYPTO/EQUITY (lines ~11446–11447, 11478–11479).  
   - [`hc_filter.js`](e:/findtorontoevents_antigravity.ca/audit_dashboard/hc_filter.js) enforces **`trustScoreMinCrypto: 6`** / **`trustScoreMinOther: 5`** before strict mode completes.  
   - **Impact:** Users read “Trust ≥ 3” but the effective bar is **stricter** via `passesHighConvictionPick`. The explainer is **misleading**.  
   - **Fix:** Drive trust floors from `getHcGateParams()` (e.g. `trustScoreMinCrypto` / `trustScoreMinOther` by asset class) in both the manifest **label** and `passesValidatedEdgePerClass`; optionally add **FOREX** trust if product wants parity with non-crypto floor.

2. **Config file incomplete vs embedded defaults**  
   - [`config/hc_gate_params.json`](e:/findtorontoevents_antigravity.ca/config/hc_gate_params.json) does not list per-asset FWD/score floors that [`hc_filter.js`](e:/findtorontoevents_antigravity.ca/audit_dashboard/hc_filter.js) and [`dashboard_hc_rules.py`](e:/findtorontoevents_antigravity.ca/tools/dashboard_hc_rules.py) rely on. Operators editing only JSON may **think** they tuned crypto FWD when they did not.  
   - **Fix:** Add the full set of tunables (mirror `HC_GATE_PARAMS_EMBEDDED`) to `hc_gate_params.json` with `_doc` note; keep single source of truth documented in [`docs/MERCURY2_HC_VALIDATION_PIPELINE.md`](e:/findtorontoevents_antigravity.ca/docs/MERCURY2_HC_VALIDATION_PIPELINE.md).

3. **Python/JS signal-group parity risk**  
   - `hc_filter.js` **ai_challenge** group was updated (e.g. `ai_challenge_predictable`, `ai_challenge_scanner` per file comment 2026-04-18); [`dashboard_hc_rules.py`](e:/findtorontoevents_antigravity.ca/tools/dashboard_hc_rules.py) `_EMBEDDED_DEFAULTS` may still list older `ai_challenge_*` entries.  
   - **Fix:** Align lists; run **`python tools/validate_dashboard_parity.py`** and **`node tests/test_hc_filter.js`** on the PR branch.

## New / extended analysis (data-driven, no fake metrics)

4. **Blank / malformed fields**  
   - Add a small modular script (e.g. **`tools/audit_pick_schema.py`**) that loads closed + active pick arrays from dashboard JSON or `closed_picks.json`, checks required HC fields (`symbol`, `asset_class`, `score`, `trust_score`, `strat_fwd_wr`, `strat_fwd_trades`, `pnl_pct` / `status` for closed), reports **null/empty counts** and **% rows with fwd WR in 0–1 vs 0–100 scale** (template already normalizes `fwdWr > 1.5` → divide by 100 in `passesValidatedEdgePerClass` — flag inconsistent rows).

5. **Last 10 / 20 / 30 picks per asset class + “follow HC” impact**  
   - Extend or wrap [`validate_hf_by_asset_class.py`](e:/findtorontoevents_antigravity.ca/tools/validate_hf_by_asset_class.py) / new **`tools/hc_rolling_impact.py`**:  
     - Sort closes chronologically; for each asset class, take **last N** (10, 20, 30).  
     - Compute **WR, mean pnl_pct, PF, Sortino** (reuse [`hf_validation_stats.summarize_pnl_metrics`](e:/findtorontoevents_antigravity.ca/tools/hf_validation_stats.py)).  
     - Second slice: same windows **restricted to `passes_high_conviction_pick`** (and optionally **`passesValidatedEdgePerClass`** via a tiny JS-free mirror of the template function in Python for strict parity, or call Node `hc_filter.js` once for batch picks — pick the approach that matches tests).  
     - **70/30 simulation:** deterministic blend — `0.7 * mean(HC subset pnl) + 0.3 * mean(baseline subset pnl)` per window with clear “not Monte Carlo” disclaimer unless you add optional bootstrap later (keeps PR reviewable).

6. **Markdown report**  
   - Emit **`docs/reports/hc_audit_YYYY-MM-DD.md`** (or `audit_trail/data/`) with: data source path, schema issues, rolling tables, HC lift, investigation items (e.g. BOND n=8, COMMODITY weak PF per manifest). No invented Sharpe; cite script outputs.

## PR contents (concrete)

| Area | Action |
|------|--------|
| UX / logic | Fix trust display + `passesValidatedEdgePerClass` to use gate params; consider FOREX trust if desired |
| Config | Expand `hc_gate_params.json`; document merge behavior |
| Parity | Sync `dashboard_hc_rules.py` signalGroups with `hc_filter.js` |
| Tests | Run/update [`tests/test_hc_filter.js`](e:/findtorontoevents_antigravity.ca/tests/test_hc_filter.js), [`tests/test_dashboard_hc_rules.py`](e:/findtorontoevents_antigravity.ca/tests/test_dashboard_hc_rules.py) if present |
| Tooling | `audit_pick_schema.py` + `hc_rolling_impact.py` (or one module with subcommands) |
| Docs | Report + short update to [`MERCURY2_HC_VALIDATION_PIPELINE.md`](e:/findtorontoevents_antigravity.ca/docs/MERCURY2_HC_VALIDATION_PIPELINE.md) “how to run audit” |

## Why “Crypto + Non-Crypto Performance” makes crypto look catastrophic (investigation)

The user screenshot (aggregate crypto WR ~32.7%, “PnL” ~**-1328%**, tier cards all deep red) is **consistent with the current UI math**, not necessarily with “crypto alpha is zero forever.”

### A. Headline “Realized PnL” is **sum of per-trade `pnl_pct`** (misleading at scale)

In [`audit_dashboard/template.html`](e:/findtorontoevents_antigravity.ca/audit_dashboard/template.html) `renderCryptoPanel()` (~5128–5132), each closed trade contributes `capped = clamp(pnl_pct, -500, +500)` and **`totalPnl += capped`**. Over **~1.6k** closes, summing percent returns produces **large negative totals** (e.g. **-1300%+**) that are **not** interpretable as portfolio equity, CAGR, or a single-account drawdown.

The repo already admits this in [`audit_dashboard/data/edge_report.md`](e:/findtorontoevents_antigravity.ca/audit_dashboard/data/edge_report.md): *“sum of pnl% is not portfolio equity.”* The same pattern appears in `health_report.json` (`sum_pnl_pct` for baseline vs HC cohorts).

**PR action:** Relabel the UI (e.g. “Σ closed **pnl_pct** (capped/trade)”) and add **mean / median pnl_pct**, **PF**, and optionally a **simple compound proxy** or **equity-curve note** so operators do not panic at -1000% headlines. Consider matching the **non-crypto** panel semantics (`getResolvedTradePnl` + flat threshold) for **win/loss** consistency.

### B. S/A/B/C tiers are **score buckets**, not `hf_conviction_tier`

`_cryptoScoreBucket` uses **`pick.score`** thresholds (70+ / 55–70 / …). That is **unrelated** to stamped **HF conviction S/A/B** in `conviction_stack`. Naming both “S-Tier” invites false conclusions when S-score bucket has tiny **n** and awful WR.

**PR action:** Rename UI labels to **“Score band S (70+)”** vs **“HF tier S”**, or add a toggle to slice crypto by **`hf_conviction_tier`** for apples-to-apples HC analysis.

### C. **Population mix** — most closes are low-edge crypto systems

Internal guide text in the same template documents structural losers (e.g. **BUY-only**, **quan_engine** drag) and shows **HC counterfactual** strongly beats baseline on `recent_closed` (see `edge_report.md` / `health_report.json`: baseline PF ~0.75 vs HC ordered slice PF ~2.84). So the aggregate crypto panel is dominated by **unfiltered historical volume**, while non-crypto may be **smaller, reserved, or cost-adjusted** cohorts (see `compute_non_crypto_performance` / generator comments).

**PR action:** Add optional **breakdown by `source_system`** (or top-5 sources) under crypto aggregate, and surface **“HC-pass rate”** + **counterfactual row** next to raw aggregate (reuse existing edge pipeline output if available).

### D. Classification edge cases

`isCrypto` uses `asset_class === 'CRYPTO'` only. Rows with **empty `asset_class`** but `BTCUSDT`-style symbols may be **excluded** from crypto panel or mis-routed—verify against `dashboard_generator` normalization.

### E. Tie-in to HIGH CONVICTION impact

Following **strict HC** (and per-class validated edge) is expected to **improve** mean pnl and WR vs the **all-picks** crypto pool; quantify with the planned rolling-window script and existing `edge_counterfactuals` block.

---

## Non-crypto: Last 50 vs Last 10 (Forex, Bonds, Commodities) — what the screenshots imply

### F. Aggregate header does **not** follow “Recent: Last N” (UX bug)

In [`audit_dashboard/template.html`](e:/findtorontoevents_antigravity.ca/audit_dashboard/template.html) `renderNonCryptoPanel()`:

- **Per-category cards** apply `_applyRecentN(catClosed, _PERF_RECENT_N)` when N > 0, so **Forex / Bonds / ETF / Commodity** tile WR, PF, and Σ PnL **do** change between Last 10 and Last 50.
- The **top “Aggregate: X% WR | Y% PnL | N active, M closed”** block (lines ~4889–4933) recomputes from **full** filtered `closedPicks` (ex-killed path) and **never** applies `_PERF_RECENT_N`.

So **identical** aggregate numbers (e.g. 30.6% WR and +280% PnL) across Last 10 vs Last 50 screenshots are **expected with current code**, not evidence that “nothing changed.” **PR action:** Either (1) slice the same `closedPicks` used for tiles before aggregating (with clear definition: sum across categories vs pool union), or (2) relabel header to **“All non-crypto closes (ex-killed)”** when N > 0 so users are not misled.

### G. High **Flat** counts on Forex / Commodities (Last 50)

[`getResolvedTradePnl`](e:/findtorontoevents_antigravity.ca/audit_dashboard/template.html) + **`FLAT_PNL_THRESHOLD = 0.01`** (0.01%): outcomes between **-0.01% and +0.01%** count as **flat**, not win/loss. FX and metal closes often land in that band → **W/L/F** shows huge **F** with middling WR **without** implying “strategy broken”; it means **microscopic realized moves** vs threshold.

**PR action:** Show **% flat** explicitly on tiles when F/resolved > 30%, and tooltip that WR is “non-flat only” or report **win rate on |pnl| > threshold**.

### H. Absurd **PF** on small slices (e.g. Commodities Last 10 ≈ 1697)

Per-card PF uses `grossWins / grossLosses` on `getResolvedTradePnl`. If the Last-10 slice has **zero** losing trades (or only flats), **grossLosses → 0** and PF explodes.

**PR action:** Display **“PF n/a (no losses in slice)”** or cap at 99.9 when `losses === 0` / `grossLosses < ε`; show **n** prominently (already partially there).

### I. Forex “Top Strategy: unknown” on Last 10

Usually **empty `strategy`** on recent rows while `source_system` is populated — drill-down should prefer **`strategy || source_system`** for the “top strategy” line (verify `renderNonCryptoPanel` top-strat reducer).

### J. Bonds: Last 50 may equal Last 10 when **closed < 50**

Bonds historically had tiny **n**; `_applyRecentN` does not invent rows. Compare tiles knowing **sample size**; prefer **Wilson / PF + n** in report.

---

## External review (freebuff) — must-haves for any written audit / this PR

Cross-cutting QA so narrative reports (e.g. [`updates/2026-04-21-pick-performance-root-cause-analysis.md`](e:/findtorontoevents_antigravity.ca/updates/2026-04-21-pick-performance-root-cause-analysis.md) if present) do not repeat these failures:

| # | Issue | PR / report action |
|---|--------|---------------------|
| 1 | **Unverified extreme numbers** (e.g. huge AUDUSD `pnl_pct`, “% of total PnL from symbol X”) | Every such figure needs **file + key** (e.g. row in [`alpha_engine/data/strategy_performance.json`](e:/findtorontoevents_antigravity.ca/alpha_engine/data/strategy_performance.json), or explicit query of `recent_closed` / `closed_picks`). Spot-check vs raw pick if JSON is aggregated. |
| 2 | **Strategy stats “missing” from `audit_active_book_analysis.json`** (`by_strategy_closed`) while cited from elsewhere (`quan_engine_scalp`, `st_fear_greed_contrarian`, etc.) | State **which ledger** each number comes from. If `audit_active_book_analysis.json` is active-book–biased, say so; do not imply a strategy is absent from the universe if it only fails one export. |
| 3 | **Wrong file for asset-class inference** | Authoritative helpers are in **[`alpha_engine/adaptive_tp_sl.py`](e:/findtorontoevents_antigravity.ca/alpha_engine/adaptive_tp_sl.py)** (`_infer_asset_class_from_symbol`, `_ensure_asset_class`), not a non-existent `asset_class.py`. |
| 4 | **Wrong counts** (“15 of 25” vs reality) | Recompute from the same snapshot; e.g. **16 of ~27** zero-close actives — align text to data. |
| 5 | **FOREX labeled “skewed by outliers” when mean ≈ median** | Prefer **“internally inconsistent WR spreads across symbol+strategy cells”** (and show spread), not distribution skew without evidence. |
| 6 | **No live `findtorontoevents.ca/audit` findings** | Add a short **Live vs JSON** subsection: deploy hash, payload `generated_at`, and 1–2 UI checks (HC count, aggregate behavior) so the audit is not JSON-only. |
| 7 | **ΣPnL conflation** | Explicitly separate **all-class / recent_closed baseline Σpnl** (e.g. ~-1031% in health reports) from **crypto-panel Σpnl** (~-1328% style) — different filters and row counts. |
| 8 | **Dropped recommendations** | If the analysis flags **MomentumEMA / small-sample illusion**, the **recommended actions** list must include **min trades (e.g. ≥30)** or merge with another action — no orphan flaws. |
| 9 | **forex_rsi2_mean_reversion “100% FORCE_CLOSED_TOXIC”** (or similar) **not in `by_strategy_closed`** | Cite **exact source** (`strategy_performance.json`, dashboard closed slice, MySQL export). If the claim is from a **different time window**, say so. |

**Todo:** `freebuff-report-hygiene` tracks applying this checklist to the PR report and reconciling with any existing `updates/2026-04-21-*.md`.

**Provenance bar (Claude + Codebuff meta):** Do not treat “≥2 independent reviewers said it” as sufficient confirmation. At least one reviewer must cite **file + line (or JSON key / query)** so a third party can verify. Codebuff’s own pass flagged **9 provenance gaps** in its report; keep that humility in written audits.

---

## Multi-reviewer consolidation (2026-04-20)

Full write-up: **[`updates/multi_reviewer_feedback_2026-04-20.md`](e:/findtorontoevents_antigravity.ca/updates/multi_reviewer_feedback_2026-04-20.md)** (branch `feedback/multi-reviewer-2026-04-20`).

### Prerequisite #0 — fail-closed backend fallback (Kimi)

If [`audit_trail/dashboard_generator.py`](e:/findtorontoevents_antigravity.ca/audit_trail/dashboard_generator.py) falls back when `audit_trail.quality_gates` **fails to import**, a historical **fail-open** `passes_active_gate → return True` bypassed **all** gates (score, trust, symbol checks). That pattern explains **multi-cycle `super_signal` / HC bypass** when the import path broke transiently.

Any **symbol-quality guard** proposed inside [`audit_trail/quality_gates.py`](e:/findtorontoevents_antigravity.ca/audit_trail/quality_gates.py) is **invisible** while that fallback is fail-open — the fallback never calls `quality_gates`. **Order of operations:** land Kimi’s **fail-closed** fallback (and related data-quality fixes) **before** adding Claude’s symbol-quality HC guard.

### Cross-checks (independent reviewers, same payload pool)

- Crypto WR: Kimi ~31.5% (n≈508) ≈ Claude cycle-7 ~32% after exclusions.
- ~75.5% SL-hit rate (Kimi) aligns with strategy-wide negative PnL drift in Claude’s cycles.
- Last-10 HC ~20% WR (Kimi) aligns with Claude’s HC-leak flags (cycle 7).

### Revised “top bundle” for first mergeable PR (after prereq #0)

| Order | Item | Notes |
|-------|------|--------|
| **0** | Kimi **`fix/audit-data-quality-gates`** (fail-closed fallback + adjacent gates) | **Prerequisite** — merge/review before guards in `quality_gates.py` can be relied on under import failure. |
| **1** | **Symbol-quality HC guard** (`quality_gates.py` — high confidence + poor symbol history) | Claude cycles 4–7; stops elite/confidence leaks on drain symbols once #0 holds. |
| **2** | **`copy_hl_lb_None` emitter fix** | Parameter serialization; grep + caller fix. |
| **3** | **Σ `pnl_pct` UI relabel** (this plan §A / `renderCryptoPanel`) | Operator clarity; not a capital leak but high confusion. |

Cursor’s broader items (trust manifest vs `hc_filter.js`, `hc_gate_params.json` parity, `audit_pick_schema.py`, rolling HC impact) remain **follow-up PRs** or parallel work — Claude notes **symbol-quality** may outrank **trust-copy** for raw capital leak severity, but **#0 must still land first**.

### Optional follow-ups from same MD (not all in first PR)

- Alt-season / regime gate; `strategy_performance.json` writer regression; force-close rate metric; kill-list for `drawdown_recovery_rsi_*`; track-coverage investigation — see [`updates/multi_reviewer_feedback_2026-04-20.md`](e:/findtorontoevents_antigravity.ca/updates/multi_reviewer_feedback_2026-04-20.md) priority table.

---

## ChatGPT Codex — draft PR #283 (`codex/audit-all-asset-review`)

**Links:** [Draft PR #283](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/283) · branch `codex/audit-all-asset-review` · reported commit `b09068b95d`.

**Intent (Codex):** `/audit` was still treating raw **`PROVEN`** trust as standalone edge, **`calculate_smart_score()`** overweighted **confidence** globally despite asset-class drift, and **help copy** advertised stale trust/confidence claims. Codex recalibrates scoring/tiering across crypto, forex, commodities, equities, ETFs, bonds.

**Files touched (per author; reconcile on merge):**

| Area | File |
|------|------|
| Smart score + gates | [`audit_trail/quality_gates.py`](e:/findtorontoevents_antigravity.ca/audit_trail/quality_gates.py) |
| Payload / routing | [`audit_trail/dashboard_generator.py`](e:/findtorontoevents_antigravity.ca/audit_trail/dashboard_generator.py) |
| Display tiering | [`audit_trail/display_tiering.py`](e:/findtorontoevents_antigravity.ca/audit_trail/display_tiering.py) |
| Dashboard UI copy / wiring | [`audit_dashboard/template.html`](e:/findtorontoevents_antigravity.ca/audit_dashboard/template.html) |
| Doc | `updates/2026-04-20-audit-scoring-tiering-review.md` (land from PR; path may not exist on `main` until merged) |

**Behavioral changes (integrate into mental model for this plan):**

- **Smart score:** normalize percent-style confidence; confidence is a **light, asset-aware** calibration, not a heavy global lever.
- **Trust:** boost rank only when **forward evidence** exists; raw **`PROVEN`** no longer gets a large free bonus.
- **Active `/audit`:** `strong` and **`display_tier`** routing lean on **score + forward WR / trade count**, not raw `PROVEN` alone.
- **Help copy:** updated to match recalibrated trust/confidence story (overlaps plan §1 “trust copy vs enforcement” but from the **smart_score / tiering** side, not only `hcEdgeManifest`).

**Tests added (run after merge / when branch present):**

- `tests/test_audit_asset_aware_scoring.py`
- `tests/test_calculate_smart_score_recalibration.py`
- Plus existing: `tests/test_dashboard_hc_rules.py`, `node tests/test_hc_filter.js`

**Author verification checklist:** `python -m py_compile …`; pytest commands above; `git diff --check`.

**Empirical note (Codex):** `smart_score` Spearman vs outcomes on `recent_closed_all` ~**0.121 → ~0.167** after changes; **crypto confidence** still screened **anti-predictive**, supporting lighter confidence weighting.

**Merge order vs this plan:**

- **Same hot files as Kimi (#0):** `quality_gates.py`, `dashboard_generator.py`, `template.html`. **Rebase PR #283 onto current `main` after Kimi fail-closed lands** (or merge Kimi into #283), then resolve conflicts once — verify fail-closed fallback and Codex smart-score logic both hold.
- **Orthogonal to** Claude’s symbol-quality guard: can stack **Kimi → Codex → symbol-quality** (or **Kimi → symbol-quality → Codex** if #283 is slow to merge); avoid merging two independent `quality_gates.py` edits without a single conflict pass.
- **`fix-trust-parity` todo:** #283 may **partially** satisfy “stale trust claims” in **help copy** and **Python tiering**; still complete **`hcEdgeManifest` / `passesValidatedEdgePerClass` vs `hc_filter.js`** and **`hc_gate_params.json`** if #283 does not touch those paths.

**Todo:** `codex-pr-283-scoring-tiering`.

---

## RooCode — `fix/audit-scoring-optimizations`

**Branch:** `fix/audit-scoring-optimizations` → `main` (reported commit `a1bfa6f6ae`). **Doc:** [`updates/2026-04-20-audit-scoring-fixes.md`](e:/findtorontoevents_antigravity.ca/updates/2026-04-20-audit-scoring-fixes.md).

### Snapshot metrics cited (verify against payload; cite file+key in reports)

- Overall WR ~**43.4%**, total PnL% ~**-100%** with **TRXUSDT** concentration called out as outlier driver.
- **133** systems, **85** active picks, **~11,017** valid closed picks (RooCode narrative — re-validate on current `dashboard_data.json` / payload).

### Implemented on branch (per RooCode)

| Item | Detail |
|------|--------|
| **Deterministic ML scoring** | [`audit_dashboard/ml_pick_scorer.py`](e:/findtorontoevents_antigravity.ca/audit_dashboard/ml_pick_scorer.py) — remove `np.random` noise (aligns with Kimi / earlier audit notes). |
| **Score breakdown sync** | Composite weights in UI match actual `_buildScoreBreakdown` / scoring math (Roo: [`audit_dashboard/index.html`](e:/findtorontoevents_antigravity.ca/audit_dashboard/index.html)). |
| **Freshness weight** | **10% → 15%** (compensated per Roo; e.g. live PnL weight adjusted) — addresses stale-vs-fresh ranking called out in `best_picks_scoring_issue.md`. |
| **Exit price UI** | [`audit_dashboard/claudes_test.html`](e:/findtorontoevents_antigravity.ca/audit_dashboard/claudes_test.html) — missing exit → `—` not `$0.00`. |
| **Asset-class floors (Roo)** | CRYPTO **50**, EQUITY **50** (raised from 30), FOREX/COMMODITY/FUTURES/ETF/BOND **40**; **preferred pair** +10; **cross-asset confluence** +8. |

### Asset classification note

RooCode points at [`audit_trail/asset_classification.py`](e:/findtorontoevents_antigravity.ca/audit_trail/asset_classification.py) for class-specific config. This plan’s **freebuff** row on TP/SL inference still references [`alpha_engine/adaptive_tp_sl.py`](e:/findtorontoevents_antigravity.ca/alpha_engine/adaptive_tp_sl.py) — **both** can be valid for different layers (classification vs adaptive exits); do not conflate.

### Alerts / operator UX

Dashboard **performance alerts** (concentration e.g. TRXUSDT, forward degradation, freshness) should be cross-checked with **freebuff §1** (extreme numbers must cite ledger).

### `template.html` vs `index.html`

Repo rule (**CLAUDE.md**): prefer **[`audit_dashboard/template.html`](e:/findtorontoevents_antigravity.ca/audit_dashboard/template.html)** as the editable source; **`index.html`** may be generated or deployed separately. If Roo’s PR only changed `index.html`, **port the same edits to `template.html`** (or regenerate) before deploy so Cursor/local parity tests match production.

### Merge order vs Kimi / Codex

- **Overlaps:** `ml_pick_scorer.py` deterministic fix may already match `main` or Kimi branch — **diff before merge** to avoid duplicate/conflicting edits.
- **Mostly UI + thresholds:** can often merge **after Kimi #0** or in parallel if conflicts are trivial; **Codex #283** also touches `template.html` / scoring — **one rebase pass** may be needed if both land.

**Todo:** `roocode-audit-scoring-pr`.

---

## Explicitly out of scope for this PR (unless you expand)

- Full **α·Technical + β·Fundamental** composite with **sklearn GridSearch** on 30 days — no verified feature matrix in repo; would be speculative.  
- **Daily cron** pushing reports — optional follow-up workflow (`.github/workflows/`) after the script is stable.  
- Fetching **live** findtorontoevents.ca over HTTP in CI — prefer committed **`dashboard_data.json`** or workflow artifact for reproducibility.

## Execution order

1. **Prereq:** Ensure **fail-closed** `passes_active_gate` fallback when `quality_gates` import fails (Kimi PR / current tree) — verify in code review; without this, guards inside `quality_gates.py` do not run on that path.  
2. **RooCode:** Merge/review **`fix/audit-scoring-optimizations`** (scoring UI sync, freshness, ML scorer, `claudes_test` exit display, asset thresholds); confirm **`template.html`** carries any `index.html` changes.  
3. **Integrate [PR #283](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/283):** rebase/merge `codex/audit-all-asset-review` after steps 1–2 as needed; run Codex pytest additions + `test_hc_filter.js` + `validate_dashboard_parity.py` where applicable.  
4. Run `validate_dashboard_parity.py` + `backtest_hc_filter.py` on current data → baseline (refresh after merges).  
5. **Capital-leak bundle:** symbol-quality HC guard → `copy_hl_lb_None` fix → Σ `pnl_pct` relabel (+ mean/median/PF as in §A).  
6. Complete remaining **trust manifest + `hc_gate_params.json` + `dashboard_hc_rules.py`** parity if not covered by #283 / Roo.  
7. Add schema + rolling impact scripts; generate report.  
8. Open PR(s) to `main` with report + summary of HC UX fix and any metric deltas.
