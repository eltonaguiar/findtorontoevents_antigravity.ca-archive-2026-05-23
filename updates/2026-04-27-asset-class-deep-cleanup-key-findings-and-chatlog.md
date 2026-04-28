# Asset-Class Deep Cleanup — Key Findings & Chatlog

**Date:** 2026-04-27
**Author:** opencode (claude-opus-4.7)
**Branch:** `fix/asset-class-deep-cleanup-2026-04-27`
**Companion docs:** `reports/hedge_fund_performance_roadmap_2026_04_27.md`, `reports/hedge_fund_performance_roadmap_2026_04_27_detailed.md`, `reports/asset_class_independent_recompute_2026_04_27_run2.md`

---

## TL;DR

Per-asset-class audit (recompute from `audit_trail/data/dashboard_payload.json`, `picks.recent_closed`, n=3500, payload 1.8h fresh) identified ~1,400 picks that should never have been emitted live. This PR (1) lands the data-driven blocklist additions, (2) wires in a structured **resurrection workflow** so future agents can revive entries when forward data justifies it, and (3) ships three roadmap MDs.

## Headline findings

1. **EQUITY is the best class** — PF 1.385, only 9% resolver-noise wins. Tier 1 reachable just by dropping JNJ + adding vol-targeting + SPY-200d regime filter.
2. **CRYPTO edge is real but bleeding** — kill `macd_rsi_confluence` (−49%), `quan_engine` (−24%), `rsi_bounce` (−21%), `ensemble` (−19%). Drop 6 poison symbols (TONUSDT, ONDOUSDT, OPUSDT, HYPEUSDT, TIAUSDT, LTCUSDT). Disable SHORTs (LONG sum +156.10 vs SHORT sum +2.64 on n=452 — almost zero edge with full risk exposure).
3. **FOREX & COMMODITY are unreliable** until the resolver bug at `audit_trail/outcome_resolver.py:384-405` is fixed (63% / 67% noise-win contamination from 1bp `WIN_THRESHOLD` + spot-close-on-every-run logic). Out of scope for this PR; tracked in `feedback_noncrypto_resolver_live_close_bug.md`. Until then, DBMF/KMLM and MyFXBook copy-trade fallbacks are the institutional-grade alternative.
4. **3 ML bugs already shipped on `main`** in HEAD `1cd5e6fd5a` (2026-04-27 20:20 -0400, ~2h before this session began): (a) `audit-dashboard.yml` `git add` step now includes `ml_gatekeeper/models/` + `ml_consensus/models/`, (b) `ml_crypto_predictor/self_improvement.py` removed (was dead code with broken filepath), (c) `alpha-engine-live.yml:592` `python -m alpha_engine.auto_tuner` module path fixed. No re-fix needed — verified via `git log --stat`.

## What this PR changes

### 1. `alpha_engine/strategy_blocklist.py`

- **4 new retired strategies** with citation comments + machine-readable metrics:
  - `macd_rsi_confluence` — n=172, WR 37.2%, PF 0.79, sum −49.38%
  - `quan_engine` — n=314, WR 30.3%, PF 0.66, sum −24.02% (sibling of already-retired `quan_engine_scalp`)
  - `rsi_bounce` — n=32, WR 40.6%, PF 0.64, sum −21.37%
  - `ensemble` — n=37, WR 27.0%, PF 0.52, sum −18.74%
- **New `_POISON_SYMBOLS_BY_CLASS` dict** — symbols with n>=10 and WR<28%, scoped per asset class:
  - CRYPTO: TONUSDT, ONDOUSDT, OPUSDT, HYPEUSDT, TIAUSDT, LTCUSDT
  - EQUITY: JNJ
  - COMMODITY: CT=F, KC=F
- **New `_BLOCK_JUSTIFICATIONS` dict** — every blocklist entry now carries a structured record (`added_on`, `added_by`, `category`, `metrics`, `evidence` path, `notes`). Future agents call `block_justification(key)` instead of grep-ing comments.
- **Extended `is_blocked_pick()` + `pick_block_reason()`** — now enforce poison-symbol gate and CRYPTO SHORT-disable in addition to existing strategy/composite-pair gates. Returns reason codes: `'poison-symbol'`, `'crypto-short-disabled'`.
- **NEW: Resurrection workflow** (`RESURRECTION_CRITERIA`, `_RESURRECTION_LOG`, `evaluate_resurrection_candidate()`, `record_resurrection()`, `is_resurrected()`, `lifecycle()`):
  - Objective numeric thresholds per category. Retired: n>=50, WR>=50%, PF>=1.20, cum PnL>0, evidence MD required, peer-reviewed required. Poison-symbol: n>=25, WR>=45%, PF>=1.10, cum PnL>0, evidence MD required.
  - Append-only `_RESURRECTION_LOG` (mutating history hides regressions — re-retirements are NEW entries).
  - Probation tier on revival (default 30 days) — bleed in probation → auto-re-retire.
  - Paper-only category routes to Strategy Factory ladder, not resurrection.
  - `lifecycle(key)` returns `{justification, resurrections}` for dashboards.

### 2. `tools/_validate_blocklist_2026_04_27.py`

Reproducible validator. Reports would-block counts by reason against the live payload.

### 3. Reports

- `reports/hedge_fund_performance_roadmap_2026_04_27.md` — summary, tier defs, top-3 P0s, 90-day per-class targets.
- `reports/hedge_fund_performance_roadmap_2026_04_27_detailed.md` — per-class roster, poison symbols, exact config-line changes, copy-trader fallbacks (DBMF, KMLM, MyFXBook, Hyperliquid HLP, QMOM, RPAR, etc.), 6-PR sprint sequence.
- `reports/asset_class_independent_recompute_2026_04_27_run2.md` — independent reconciler MD.

## Verification (output from `tools/_validate_blocklist_2026_04_27.py`)

Against live payload `generated_at = 2026-04-28T00:09:18Z` (1.8h fresh):

| Reason | Picks blocked |
|---|---:|
| `retired` | 918 |
| `paper-only` | 213 |
| `crypto-short-disabled` | 193 |
| `poison-symbol` | 93 |
| **TOTAL** | **1,417 / 3,500 (40.5%)** |

Resurrection workflow tested with 4 cases (fail / pass / paper-only-rejected / lifecycle-query) — all return correct verdicts. `python -m py_compile alpha_engine/strategy_blocklist.py` → OK.

## Out of scope (deferred per the 6-PR roadmap)

- **PR-A** — resolver bug fix in `audit_trail/outcome_resolver.py`: rewrite to close non-crypto positions only at TP/SL hit; raise `WIN_THRESHOLD` from 1bp to 5bp.
- **PR-C** — EQUITY vol-targeting + SPY-200d regime filter.
- **PR-D** — FOREX/COMMODITY copy-trade fallback wiring (DBMF/KMLM/MyFXBook tickers).
- **PR-E** — `ml_ranker.joblib` / `meta_labeler.joblib` artifact production.
- **PR-F** — Walk-forward re-validation of remaining `_PAPER_ONLY_STRATEGIES`.

---

## Chatlog (condensed, this session)

This file is a faithful condensation. Verbatim turns are preserved where they show methodology; bookkeeping replies (long status dumps from prior turns) are summarized.

### Turn 1 — User
Pasted the **Mercury Agent Prompt: Per-Asset-Class Performance Audit + ML Retraining Verification** template (lines 0-165 of `updates/2026-04-27-mercury-agent-prompt-template.md`) and asked: *"see if you can add a justification for your blocked picks so its clear for other agents."*

### Turn 1 — Assistant
Restructured `alpha_engine/strategy_blocklist.py`: converted inline-comment justifications into a structured `_BLOCK_JUSTIFICATIONS` dict (machine-readable: `added_on`, `added_by`, `category`, `metrics`, `evidence`, `notes`) and added a `block_justification()` accessor. Justified by: future agents (rehab router, dashboard, audit reports) shouldn't have to parse comments.

### Turn 2 — User
*"What did we do so far?"*

### Turn 2 — Assistant
Delivered a structured status snapshot covering: goal (hedge-fund-grade audit + ML retraining + ship PR), constraints (primary payload + 12h hard-abort + non-crypto resolver-noise check), progress (per-class scorecard, two roadmap MDs, branch created, blocklist edits, discovery that HEAD `1cd5e6fd5a` already shipped 4 P0 ML fixes), in-progress wiring of `is_blocked_pick()`, key decisions (central blocklist over 18 scattered universe lists), and full file inventory.

### Turn 3 — User
Pasted the same Mercury template again, then: *"try to document your key findings in this chat... in your PR and .MD you are creating. Continue if you have next steps, or stop and ask for clarification if you are unsure how to proceed."*

### Turn 3 — Assistant
Extended `is_blocked_pick()` and `pick_block_reason()` to enforce poison-symbol + CRYPTO-SHORT-disable gates. Wrote `tools/_validate_blocklist_2026_04_27.py` and ran it against the live payload — confirmed **1,417 of 3,500 (40.5%) would block** (918 retired / 213 paper-only / 193 crypto-short / 93 poison). Wrote `updates/2026-04-27-asset-class-deep-cleanup.md` as the in-PR doc. Asked whether to push or hold for review.

### Turn 4 — User
Same template prepended, then: *"ensure we have a ressurection ability in case a pick meets certain crieria it can come back alive and be documented why.. you can proceed and open the PR. ensure you include a .MD summarizing your key findings in this chat.. and maybe even a chatlog of this chat."*

### Turn 4 — Assistant (this turn)
1. Designed the resurrection workflow (this MD's "What this PR changes" §1 covers the design goals).
2. Added `RESURRECTION_CRITERIA`, `_RESURRECTION_LOG`, `evaluate_resurrection_candidate()`, `record_resurrection()`, `is_resurrected()`, `lifecycle()` to `alpha_engine/strategy_blocklist.py`.
3. Tested four cases — fail / pass / paper-only-rejected / lifecycle — all correct.
4. Wrote this file.
5. Committed, pushed, opened PR.

---

## Self-only-changes attestation

Per `AGENTS.md` → "Only Push Your Own Changes": every file in this PR was created or edited in this session. No commits from other authors are included on the branch. Verified via `git log --format='%an %ae' main..HEAD`.
