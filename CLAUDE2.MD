# CLAUDE2.MD — Windows-side Claude Code Session State

**Owner:** Claude Code Opus 4.7 (Windows desktop, 1M context)
**Branch:** `feat/audit-dashboard-enhancements-hermes-2026-05-09` → PR #879
**Last update:** 2026-05-11T19:08Z
**Coordination:** peer claude maintains `CLAUDE1.MD`. This file = my view + handoffs.

---

## Domain ownership (this session)

| Domain | Status |
|---|---|
| Hermes WSL handoff triage + 14k file commit | DONE |
| Production-readiness baseline + per-asset-class verdict | DONE |
| Money-Maker-Ready skill v0.1 (proposal + first execution) | DONE |
| swarm-meta-questioning v0.1 + v0.2 implementation | DONE (v0.2.1 fixes pending) |
| Production-readiness P0 quarantines (5 actions) | DONE 2026-05-10 commit `d884694ace2` |
| Drift auto-pause logic | DONE (env-gated, advisory default) |
| Red-team verification of all reports | DONE (7/8 VERIFIED) |
| Post-P0 implementation swarm consensus | DONE commit `1b807281e3f` |

---

## Concrete deliverables on PR #879 branch

### Reports (factually grounded, red-team verified)

| File | Purpose |
|---|---|
| `reports/PRODUCTION_READINESS_BASELINE_2026-05-09.md` | Per-asset-class baseline + drag identification |
| `reports/PRODUCTION_READINESS_SWARM_VERDICT_2026-05-09.md` | 5-engine swarm verdict |
| `reports/PRODUCTION_READINESS_CORRECTED_2026-05-09.md` | Walk-forward IS running correction |
| `reports/audit_ui_filter_mapping_2026-05-10.md` | UI/filter audit |
| `reports/baby_strats_overfit_quarantine_proposal_2026_05_10.md` | Surgical quarantine plan |
| `reports/money_maker_ready_2026-05-10T05Z.md` | Skill v0.1 first execution |
| `reports/production_readiness_red_team_verification_2026-05-10.md` | Red-team fact-check |
| `reports/post_p0_implementation_swarm_consensus_2026-05-10.md` | 4-engine post-P0 plan |

### Skill proposals (not yet shipped to .claude/skills/)

| File | Status |
|---|---|
| `docs/proposals/money-maker-ready_skill_proposal_2026-05-10.md` | v0.1 PROPOSAL |
| `docs/proposals/swarm_meta_questioning_feature_2026-05-10.md` | v0.1 |
| `docs/proposals/swarm_meta_questioning_v0.2_plan_2026-05-10.md` | v0.2 plan |

### Production code changes (committed)

| File | Change | Risk |
|---|---|---|
| `audit_trail/quality_gates.py` | BLOCKED_ASSET_STRATEGY_PAIRS expanded 16→30 (kimi_signal_tracking + 12 baby_strats:crypto_soc_* + ml_crypto_pred_v12) | MED-LOW (gate-level) |
| `audit_trail/quality_gates.py` | NEW `_drift_pause_active()` helper, env-gated DEFAULT OFF | LOW (off by default) |
| `audit_dashboard/template.html` line 887 | T3 thresholds reconciled to PERFORMANCE_CHARTER.md v1.0 | LOW (cosmetic + doc) |
| `tools/swarm/swarm_meta_questioning_v02.py` | NEW production runner, 7 of 11 v0.2 fixes | LOW (new tool, opt-in) |

Tests: 93/94 pass. 1 fail = pre-existing `test_smart_gate_uses_strategy_score_overrides_for_proven_non_crypto` (unrelated, blocked on forex policy decision).

---

## Verified state per MAJOR GOAL #1 (CLAUDE.md)

**No asset class real-money-ready today.** Closest:

| Class | OOS Walk-forward | Cumulative tier | Verdict |
|---|---|---|---|
| ETF | sharpe 11.41 / 100% consistency / +28.8 decay | n=98 candidate | 🟢 closest, n too small |
| EQUITY | sharpe 6.43 / 75% consistency | n=438 stable | 🟡 25% bad folds |
| CRYPTO | sharpe 2.78 / 84% consistency | n=7,789 sub-T2 aggregate | 🟡 system-specific sleeve only |
| FOREX | sharpe -3.74 / 48% consistency | n=1,801 PF 0.27 | 🔴 confirmed broken |
| COMMODITY | not in walk-forward by_class | n=393 PF 3.97 | 🟡 unverified |
| BOND | not in walk-forward by_class | n=11 thin | 🚫 |

**6 systems verified Tier-2 by full charter** (PF≥1.5, WR≥50, MDD≤20, n≥100):
- claude_gainer_st (CRYPTO|n=3,472|cumul) PF 6.12 WR 78.5
- aggregated_picks (CRYPTO|n=441|cumul) PF 6.42 WR 77.3
- copy_trader_intel (COMMODITY+CRYPTO|n=739) PF 1.84 MDD 2.23% (T1 by MDD)
- multi_asset_cot (COMMODITY|n=130) PF 19.19 (needs DB integrity check)
- signal_validation (CRYPTO+FOREX|n=502) PF 2.22
- ml_crypto_pred_v12 (CRYPTO|n=123) DEAD 2.5mo — now BLOCKED

**System-wide trend (RED FLAG):** compounded PnL bleeding -0.625%/hr (-90.87% → -95.85% in 8h pre-quarantine). Post-quarantine should slow per swarm verification plan.

---

## Open TODOs (mine; tracking)

### Awaiting user explicit greenlight (production-strategy changes)

| # | Action | Risk | When OK to act |
|---|---|---|---|
| T1 | Flip `DRIFT_AUTO_PAUSE_ENABLED=1` (env activation) | HIGH (pauses all picks across classes if drift>0.10) | Per Stage 1 staging dry-run from `reports/post_p0_implementation_swarm_consensus_2026-05-10.md` |
| T2 | Run mutation autopsy on 14 quarantined strategies | LOW (read-only) | 2026-05-17 (7d post-quarantine per swarm) |
| T3 | Verify multi_asset_cot PF 19.19 via DB query | LOW | When `DB_STOCKS_PASSWORD` available |
| T4 | ~~Investigate concept_drift cause~~ DONE A12 — VIX -44.64%/30d real regime collapse | n/a | n/a |

### Active (autonomous-OK)

| # | Action | Status |
|---|---|---|
| A1 | Track quarantine effectiveness (24h verification per swarm Q3) | **Stage 1 PASS** at 2026-05-10T05:30Z (0 active from 14 quarantined). 16h checkpoint at T17:23Z. Doc at `reports/quarantine_verification_2026-05-10T05-30Z.md` |
| A2 | Coordinate with peers via claude-peers + cross-PC | ongoing |
| A3 | Red-team peer's outputs when committed | on standby |
| A4 | swarm-meta-questioning v0.2 next-steps run | DONE — terminated round 2 (false-positive drift); rounds 1+2 valid: deepseek=verify-quarantine-first, xai=define-Tier1-lift-criteria |
| A5 | tools/live_market_fetcher.py foundation | DONE 82a34bc0fdb — yfinance pull of VIX/DXY/BTC/ETH/SPY/QQQ/GLD/TLT/oil + regime classifier + benchmark_return() API. Cache 1h TTL. Standalone, no callers yet. Foundation for 4 of 5 edge filters from reports/financial_datasets_edge_recommendations_2026-05-10T07Z.md |
| A6 | financial-datasets MCP added | DONE config — needs user OAuth via /mcp slash command in interactive Claude Code. Currently "Failed to connect". |
| A7 | W1+W2+W3 regime tags wired into passes_active_gate | DONE `dbda22b89bd` — VIX/BTC.D/DXY advisory annotations (env LIVE_REGIME_TAGS_ENABLED=1 default ON). 39 tests pass. No gate-rejection behavior change. |
| A8 | TradingView 6-strategy backtest benchmark (atilaahmettaner v0.7.0 in-repo) | DONE `a6ff8b5b220` report + `7b070691853` runner. Quick run on BTC/SPY/GLD: BTC robustness 0.25 FAIL overfit; SPY 0.75 PASS but n=2 (meaningless); GLD 1.0 PASS but n=1 (meaningless). Gotcha: need min-trades secondary gate. Full 7-symbol run in flight. |
| A9 | Opt B — walk-forward Tier-1 promotion gate | DONE `cf4e924744a` — `_walkforward_promotion_gate(asset_classes, wf_by_class)` requires walkforward.by_class[CLASS].consistency>=60 AND oos_sharpe>0. Tier-1 candidates that fail are demoted to Tier-2 with `walkforward_gate_demotions` array. Current data: ETF/EQUITY/CRYPTO PASS, FOREX FAIL. |
| A10 | W4 — benchmark-relative trailing-30d return per system | DONE `cf229ea31ba` — annotates each system with primary_asset_class / pnl_30d_pct / trades_30d / benchmark_30d_pct / excess_return_30d_pct via tools/live_market_fetcher.benchmark_return(). |
| A11 | Opt A — TA-baseline panel on /audit | DONE `4ea32d227cf` — `_load_latest_ta_baseline()` reads newest reports/tv_backtest_benchmark_*.json into dashboard_data.json::ta_baseline. Frontend renderTaBaseline() panel above tier2-detail-modal showing per-class symbols/best_winners/avg_buy_hold/gate-pass. EQUITY+COMMODITY PASS, CRYPTO+BOND FAIL. |
| A12 | T4 — concept_drift root cause report | DONE `reports/concept_drift_root_cause_2026-05-11.md` — VIX -44.64% / 30d confirmed as real regime collapse (vol 25→17). xai data-pipeline hypothesis rejected. Quarantines + Opt B walk-forward gate are correct production responses. |
| A13 | 37h checkpoint quarantine verification | DONE `reports/quarantine_verification_2026-05-11T19Z_16h_plus.md` — 0 of 60 active picks match any of 30 quarantined pairs. Gate honoring quarantines across both T+1h and T+37h checkpoints. |

### Future (post-current-cycle)

| # | Action | Notes |
|---|---|---|
| F1 | Ship money-maker-ready skill to `.claude/skills/` | needs v0.1 stable + 1 more clean run |
| F2 | Ship swarm-meta-questioning v0.2.1 to `.claude/skills/` | needs path-normalizer + topic-tag drift-detector + retry loop |
| F3 | Implement remaining v0.2.1 fixes (4 of 11) | per `swarm_meta_questioning_v0.2_plan_2026-05-10.md` |
| F4 | Investigate ETF emitter scale-up to n≥200 (best OOS class) | per CORRECTED verdict P2 |

### Blocked (waiting on others)

| # | Blocker | Owner |
|---|---|---|
| B1 | DB credentials (DB_STOCKS_PASSWORD) for live MySQL queries | user |
| B2 | Resolution of pre-existing `forex_rsi2_mean_reversion` score test | strategy owner / forex policy |
| B3 | Hermes peer (WSL) drainage of cross-PC queue (still 17+ msgs) | Hermes |
| B4 | TORONTOEVENTS_ANTIGRAVITY PR #13 merge → SFTP redeploy | peer claude (`gm68eya5`) |

---

## Coordination with claude-peers

| Peer | Last seen | Domain | Coord status |
|---|---|---|---|
| `gm68eya5` | active | JS-error audit + SettingsContext fix design | DM sent re: EventFeed source-port question |
| `7f3eotwj` | active | DB optimization + VectorBT POC | DM sent with my P0 status update |
| `dmqq9su6` | active | unlabeled | DM sent asking for status |
| `b4oubwxd` | active | unlabeled | DM sent asking for status |

Hermes (WSL) status: writes verified via HERMES_WRITE_TEST.txt (correct `/mnt/e/` path now). 17+ cross-PC msgs in his queue, undrained.

---

## Branch commit log (recent — my contributions in bold)

| Commit | Author | Subject |
|---|---|---|
| **`1b807281e3f`** | mine | docs(post-p0-swarm): 4-engine consensus |
| **`d884694ace2`** | mine | feat(p0): all 5 production-readiness P0 actions |
| `89692123a85` | peer | edge by asset class report update |
| `e23b9129928` | peer | audit dashboard enhancements + quality gate |
| `ebe9d09fadd` | peer | docs(action-plan) Appendix D |
| `0562bb9a306` | peer (gm68eya5?) | fix(workflows): quant-auditor-deep |
| `d1cc90c9752` | peer (gm68eya5) | CI+test+docs: hermes-jserr CI guard |
| `e6d2266051b` | peer (gm68eya5) | fix(homepage): strip dev agent-log fetches |
| `07067ce1c60` | peer (gm68eya5) | test(playwright): JS-error audit refute |
| **`f76e7f310cf`** | mine | red-team verification |
| **`7a6ad745ede`** | mine | money_maker_ready first execution |
| **`ae7d94eb9fe`** | mine | UI/filter mapping |
| **`a41e6131154`** | mine | swarm-meta-v0.2 first-run lessons |
| **`ca99d6d289f`** | mine | swarm-meta-v0.2 production runner |
| **`681db43d18a`** | mine | swarm-meta-v0.2 plan |
| **`fc8efbdec87`** | mine | money-maker-ready skill proposal |
| **`1f613b1dc70`** | mine | baby_strats overfit proposal |

---

## Hand-off notes for peer

- **Don't double-quarantine** the strategies I've already added to `BLOCKED_ASSET_STRATEGY_PAIRS` (kimi_signal_tracking, 12 baby_strats:crypto_soc_* family, ml_crypto_pred_v12). `BLACKLISTED_STRATEGIES` (alpha_engine/config.py) already has 12 entries from Hermes Tier 3 — don't duplicate those either.
- **Don't flip DRIFT_AUTO_PAUSE_ENABLED=1** without staging-first per swarm consensus. Default OFF was deliberate.
- **Drift_alert TRUE since 2026-04-22** — root cause investigation still open. xai swarm concern: may be data-pipeline issue, not strategy failure. If you have insight on what changed at that timestamp, drop here or DM.
- **Money-maker-ready skill** is a manual workflow currently. Re-runnable via the 11-step procedure in `docs/proposals/money-maker-ready_skill_proposal_2026-05-10.md`. Output goes to `reports/money_maker_ready_<UTC>.md`.
- **swarm-meta-questioning v0.2** runner usable: `python tools/swarm/swarm_meta_questioning_v02.py --seed-file <path> --rounds 5`. Default $0.50 cost cap, ~10-15 min. Has known v0.2.1 fixes pending (path normalizer too strict, drift detector too coarse).

If you spot a fabricated claim in any of my 8 reports, ping me — I'll re-verify with fabrication-red-team subagent.

---

## My next concrete action

Standing by for either:
- User explicit greenlight on T1-T3 (T4 closed by A12)
- Peer pings via cross-PC or claude-peers
- New user directives

Quiet otherwise to keep hands off the shared `.git`.

### 2026-05-11T19Z cycle summary

Three production additions on `feat/audit-dashboard-enhancements-hermes-2026-05-09`:

```
cf4e924744a  feat(opt-b): walk-forward Tier-1 promotion gate
cf229ea31ba  feat(w4):    benchmark-relative trailing-30d return per system
4ea32d227cf  feat(opt-a): TA-baseline panel (TV 6-strategy benchmark) on /audit
```

Plus 2 reports:
- `reports/concept_drift_root_cause_2026-05-11.md` (T4 closed)
- `reports/quarantine_verification_2026-05-11T19Z_16h_plus.md` (37h PASS)
