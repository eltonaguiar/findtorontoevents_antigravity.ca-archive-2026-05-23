# Audit Score + Feature Edge Proposal (2026-04-22)

## Thesis

Yes, we should integrate ML scores and other predictive features into `findtorontoevents.ca/audit`, but the right unit is not "more visible columns." The audit pipeline needs a frozen **at-issue feature snapshot** on every pick so the closed book can answer a harder question:

**Did this score or feature add edge after controlling for asset class, strategy, and symbol-strategy context?**

That is the missing bridge between:

- **High Conviction** as a point-in-time filter
- **Track% / symbol-strategy WR** as an edge proxy
- **ML / TA features** such as `ml_score`, `gatekeeper_score`, `rsi_at_entry`, and `volume_ratio`

## What Already Exists In The Repo

The pipeline is closer than it looks.

- `audit_trail/dashboard_generator.py` already normalizes upstream score fields via `_extract_normalized_source_scores()`, including `ml_score`, `ml_composite_score`, `method_a_score`, `elite_score`, and related grades.
- The same generator already backfills TA aliases in `_enrich_tech_context_aliases()` so `rsi` / `vol_ratio` style fields become canonical `rsi_at_entry` and `volume_ratio`.
- Active-pick normalization already carries `regime_at_entry`, `rsi_at_entry`, `volume_ratio`, `agreement_count`, `consensus_count`, `sym_track_wr`, and `hf_conviction_tier`.
- `audit_dashboard/index.html` already exposes `Score`, `Trust`, `Track`, `FWD WR`, `RSI`, `VOL`, and `REGIME` in the active table.
- `audit_dashboard/hc_filter.js` already treats `hf_conviction_tier` as a stamped cohort contract rather than a cosmetic label.

So the immediate problem is not "we have no feature data."

The problem is that the **closed-side audit contract is still too thin** to measure whether those fields improve selection quality over time.

## Why High Conviction And Track% Are Not Enough

High Conviction and Track% should stay, but they should be treated as **cohorts to test**, not as final proof of edge.

- **High Conviction** is a point-in-time decision rule. It answers "would we have taken this trade?" It does not answer "which sub-features inside HC were actually doing the work?"
- **Track%** is useful because symbol-strategy WR is real market memory, but it does not isolate whether ML scores or TA context improved selection within the same combo.
- **ML scores** only matter if score bands outperform matched baselines after close. If they do not, they are ranking cosmetics, not edge.
- **RSI / volume / regime** only matter if they add incremental expectancy within the same asset class or strategy family.

The right posture is:

1. Keep the current cohorts.
2. Persist more feature state at issue time.
3. Audit incremental edge on the closed book.
4. Promote only the features that survive that audit.

## Current Gap

The repo already started solving this for some fields:

- `_CLOSED_PICK_KEEP_FIELDS` in `audit_trail/dashboard_generator.py` already keeps `ml_score`, `hf_conviction_tier`, `va_cohort_id`, `sym_track_wr`, `paper_trade`, and `entry_time`.

That is good, but it is not enough for the next question. The fields still missing or not clearly frozen at issue time are the ones needed to test whether the ranking stack itself adds value.

## Recommended Audit Contract

### 1. Keep Current Cohort Fields

These should remain part of the audit payload and the closed book:

- `hf_conviction_tier`
- `va_cohort_id`
- `verified_edge`
- `sym_track_wr`
- `paper_trade`
- `entry_time`

### 2. Add Missing Score Fields To Closed-Side Persistence

These should be retained on `recent_closed` so score-pocket edge can be measured after the trade resolves:

- `ml_composite_score`
- `method_a_score`
- `gatekeeper_score`
- `consensus_score`
- `agreement_count`
- `consensus_count`

Reason: today we can see some of these on active rows, but we cannot reliably answer "did `gatekeeper_score >= X` beat baseline?" on the closed book.

### 3. Add Missing Feature Context To Closed-Side Persistence

These should be frozen at issue time and persisted into `recent_closed`:

- `rsi_at_entry`
- `volume_ratio`
- `regime_at_entry`
- `_ic_htf`
- `_ic_strong`
- `confidence`
- `rr_ratio`

Reason: the dashboard already treats these as quality signals on the active book. If they are real signals, they should survive cohort testing on the closed book.

### 4. Add Symbol-Strategy Depth Fields

`sym_track_wr` alone is not enough. The audit should also keep:

- `sym_track_total`
- `sym_track_wins`
- `sym_track_losses`

Reason: edge should not be judged by WR alone. Sample size matters, especially for thin non-crypto cohorts.

### 5. Add Versioning

The audit needs a tiny amount of version metadata so future scoring changes do not poison historical comparisons:

- `feature_snapshot_version`
- `score_model_version`
- `feature_source_version`

Reason: if score math changes, we need to know whether a new edge pocket is real or just a schema/version boundary.

## Where To Wire This

### `audit_trail/dashboard_generator.py`

This is the main integration point.

- Expand `_CLOSED_PICK_KEEP_FIELDS` to include the missing score and feature fields above.
- Freeze the feature snapshot **after** overlay merges, not before. Otherwise `gatekeeper_score` / `consensus_score` will be absent from many rows.
- Keep the flat fields for UI simplicity, but also consider a compact `at_issue_feature_snapshot` dict if payload size stays reasonable.

### `ml_gatekeeper/gatekeeper.py`

- Keep `gatekeeper_score`, `ml_win_probability`, and pass/fail status stable and versioned.
- Avoid silent formula drift without bumping a version field.

### `ml_consensus/consensus.py`

- Treat `consensus_score` as another candidate feature band to audit, not as self-validating edge.
- Persist it so agreement-vs-outcome claims can be re-tested after each scoring revision.

### `tools/edge_by_asset_class.py`

This should become the first reusable audit surface for feature-edge work.

Suggested extension:

- add score-band analysis
- add feature-band analysis
- add symbol-strategy cohort analysis
- add incremental edge tables relative to same-asset baseline

If that file becomes too broad, split out a dedicated tool such as `tools/audit_feature_edge.py`.

### `audit_dashboard/index.html`

Do not overbuild the UI first. Start with export + cohort reports, then add optional dashboard panels for:

- score-band edge
- ML-band edge
- RSI-band edge
- volume-band edge
- symbol-strategy edge

### `.github/workflows/audit-dashboard.yml`

If a new audit script is added under `tools/` or a new generator path is introduced, its exact path must be added to the workflow `push.paths` list. The repo explicitly avoids broad globs here to prevent deployment loops.

## Suggested Edge Questions

These are the first questions the audit should answer once the schema is in place.

### Score Stack

- Does `ml_score` improve WR / PF inside the same asset class?
- Does `gatekeeper_score` outperform raw `elite_score` on the same strategies?
- Does `consensus_score` help after controlling for `agreement_count`?
- Do score pockets differ by asset class instead of one global threshold?

### Symbol-Strategy Edge

- Which `(symbol, strategy)` combinations keep positive edge over rolling windows?
- Does ML improve selection inside already-good symbol-strategy combos, or is Track% already doing most of the work?
- Where do we have "missed edge" cases: low score, positive realized expectancy?

### Technical Context

- Do RSI bands matter by asset class?
- Does `volume_ratio` improve expectancy only for specific strategy families?
- Does `regime_at_entry` meaningfully help outside crypto?
- Does HTF alignment add edge after controlling for trust and forward WR?

### Cohort Crosses

- `hf_conviction_tier x ml_score_band`
- `asset_class x gatekeeper_score_band`
- `strategy_family x rsi_band`
- `symbol_strategy_track_band x volume_ratio_band`

The objective is not to find one magic threshold. The objective is to find **conditional edge pockets** worth promoting into live gates.

## Graduation Standard

No new field should become a live gate just because it "looks good" on a few trades.

Suggested promotion bar:

- minimum sample threshold by cohort
- positive expectancy net of fees
- PF above baseline
- Wilson lower bound above break-even or above peer cohort
- survives stratification by asset class and strategy family
- remains positive on rolling recency windows, not only all-time

Until then, every new feature should be **shadow-audited first**.

## Rollout Order

### Phase 1: Persistence

- Expand closed-side field retention.
- Freeze feature state after overlays.
- Add version fields.

### Phase 2: Measurement

- Generate baseline reports for score bands, feature bands, and symbol-strategy cohorts.
- Compare to existing High Conviction / Track% cohorts.

### Phase 3: Dashboard

- Add cohort summaries and export filters under `/audit`.
- Keep them descriptive before making them prescriptive.

### Phase 4: Promotion

- Promote only the fields that show stable incremental edge.
- Re-tune High Conviction / Smart Picks only after the audit proves value.

## Recommendation

Treat High Conviction as the first generation of edge discovery, not the last one.

The next step is not to replace it with ML scores or RSI filters. The next step is to make `/audit` the place where those fields are **persisted, measured, and either proven or rejected**.

That gives us a coherent hierarchy:

- **Track%** tells us whether the symbol-strategy combo has memory.
- **High Conviction** tells us whether the current trade passed our live quality stack.
- **ML / RSI / volume / regime** tell us whether we can improve selection inside those cohorts.

That is the cleanest path to finding real edge instead of collecting more columns.
