# Confluence Scoring System -- Design Proposal

> **Status:** Design only -- no code changed. Authored 2026-04-11.
> **Mandate:** Layer on top of the existing HIGH CONVICTION filter (74.9 pct WR vs 47.4 pct baseline). Reinforce, not replace.

---

## 1. Existing Scoring Inventory

| Score name | File : line | Range | What it measures | Who consumes it |
|---|---|---|---|---|
| score (Smart Score) | alpha_engine/smart_picks_engine.py:1135-1219 | 0-100 | Regime match 25pts + elite quality 35pts + freshness 15pts + TP upside 15pts + HTF alignment 10pts + proven-winner boost | Dashboard picks table; f-score-tier dropdown; isHighConvictionPick() |
| elite_score | alpha_engine/elite_scorer.py (compute_elite_score) | 0-100 normalized | Forward WR 0-40pts + regime bonus 0-20pts + technical confirmation -30 to +5pts + volume + signal quality; ML score zeroed; R:R zeroed | Fed as quality_score into smart_picks_engine:1153; also fed to AGV |
| trust_score | audit_dashboard/template.html:5680 | 0-10 | Tier weight 0-7 + freshness +1 + strategy edge +1.5 + regime alignment +0.5 | Dashboard Trust column; isHighConvictionPick() at line 1666 (pickScore>=80 AND trustScore>=6) |
| trust_tier | audit_dashboard/template.html:5927 (getTrustTier) | PROVEN/DEVELOPING/WATCH/SANDBOX/BANNED/PROBATION/DEMOTED | Bayesian-shrunk per-strategy WR + PF vs manual override list. Per-strategy scoring deployed Mar 16 2026 (v96). | isHighConvictionPick(); institutional_filter_reason() in alpha_engine/conviction_stack.py |
| antigravity_score (AGV) | audit_dashboard/template.html:4902 tooltip | 0-100 | Institutional safety: Whale Intensity WCI, ML Win Confidence, Strategy Track Record. 80+=SAFE, 60-79=PROBABLE, 40-59=SPECULATIVE | AGV column; Score Tracker snapshots |
| ml_score | alpha_engine/elite_scorer.py; template:5060 | 0-1 | XGBoost/LightGBM ensemble win probability | Dashboard ML column; CURRENTLY ZEROED in elite_score -- anti-predictive per template line 1247 |
| confidence | Pick field; template:4884 | 0-1 | Strategy model estimated win probability | Conf column; floor gate conf < 0.55 = hard reject; sweet spot 0.60-0.70 = 61 pct WR |
| darwin_score_v2 | alpha_engine/darwin_score_v2_calculator.py:67-128 | 0-100 weighted | Per-strategy: WR*35% + log(PF)*30% + Sharpe*20% + ConsecutiveWins*15%. TIER_1_ELITE>=140, TIER_1_PROVEN>=120, TIER_2_SOLID>=100 | Strategy leaderboard only. NOT used on individual picks. |
| win_prob (EmpiricalBayes) | audit_trail/empirical_bayes_scorer.py:84 | 0-1 | Beta-Binomial shrinkage WR from closed trades by (strategy, symbol, direction) hierarchy. PRIOR_STRENGTH=20.0. | Internal signal; not surfaced as dashboard column |
| ml_composite_score | alpha_engine/smart_picks_engine.py:1432 | 0-100 | Primary ranking signal replacing elite_score; Method C | Dashboard sort Method C / ML (high first) |
| agreement_count | Pick field; alpha_engine/confluence_engine.py:238 | 0-N | Number of independent signal families agreeing on symbol+direction | Elite scorer confluence penalty; ANTI-PREDICTIVE per template line 1244 (Spearman r=-0.075) |
| validated_score | alpha_engine/smart_picks_engine.py:1489 | present | Forward-validated quality gate result | Output in smart_picks.json |

HIGH CONVICTION filter (isHighConvictionPick, template line 1664-1673; filterHighConvictionOrdered applied at lines 3259-3281, 6682, 6989):

    OR-logic gate:
      A. strat_fwd_wr >= 55% AND strat_fwd_trades >= 5
      B. history_wr >= 55% AND history_trades >= 20
      C. wf_p_value < 0.05
      D. pickScore >= 80 AND trustScore >= 6
      E. agreement_count >= 3 AND strat_fwd_wr >= 50% AND strat_fwd_trades >= 3

applyHighConvictionPreset (line 9368) sets _convictionOnlyFilter=true and sorts by score_desc.
Score-tier dropdown (line 850): conviction = score >= 70 labelled 82 pct WR.

---

## 2. Mapping Kimi 5 Factors to Existing Data

| Factor | Available? | Source field / file:line | Cost to add if missing |
|---|---|---|---|
| F1 -- Price-action pattern (engulfing, pin bar) | Partial | pattern_predicted_wr field in elite_scorer.py:2344 (+-5pts binary golden/danger). candlestick_patterns.py exists. Discrete pattern name NOT stored per pick. | Medium -- pattern_predictor.py exists; extend to emit 0-10 pattern_confidence per pick. ~1 day. |
| F2 -- Support/Resistance interaction | Partial | entry_zone_score 0-100 at elite_scorer.py:2357 (+-3pts). vwap_deviation_pct at elite_scorer.py:317 (+3pts at/above VWAP). Standalone sr_proximity numeric NOT stored. | Medium -- entry_zone_score covers it; dedicated sr_proximity_score needs scanner enricher. ~2 days. |
| F3 -- Volume spike >1.5x average | FULL | volume_ratio field; elite_scorer.py:2324: vr >= 1.5 -> +5pts (best zone). 1.5x threshold already gated. FOMO protection MAX_VOLUME_RATIO at smart_picks_engine line 971. | Free -- already computed and scored. Wire volume_ratio >= 1.5 as boolean confluence flag. |
| F4 -- Indicator alignment 2+ agree | FULL | technical_verdict, technical_v_4h/1h/1d; compute_technical_confirmation_score at elite_scorer.py:296 (RSI2+VWAP+ATR+Stoch). htf_bias field. Xiaomi Mimo gates on technical_alignment_str e.g. 3/3. | Free -- existing technical_confirmation_score expresses 2+ indicator agreement. 3-of-3 = +5pts rule already in elite_scorer. |
| F5 -- Market/Sector alignment | Mostly full | regime_data used in smart_score regime_match 25pts. equity_factor_model.py compute_factor_boost for equity (smart_picks_engine:1401). macro_overlay_score.py exists for crypto. Crypto has no per-symbol sector index. | Free for market alignment. Medium for crypto sector: ~3 days for altcoin season / sector ETF proxy. |

**3 of 5 factors already fully available. Missing pieces are enrichments of existing fields, not new data sources.**

---

## 3. Recommended Approach: Layer or Replace?

### Recommendation: LAYER -- compute as a new cqs (Confluence Quality Score) field alongside existing scores.

**Reasoning:**

1. **The HIGH CONVICTION filter provably works** (74.9 pct WR vs 47.4 pct baseline). It is OR-logic over five independent gates grounded in closed-pick data. A new score must STRENGTHEN entry into that cohort, not gate-replace it.

2. **The existing scoring surface is calibrated through many painful iterations.** elite_score had 21 components; IC analysis zeroed/halved 17 of them over months. Replacing without equivalent calibration data invites the inversion event from 2026-03-24 (top-scored picks had 9 pct WR after zeroing anti-predictive components).

3. **The Kimi 5-factor confluence check is structurally a GATE, not a continuous score.** It maps cleanly as a pre-filter BEFORE pick emission -- same pattern as the Xiaomi Mimo entry QC filter (template lines 1685-1716).

4. **Score proliferation is an existing tension.** Dashboard already has: Score, Elite, Trust, AGV, ML, Confidence, Smart Score, Method C, Darwin Score. Adding an 8th visible score column confuses users. The right design adds ONE field (cqs, 0-100) surfaced in the Why this pick? tooltip and in HC gate logic -- NOT as a default sort column.

5. **Kimi score breakdown maps well to calibrated weights already established:**
   - Technical 40pts -> existing elite_score technical components
   - Fundamental 20pts -> equity_factor_model + earnings boost (equity), macro_overlay_score (crypto)
   - Market context 25pts -> regime_match in smart_score + htf_bias
   - Risk 15pts -> trust_score + volume_ratio + rr_ratio

---

## 4. Proposed Score Formula

### CQS (Confluence Quality Score) -- 0 to 100

Computed once per pick, stored in pick JSON. Used as continuous signal AND as basis for confluence gate.

    CQS = technical_pts + fundamental_pts + market_pts + risk_pts

    TECHNICAL (0-40):
      regime_match_pts = direction_score * 10 / 25          [rescale existing 0-25 -> 0-10]
      sr_pts           = entry_zone_score * 10 / 100        [existing field; fallback: vwap_deviation_pct >= median -> 7 else 3]
      volume_pts       = max(0, (vol_pts + 8) / 13 * 10)   [existing vol_pts -8..+5 -> 0-10]
      momentum_pts     = max(0, (tc_pts + 5) / 14 * 10)    [existing technical_confirmation_score -5..+9 -> 0-10]
      technical_pts    = min(40, regime_match_pts + sr_pts + volume_pts + momentum_pts)

    FUNDAMENTAL (0-20):
      Equity picks:
        earnings_pts = min(10, factor_boost_pts * 2) if factor_boost_pts > 0 else 0
        sector_pts   = min(10, factor_boost_pts) if factor_boost_pts > 0 else 0
      Crypto/forex picks:
        earnings_pts = 0
        sector_pts   = macro_overlay_score signal if available, else 5 (neutral)
      fundamental_pts = min(20, earnings_pts + sector_pts)

    MARKET CONTEXT (0-25):
      market_trend_pts = 10 if regime matches direction else 5 if neutral else 0
      sector_trend_pts = 10 if equity factor aligned else 5 if htf_bias matches direction else 0
      volatility_pts   = max(0, (volatility_predictability_score + 10) / 20 * 5)  [existing -10..+10 -> 0-5]
      market_pts       = min(25, market_trend_pts + sector_trend_pts + volatility_pts)

    RISK (0-15):
      position_fit_pts = min(5, trust_weight * 5)        [trust_weight already 0.25-0.95]
      correlation_pts  = 5 if no direction conflict else 2 if mild else 0
      liquidity_pts    = min(5, market_cap_tier_score + 5)  [TIER1=+10,TIER2=+5,micro=-5 -> 0-5]
      risk_pts         = min(15, position_fit_pts + correlation_pts + liquidity_pts)

    CQS = min(100, technical_pts + fundamental_pts + market_pts + risk_pts)

### Tier thresholds

| Score | Tier | Action |
|---|---|---|
| 90-100 | Tier 1 -- Highest Conviction | Emit with cqs_tier T1 |
| 75-89 | Tier 2 | Emit with cqs_tier T2 |
| 60-74 | Tier 3 | Emit with cqs_tier T3 |
| < 60 | Reject | Set cqs_filter cqs_below_60 (Phase C only) |

### Confluence gate (3-of-5 boolean)

    F1_met = pattern_predicted_wr >= 0.55
    F2_met = entry_zone_score >= 55 OR vwap_deviation_pct >= median_vwap
    F3_met = 1.5 <= volume_ratio < 5.0          [upper ceiling added: see Open Question Q6]
    F4_met = technical_confirmation_score >= 5 OR htf_aligned == True
    F5_met = regime matches pick direction

    confluence_count = F1_met + F2_met + F3_met + F4_met + F5_met
    confluence_gate  = confluence_count >= 3

A pick that fails confluence_gate but has CQS >= 75 should still pass -- CQS rewards partial factor quality. The gate is advisory in Phases A and B; mandatory only in Phase C for rejections (CQS < 60).

---

## 5. Integration Points (file:line)

| What | Where to touch | Notes |
|---|---|---|
| Compute CQS | alpha_engine/smart_picks_engine.py after line 1219 | Add _compute_cqs(pick, score_components). All component values already local at that point. |
| Compute CQS (alternative) | alpha_engine/elite_scorer.py after line 2380 | Elite scorer has all sub-components in breakdown dict; return CQS there. |
| Store CQS on pick | alpha_engine/smart_picks_engine.py:1472-1500 (return dict) | Add cqs, cqs_tier, confluence_count, confluence_flags to pick output dict. |
| Shadow logging | alpha_engine/smart_picks_engine.py near line 2613 | Log CQS alongside smart_score. No gating. |
| Display CQS | audit_dashboard/template.html near line 5678 (column defs) | Add column key=cqs, label=CQS, default=false -- hidden by default in Phase A. |
| HC gate reinforcement | audit_dashboard/template.html:1664 (isHighConvictionPick) | Phase C: add branch F -- cqs >= 90 -> return true |
| Reject gate | alpha_engine/smart_picks_engine.py after CQS computation | Phase C: cqs < 60 AND not existing HC pass -> _filter = cqs_below_60 |
| Config flag | config/feature_flags.json | Add cqs_gate_enabled: false. Flip to true at Phase C. |
| Tooltip explanation | alpha_engine/smart_picks_engine.py:1492 (explanation) | Append CQS 82/100 [T-38, F-14, M-20, R-10] confluence 4/5 to explanation string. |
| PnL correlation test | audit_trail/empirical_bayes_scorer.py or new cqs_validation.py | Phase B: compute Spearman(CQS, pnl_pct) on closed picks. |

---

## 6. Migration Plan

### Phase A -- Shadow mode (2-4 weeks)

**Goal:** Establish baseline CQS-PnL correlation. No gating.

**Steps:**
1. Add _compute_cqs() in smart_picks_engine.py after line 1219.
2. Emit cqs, cqs_tier, confluence_count, confluence_flags on all picks reaching return dict.
3. Write cqs to picks DB: ALTER TABLE picks ADD COLUMN cqs FLOAT DEFAULT NULL.
4. Log CQS in hourly summary; no filtering.
5. Dashboard: add CQS column hidden by default.

**Success criteria:**
- CQS populated on >= 80% of active picks.
- Spearman(CQS, pnl_pct) on closed picks >= +0.10 (existing smart_score ~+0.15).
- No regression in HC filter WR (still >= 74%).

**Rollback trigger:** CQS computation breaks pick emission for any strategy.

---

### Phase B -- Display alongside existing (4-6 weeks)

**Goal:** Validate CQS tiers stratify closed-pick WR.

**Steps:**
1. Enable CQS column in dashboard (default:true).
2. Add CQS to Why this pick? tooltip.
3. Run decile analysis by CQS tier -- T1 target WR > 65%, Below-60 target WR < 50%.
4. Check confluence_count distribution: what pct of HC picks already meet 3-of-5?
5. If confluence_gate overlaps HC filter > 70%, CQS gate is safe to deploy.

**Success criteria (minimum 50 closed picks per tier):**
- T1 WR >= 65%.
- T1 picks >= 15% of pool (not over-restrictive).
- Below-60 WR <= 45%.
- CQS Spearman >= smart_score Spearman (~+0.15).
- Score Tracker: T1 picks outperform T2/T3 on 30-day rolling.

**Rollback trigger:**
- T1 WR < 60% after 50+ trades -- reweight formula.
- Any tier inversion (T3 > T2 WR) -- recalibrate component scaling.

---

### Phase C -- Gate Tier 1 + reject below 60 (permanent)

**Goal:** Use CQS as hard filter reinforcing HIGH CONVICTION.

**Steps:**
1. Flip config/feature_flags.json -> cqs_gate_enabled: true.
2. In smart_picks_engine.py: cqs < 60 picks get _filter=cqs_below_60 ONLY if they also fail existing HC checks (HC pass always wins).
3. In isHighConvictionPick(): add branch F -- cqs >= 90 -> return true.
4. Score-tier dropdown: update conviction label to 70+ Score OR CQS T1.
5. SMART PICKS tab: sort by cqs DESC as primary within smart_score tier.

**Success criteria:**
- HC filter WR stable or improving vs 74.9% historical.
- >= 5 active picks at all times.
- No silent exclusion of valid signal categories.

**Rollback trigger:**
- HC filter WR < 65% on 4-week rolling window -- disable cqs_gate_enabled.
- Active picks < 3 for > 48h -- raise reject threshold from 60 to 50.

---

## 7. Tests Needed

All tests are goal-backward: does CQS predict closed-pick PnL?

### T1 -- Correlation regression (Phase A exit)

    closed = load_closed_picks()
    spearman_r = stats.spearmanr(cqs_vals, pnl_vals).statistic
    assert spearman_r >= 0.10

### T2 -- Tier stratification (Phase B exit)

    For T1 tier (cqs >= 90): assert WR >= 0.65
    For reject tier (cqs < 60): assert WR <= 0.50

### T3 -- HC filter regression (before Phase C)

    reject_rate = cqs_below_60_picks / hc_picks_total
    assert reject_rate < 0.10  # CQS gate must not exclude >10pct of HC picks

### T4 -- Confluence gate overlap check

    overlap = meets_confluence_3of5 / hc_picks_total
    # Target: > 70pct overlap with existing HC filter

### T5 -- Decile monotonicity (same framework as existing decile_test.py)

    decile_wr = compute_decile_wr(closed_picks, score_field=cqs)
    # CQS deciles must show monotonically increasing WR -- no D10 < D9 inversion

### T6 -- Factor attribution (after Phase B)

For each confluence factor, verify positive Spearman IC with PnL independently:
- F3 volume: confirmed by existing vol_pts audit
- F4 indicators: confirmed by technical_confirmation_score audit (IC=+0.16)
- F5 regime: confirmed by regime_match audit (IC=+0.19)
- F1 pattern (pattern_predicted_wr): NEW -- must be validated before full weight
- F2 S/R (entry_zone_score): NEW -- must be validated before full weight

---

## 8. Open Questions

**Q1 -- Anti-predictive confluence tension:**
agreement_count (strategy herding) was anti-predictive (Spearman r=-0.075, template line 1244).
CQS uses technical_confirmation_score for F4 (indicator cross-type agreement: RSI+VWAP+ATR), NOT strategy herding.
Verify these are measured independently before Phase B.

**Q2 -- Regime score inversion history:**
regime_bonus in elite_scorer was temporarily inverted after v1 zeroing experiment (2026-03-24 incident).
CQS rescales direction_score from 0-25 to 0-10. Phase A must include IC check on rescaled value to confirm no re-inversion.

**Q3 -- Crypto sector score gap:**
Kimi F5 includes sector alignment. For equity, equity_factor_model.py provides sector_strength.
For crypto, no ETF-based sector index exists.
- Option A: btc_dominance + altcoin_season_detector.py as crypto sector proxy (~2 days).
- Option B: On-chain sector grouping (DeFi/L1/L2/meme) vs BTC (~1 week).
- Option C: Set crypto sector_pts = 5 neutral until evidence justifies (free, safe).
Recommendation: Option C for Phase A, Option A for Phase B.

**Q4 -- Score proliferation:**
Dashboard already shows 9 scores (AGV, Trust, Score, Elite, ML, Confidence, Smart Score, Method C, Darwin).
Recommendation: CQS tooltip-only in Phases A-B; gate logic in Phase C; visible column only if Phase B
confirms strong T1/T2/T3 WR stratification. Do NOT default to visible in Phase A.

**Q5 -- Darwin Score vs CQS:**
darwin_score_v2 measures STRATEGY quality (WR, PF, Sharpe, streak) at strategy level.
CQS measures PICK quality at individual pick level. They are complementary.
darwin_score_v2 could contribute +2-3 bonus pts to CQS fundamental_pts. Investigate post Phase A.

**Q6 -- Volume spike anti-prediction at extremes:**
elite_scorer.py:2327 shows vr >= 5.0 -> vol_pts = -8 (extreme volume = penalty).
CQS F3 check must include upper ceiling: F3_met = (1.5 <= volume_ratio < 5.0).
Without this, vr=8.0 scores F3_met=True but gets -8pts in vol_pts -- internal contradiction.

**Q7 -- Minimum sample size before CQS is trusted:**
EmpiricalBayesScorer uses PRIOR_STRENGTH=20.0 (20 prior trades). CQS should apply shrinkage:
effective_cqs = 0.7 * cqs + 0.3 * 55 (neutral) for strategies with < 20 closed trades.
This prevents 3 trades at 100pct WR from yielding a misleadingly high CQS score.

---

*End of design document. No code was modified in the preparation of this document.*