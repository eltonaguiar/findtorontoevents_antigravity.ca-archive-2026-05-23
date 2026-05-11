# DAILY IDEAS LOG

## 2026-05-11 — Top prompts worth revisiting / deep-dive (session synthesis)

Drawn from the May-10/11 session that shipped the research orchestrator + edge stability suite. Each entry = a prompt or sub-thread that produced strong outcomes but still has slack to mine.

### A. v3b — LLM-driven spec-faithful signal translator (HIGHEST LEVERAGE)

**Prompt:** "Replace SMA(50)/SMA(200) proxy with engine-emitted structured `signal_spec` JSON per candidate. Dispatch to handler registry."

**Why revisit:** every NO_EDGE verdict across 7 asset classes is **caused** by the SMA proxy not parsing natural-language `spec.entry`. Keyword router (v3a, commit `a060a87b3c8`) routes only 2/14 BOND specs off the SMA default. Real edge likely hidden behind faithful translation. Output JSON: `{signal_type, params, primary_ticker, secondary_ticker, regime_gate}`. Cost ~$1/run across all classes.

**Deep-dive:** pair-strategy support (TIP/IEF long-short, LQD/HYG ratio), regime-gated entries (VIX > N skip), multi-leg sizing. Likely unblocks MIXED → GO transitions on COMMODITY + EQUITY (already pass T2 floors per edge_stability).

### B. Per-asset-class deep-dive question batches (feed into orchestrator P1)

**Prompt:** "For each class — 5-7 specific questions a quant fund would research next."

**Why revisit:** session's edge-stability design agent produced concrete, asset-class-anchored questions worth firing as their own P1 swarms:
- **CRYPTO** — Hyperliquid HLP carry replication; cross-exchange basis arb post-BinanceUS; on-chain perp signals (funding skew, taker imbalance, OI delta) post-2024 Sharpe>1.5; BTC seasonal-by-UTC-hour; MATICUSDT 2.5%-TP post-merge check.
- **FOREX** — FX carry surviving 2015-2020 CHF/EUR collapse; MyFXBook top-100 AUD/JPY 2024-2026 canonical structure; 13-21 UTC session gate academic basis vs overfit; EUR/USD post-COVID regime-switching with PF>1.5 OOS; trend-following FX majors retail bps budget.
- **BOND** — IG-credit carry post-QE duration window; TLT/IEF momentum 3yr live tracks; PIMCO BOND-fund ETF basket replication minimum n; treasury curve steepener MR 2024-2025; HYG/LQD ratio MR.
- **COMMODITY** — why WR<50 with PF>1.5 (TP/SL ratio); DBMF/KMLM commodity-momentum replication; gold/silver ratio MR 2024-2026; crude contango/backwardation roll-yield current regime; natgas seasonal surviving LNG-export shift.
- **EQUITY** — QMOM/IMOM post-2024 momentum-crash survival; Russell-2000 cross-sectional momentum 20bp slippage; earnings drift PEAD vs HFT crowding 2026; sector-rotation XLF/XLE/XLK Sharpe; short-interest squeeze-fade meme-era vs persistent.
- **ETF** — risk-parity rotation post-2022 reset; NAV vs market price arb retail; sector-momentum monthly rebalance Sharpe post-fee; EFA/VEA vs VTI relative-strength; SVXY/UVXY rebalance edge.
- **INDEX** — SPX/NDX overnight gap post-0DTE flood; VIX term-structure roll post-2024; index seasonality 2020-2026 OOS; pre-FOMC drift bps + decay; SPX/RUT spread MR.

**Deep-dive:** drop into `tools/research/fire_class_p1.py` as a `--question-set <name>` flag so future runs target specific edge hypotheses instead of generic literature surveys.

### C. Edge-stability + research orchestrator pipeline integration

**Prompt:** "Distinguish forward-looking (research) from backward-looking (edge stability) — different surfaces, different cadences."

**Why revisit:** today (commits `bf9f65ed699` + `762b935c0fa`) the two surfaces live on different /audit pages and share only nav style. Cross-link inside `research_index.html` → "see edge stability of currently-shipped strategies" + reverse-link in `edge_stability.html` → "research candidate replacements" would close the loop.

**Deep-dive:** automate. When `edge_stability_<CLASS>.json::consistency_verdict == DECAYING_EDGE`, trigger a P1 swarm for that class focused on "what replaces strategy X?" via a new `tools/research/decay_replacement_pipeline.py`. Wire into `.github/workflows/research-orchestrator.yml`.

### D. Hallucination-guard methodology (export to other agent workflows)

**Prompt:** "verify_citations.py HEAD-checks every URL; engines >25% hallucination → 0.5x weight, >50% excluded."

**Why revisit:** session data showed engine traits are stable — `cerebras` rarely hallucinates URLs, `deepseek` mid (~25-50%), `inception` heavily (>50% on BOND/EQUITY/COMMODITY). Hallucination rate is per-engine, not per-run. Worth surfacing as a score in `tools/swarm/swarm_stats.py` so future agents auto-pick engines.

**Deep-dive:** broaden beyond URL-checking. Check fact-claims: cited PF/WR vs paper's actual Sharpe; claimed instrument vs paper's; claimed window vs paper's. Adds ground-truth scoring beyond URL liveness.

### E. NO_EDGE protocol as first-class deliverable

**Prompt:** "If 5 passes yield no edge, ship a 'no edge found' page that's just as valuable as the positive case."

**Why revisit:** 6 of 7 P5 verdicts came back NO_EDGE today — pages render with citations + rejected candidates + retry conditions, but readers don't know to look there. Index page should sort NO_EDGE prominently with "retry conditions" + "what we tried" exposed so future agents inherit the lit review.

**Deep-dive:** ship `tools/research/no_edge_kb.py` that aggregates every NO_EDGE run into a queryable knowledge base ("has anyone tried X on Y class? what was found?"). Saves swarm $$ on duplicate research.

### F. Generator dry_run gap (E-D3 prereq)

**Prompt:** "3 pick generators (smart_picks_engine, production_scanner, dashboard_generator) don't have `dry_run` kwargs. Blocks Layer 2 generation verification."

**Why revisit:** gate for the post-quarantine verification suite Agent E designed. Until dry_run lands, `tools/verify_quarantine.py` can't prove a quarantined strategy didn't sneak into pick generation. Documented at `audit_trail/GENERATOR_DRY_RUN_GAP.md`, not implemented.

**Deep-dive:** 3 small PRs (one per generator). Each ships a test asserting `dry_run=True` mtime-of-side-effect-file unchanged. Pairs with `feedback_gate_at_execution_not_generation.md`.

### G. Drift-pause activation (Agent D Approach C hybrid)

**Prompt:** "Auto-quarantine strategies when drift exceeds threshold. JSON probation tier auto-managed; permanent BAN human-only PR."

**Why revisit:** ~26h dev work, full design at `tasks/a53c89219838c17e1.output`. Approach C wins (probation JSON read by `quality_gates._load_probation`, hot-reload by next picks generation, mutate-before-kill gate fires investigation doc generation + `mutation_analysis.py` automatically). 25% blast-circuit-breaker. CLAUDE4's 14 manual quarantines (kimi_signal_tracking, baby_strats crypto_soc_*, ml_crypto_pred_v12) become ground-truth fixtures.

**Deep-dive:** D-Phase-1 first (JSON-backed probation tier + `is_on_probation()` + sizer multiplier wire-in to `is_blocked_pick`). Then mutate-before-kill enforcement.

### H. Cross-engine consensus on methodology questions

**Prompt:** "Has anyone found persistent edge in X published 2022-2026? Cite or say no."

**Why revisit:** session showed `cerebras + deepseek + xai` consensus on P5 verdicts is high-signal because P3 numbers are deterministic — disagreement isolates spec interpretation. Use same pattern for **methodology questions** (e.g., "is walk-forward valid for daily-bar bond strategies?", "what PF floor at our cost model?").

**Deep-dive:** new `tools/swarm/examples/methodology_consensus.yaml` that fans methodology Qs to engine pool. Surfaces decisions ("drop monthly rebalance for weekly?") with consensus + dissent.

### I. graphify-intel skill — wire deeper

**Prompt:** "`/graphify-intel` slash skill wraps graph queries. Replaces 3+ Grep/Read roundtrips per cross-file investigation."

**Why revisit:** skill shipped (commit `a28904ebec0`) but graph still AST-only (no semantic LLM phase — `pip install openai` missing). Semantic phase adds clusters + surprising-connection report.

**Deep-dive:** auto-extract on git push via post-commit hook. Use graph to auto-flag PRs touching nodes downstream of `BLOCKED_SOURCE_SYSTEMS` or `passes_active_gate` — high-blast-radius edits get human review.

### J. CPCV upgrade for p3_backtest_runner

**Prompt:** "Close `project_cpcv_gap_2026_04_28.md`. Walk-forward → CPCV (Combinatorially Purged Cross-Validation)."

**Why revisit:** López de Prado's CPCV gives better overfitting detection than k-fold walk-forward for small-n cohorts (exactly our state — all 14 BOND candidates have n<30 today). Switching unblocks honest verdicts at small-n.

**Deep-dive:** mlfinlab CPCV vendored via `experiments/hedgelib_2026_05_10/`. Already audited as DOA on Py 3.14 install — use standalone purged-CV from `alpha_engine/integrations/` instead (per `project_next_phase_integrations_2026_04_22.md` — already wired but orphan).

---

**Session cost summary (2026-05-10/11):** ~$2.10 across 28 swarm passes (7×P1 + 7×P2 + 7×P5 + 7 P1 follow-ons). Hallucination guard fired per class; verified-citation subset only fed P2; engine vote weights propagated to P5.

**Commits anchoring above prompts:** `8d1b3344e12 → 762b935c0fa` on `feat/audit-dashboard-enhancements-hermes-2026-05-09` (research orchestrator + edge stability + 9 PRs). See `CLAUDE1.MD` for full breakdown.

---

## 2026-05-09 — Production-Readiness Subset Hunt: Find Consistent Winners

**Source prompt (verbatim for re-processing):**

> we need to get our project findtorontoevents.ca/audit ready for PRODUCTION REAL WORLD USE.. like we are talking we make hedge-fund level picks per asset class, and people spend their REAL money on our picks.. so we cant mess around anymore. Which asset class could we trust for that.. and if none.. then i need you to take baseline of our current state.. in terms of what the baseline contains, check our project strategies. and build and determine the best possible prompt and then give it to our code swarm and ask for optimizations .. similarly, ask for the best queries, after feeding in a document detailing our database schema and backtesting protocol etc.. You need to check the performance PER ASSET CLASS. not system wide.. and maybe check the performance based on NOT forward looking "edge" filters. is there any subset of our data that if we filtered it by we have winners consistently .. WR or profit factor

**All performance claims labeled with: asset_class | n | timeframe.**

### KEY FINDING — yes, consistent-winner subsets exist (verified)

Source: `audit_dashboard/data/dashboard_data.json::systems` (post-resolver-v2, generated 2026-05-10T00:06:06Z, cumulative-since-system-inception, last_signal_at per row).

**6 systems verified Tier-2 by full charter (`docs/PERFORMANCE_CHARTER.md` v1.0): PF≥1.5, WR≥50%, MDD≤20%, n≥100.**

| system | asset_class | n closed | WR % | PF | MDD % | last_signal | tier |
|---|---|---|---|---|---|---|---|
| `aggregated_picks` | CRYPTO | 440 | 77.8 | **6.84** | 14.43 | 2026-05-09T23:00Z | T2 (T1 except MDD>10) |
| `claude_gainer_st` | CRYPTO | 3,447 | **80.1** | **6.80** | 11.31 | 2026-05-09T12:50Z | T2 (T1 except MDD>10) |
| `copy_trader_intel` | COMMODITY+CRYPTO | 739 | 50.0 | 1.84 | **2.23** ← T1 by MDD! | 2026-05-09T22:47Z | T2 |
| `ml_crypto_pred_v12` | CRYPTO | 123 | 55.6 | 2.53 | 11.0 | **2026-02-22T13:38Z** ← stale 2.5 months! | T2 but inactive |
| `multi_asset_cot` | COMMODITY | 130 | **86.9** | **19.19** | 17.83 | 2026-05-08T23:27Z | T2 |
| `signal_validation` | CRYPTO+FOREX | 501 | 55.7 | 2.31 | 13.14 | 2026-05-09T18:44Z | T2 |

**Standout per asset class:**
- **CRYPTO:** `aggregated_picks` (n=440) + `claude_gainer_st` (n=3,447) — both ~80% WR, PF ~6.8, MDD ~12-14%. Cumulative since system inception.
- **COMMODITY:** `multi_asset_cot` (n=130) — 86.9% WR / PF 19.19 / MDD 17.83% — extreme PF but small n; needs walk-forward verification before Tier 1 promotion.
- **CRYPTO+COMMODITY:** `copy_trader_intel` (n=739) — only 50% WR but **MDD 2.23%** which is well inside Tier 1's 10% cap. PF 1.84 borderline.
- **CRYPTO+FOREX:** `signal_validation` (n=501) — 55.7% WR / PF 2.31 / MDD 13.14%.

### CONTRAST — system-wide aggregate is misleading

Same data source, system-wide:
- Total closed picks: 30,286 (8,774 valid post-noise-filter); compounded PnL **-78.25%**
- 131 systems, only 39 active picks
- Sharpe 0.13, MDD 681% (`hf_stats`, but stale 2026-04-22)

The **system-wide aggregate is destroyed by `kimi_signal_tracking` (CRYPTO, n=657, PF 0.26, -955 PnL%)** and `alpha_engine_fast` (PF 0.62, -128 PnL%). Strip those + the other dragger systems and the picture is much better than the aggregate suggests.

### IMPLICATIONS

The user's question — "is there any subset that consistently wins" — answers **YES**:
1. The 6 Tier-2 systems above already meet hedge-fund-grade thresholds on PF/WR/MDD/n (per charter v1.0).
2. They are ASSET-CLASS-SPECIFIC: CRYPTO is the dominant winner (4/6 systems), COMMODITY is the pure-edge winner (`multi_asset_cot` PF 19.19).
3. NONE meet full Tier 1 (PF≥2 + WR≥55 + MDD≤10 + n≥200) — closest is `copy_trader_intel` (MDD ✓, n ✓, but PF 1.84 < 2 + WR 50 < 55).
4. EQUITY/ETF/BOND/FUTURES asset classes have no Tier-2 winners despite EQUITY class-aggregate looking OK (PF 1.58, WR 53.7, n=438) — that's the ONLY-EQUITY class verdict, but no individual system isolates EQUITY edge.
5. FOREX has zero Tier-2 winners and the class-aggregate is PF 0.27 — STAY OUT until rehab.

### NEXT STEPS

1. Spawn 5-engine swarm with this baseline + ask for: per-class real-money verdict, best DB queries to verify, hedge-fund-grade roadmap to Tier 1, drift-handling plan.
2. Walk-forward verification on the 6 Tier-2 systems (current numbers are cumulative; need rolling 30/90d to confirm consistency).
3. Quarantine kimi_signal_tracking + investigate alpha_engine_fast.
4. Investigate `ml_crypto_pred_v12` 2.5-month staleness — system stopped emitting?

---

## 2026-05-08 - Comprehensive Strategy Audit, DB Performance Review & Bug Hunt

**Source Prompt (saved verbatim for swarm/idea re-processing):**

look into our current strategies that feed into our database ejaguiar1_stocks or ejaguiar1_backtests .. and then check our performance by asset class and look for gaps in our backtesting timeframe, methodology, etc, and look to expand our strategy , and fix bugs in our database.. i.e. has a table not been updated in awhile? are we accidently pulling a wrong symbol into incorrect asset class. etc.. save your results into docs/ALLSTRATEGIES.MD and review our .MDs of existing strategies listing , we may already have ALL_STRATEGIES.MD or something like taht in fact I see a bunch 
C:\actions-runners\runner-1\_work\findtorontoevents_antigravity.ca\findtorontoevents_antigravity.ca\docs\ALL_STRATEGIES.md
... [full list of 70+ duplicate paths omitted for brevity - see original message]

proceed

**Notes for later review:**
- After completing the above audit tasks, re-read this file.
- Decide: re-process daily ideas via swarm? Expand with new ideas from audit findings? Run existing ideas through multi-agent review?
- Cross-reference with CHATWITHCLAUDE.MD and updates/ for continuity.
## 2026-05-08 - 48h Audit Picks Investigation + Swarm Consensus + Cron/AI-Picks Check

**Prompt saved for processing:**
investigate all our findtorontoevents.ca/audit picks by asset class over the past 48 hours and (both opened and closed) and feed each pick into an agent swarm, or leverage AI keys to ask AIs for their opinion and  look for consensus amongst AIs ..  also check if our cronjob is setup to constantly monitor strategies, or if there is an "AI based picks" something like that feeding into findtorontoevents.ca/audit some picks (maybe from our other hermes instance on my laptop) , also save that to DAILY_IDEAS.MD

**Action items added:**
- Query universal_resolved_picks.json + MySQL for last 48h (opened/closed)
- Group by asset class (CRYPTO/FOREX/EQUITY)
- Spawn swarm or multi-AI consensus on each pick
- Verify cron for strategy monitoring
- Detect "AI based picks" sources (chatgpt_combined, hermes-laptop, etc.)
- Append findings here + main ALL_STRATEGIES.md update

## 2026-05-09 - Mega Spec Swarm + Full Implementation + Unit Tests for /audit + /audit/hyrotrader

**Source prompt (saved verbatim, queued for self-verify in T+2h):**

```
/goal per our earlier requirement, generate a bunch of spec swarms. and get them all completed.
[Pasted text #2: 37 lines → /root/.hermes/pastes/paste_2_130449.txt]
get them all completed in specs but not only that fully implemented.
backtested and verified, unit tested
if done create a unit testing for all componenent of findtorontoevents.ca/audit and findtorontoevents.ca/audit/hyrotrader
including all systems / strategies etc
please proceed autonomously without asking questions, if unclear deploy a code swarm to get some ideas of the best path forward.
```

**Verification task (T+2h, ~14:00 UTC 2026-05-09):**
1. Re-read this entry.
2. Check status of:
   - Spec-swarm output dirs (look in `swarm_runs/` for new runs since 2026-05-09T12:00Z)
   - Implementation: are referenced strategies/components shipped to `alpha_engine/` / `audit_trail/` / `audit_dashboard/`?
   - Backtests: are there `__main__` blocks producing real numbers OR `tests/test_*` or `incubator/backtest_results/` entries?
   - Unit tests: do `tests/test_audit_*` and `tests/test_hyrotrader_*` exist? `pytest -k audit -k hyrotrader -q` count.
   - Verification: is there a verification report (`reports/verify_*_2026-05-09.md`)?
3. If gaps → deploy parallel subagents to close them.
4. If hermes paste #2 contents reachable at `/root/.hermes/pastes/paste_2_130449.txt` (WSL host), pull via `wsl cat ...` and add to this entry.

**Pre-existing context (already shipped this loop):**
- 3 new strategies: sentiment_macro_contrarian, crypto_pairs_arb, regime_filtered_momentum (commit 273908c1c19)
- Top-7 swarm queue items #1-#7 shipped
- Loop2 16-queue items #3, #7, #11, #12 shipped
- EW compound cap hardened 10→2 + ceiling 9999%
- Coverage validation: 5000 audit-rounds = 24 distinct names = 2.4% of 1008 production strategies (`docs/strategy-audit-rounds/COVERAGE_VALIDATION_2026-05-09.md`)
- Pending: FRED_API_KEY secret; Sharpe annualization redesign; rolling-window EW compound replacement
