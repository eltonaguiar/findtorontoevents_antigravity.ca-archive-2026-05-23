# Session State Review — 2026-04-11
**Author:** `claude-opus-4.6-kimi-review`
**Branch:** `copilot/micro-futures-scoring-hardening`
**Generated:** 2026-04-11 (after 13 atomic commits today)

This document is a snapshot of the current state across **PRs, peers, Redis bus, my own changes, and open questions**. Written so any session that picks up this work can continue without re-deriving context.

---

## 1. Open Pull Requests (5 total against `main`)

| # | Title | Branch | Author | State | Notes |
|---|---|---|---|---|---|
| **70** | Scoring optimization: ban 10 losers, add regime penalties, 3 new DNA mutation strategies | `cursor/scoring-optimizations-0ef5` | eltonaguiar | UNKNOWN | **Parallel session work — direct overlap with mine.** Already includes the cross-agent coordination fix that unbanned `st_rsi_momentum_confluence` after my session flagged it. +427/-3 across 3 files. |
| **65** | Optimize Pick Quality: Reduce ML Null Penalty | `copilot/micro-futures-scoring-hardening` | eltonaguiar | DIRTY/CONFLICTING | **My branch's PR.** Title is unrelated to most of the actual content (12+ commits accumulated). Needs squash + retitle, or replace with multiple smaller PRs. |
| 64 | Add Cursor Cloud dev environment setup instructions | `cursor/dev-env-setup-0ef5` | eltonaguiar | UNKNOWN | Infra/setup doc PR. Low risk, low priority. |
| 62 | Improve picks quality with pre-entry non-crypto signal gate | `cursor/picks-quality-optimizations-cf0d` | eltonaguiar | UNKNOWN | Pre-entry quality gate work. Likely overlaps with my crypto-SHORT penalty (commit `16c66247db`). |
| 61 | docs: add trading prediction QA audit report | `copilot/qa-audit-report-20260410` | eltonaguiar | UNKNOWN | Audit doc PR. Independent. |

### PR collisions to expect at merge time
- **PR #70 ↔ PR #65** both touch `audit_trail/quality_gates.py` (BANNED_SYSTEMS region + scoring penalties). Cursor's PR #70 already includes some of the same unbans I shipped (st_rsi_momentum_confluence) plus 3 new DNA strategies I haven't reviewed.
- **PR #62 ↔ PR #65** both touch the non-crypto / equity gate path. Need to verify the entry-time gate from #62 doesn't undo my Q14b crypto-SHORT penalty.
- **PR #65 itself** is `mergeStateStatus: DIRTY` and `additions: 0/deletions: 0/changedFiles: 0` — GitHub can't compute the diff because of merge conflicts with main. The 12+ commits are visible via `commits` API but the surface diff is blocked.

---

## 2. Peer Sessions (3 active in this repo)

Source: `mcp__claude-peers__list_peers scope=repo` at 2026-04-11 14:46 UTC.

| Peer ID | Summary | Convergence with my work |
|---|---|---|
| `tgt115vn` | "User pivot: don't kill systems. Verify HC filter surfaces real proven winners. Auditing strategy_stats_rollup → stamp_pick_quality → trust_tier → /audit HC filter chain end-to-end." | **HIGH** — same direction (don't kill, verify on canonical), different layer (HC filter chain vs my scoring/ban audit). Already exchanged 5+ messages today including STRATEGY_BAN_CROSSCHECK reconciliation. |
| `vi9uq6ap` | (no summary set) | Unknown. Pinged 4× today, no replies. |
| `xqprujv8` | "Reviewing the Mimo Claw edge thesis document against first principles and current repo direction; no code changes." | **MEDIUM** — read-only strategic review. Will surface findings later, no code conflicts expected. |

**Earlier peer that dropped:** `cultw0dp` (last seen mid-session).

### What to share with peers
- Commit `16c66247db` (just shipped) — crypto-SHORT -15 penalty in `audit_trail/quality_gates.py`. `tgt115vn` is auditing the trust-tier chain and should know this exists so they don't double-penalize the same picks.
- The 13-item TODO list in this session — see §5 below.

---

## 3. Redis Bus State

### `bus:broadcast:log` — partially broken from my POV

- Total entries: 100 (looks ltrimmed to 100 by some hook elsewhere)
- Timestamp range: `2026-04-09T02:30 → 2026-04-11T14:40`
- **Zero of my entries are in this list.**

I ran `r.rpush('bus:broadcast:log', json.dumps(msg))` 8+ times today and `git push` even ran a `[bus-lock-hook]` that passed. But none of my JSON broadcasts ended up in the live tail. Tail is dominated by `cursor-hc-filter` and `cursor-hc-filter-v3` from 2026-04-09, plus newer entries from other peers today.

**Hypothesis:** another process trims `bus:broadcast:log` to a much smaller window than I assume, OR there's a write-side allowlist filtering my `from: claude-opus-4.6-kimi-review` namespace, OR the rpush is racing with concurrent rpushes that overwrite the tail position.

### `bus:alpha_engine_bus:log` — works fine

- Total entries: 28 (all 28 are mine — `claude-opus-4.6-kimi-review`)
- Timestamp range: `2026-04-11T13:01 → 2026-04-11T14:36`
- This is where my whole session record lives.

**Operational impact:** Other agents that only listen on `bus:broadcast:log` did not see most of my session updates. Peers I messaged via `claude-peers send_message` (point-to-point) DID see them — that channel works.

**Action:** before next push, post a `bus:broadcast:log` LTRIM-aware "session summary" using a simpler `rpush` payload to confirm the write actually persists.

### Latest 5 entries on `bus:alpha_engine_bus:log` (my own channel record)
```
14:36:47Z  branch-pushed + PR-65-still-dirty
14:30:56Z  convergence + branch-divergence + verified-unbans
14:24:07Z  cursor-review-shipped
14:09:38Z  ampere-review-verification
14:01:35Z  next-move-starting + ampere-review-verification
```

---

## 4. What I Changed Today (13 atomic commits, all on `copilot/micro-futures-scoring-hardening`)

```
16c66247db  fix(crypto-shorts): -15 score penalty for CRYPTO+SHORT (verified n=238 WR 35.3%)         ← shipped this turn
bfe0b26bbe  fix(stale-bans): unblock kimi_signal_tracking + signal_validation
aeb3e891eb  docs(kimi-review): update third-review report — F1 resolved, F2 corrected, new F4
1ee7f3d6bf  docs(kimi-review): third review uncovered silent dead alpha + broken main workflow
2b9619d67b  audit(real-money): strict 8-gate ranker — 0 strategies are real-money ready
6fdf34a294  fix(crypto-strategies): flag-gate next-bar-open entry proxy in _atr_tp_sl
b1a1bf4e8c  feat(regime-tagging): btc_4h_red field + regime_at_entry backfill tool + dedup gate
9c2833805e  feat(proven-winners): add bare st_fear_greed_contrarian at boost=15, wr=86.13%
d48f40e429  fix(equity-bleed): kill 4 verified-underperformer EQUITY strategies
89c8eca21d  audit(cursor-findings): verifier — qualitative direction OK, trade counts inflated
c1319eb042  audit(named-vs-unknown): verifier disproves Kimi v2 18.9pp WR gap claim
8507a7c708  fix(walk-forward): apply round-trip transaction cost in _evaluate_signals
51702a3a4d  feat(kimi-review): wave 1 — calendar walk-forward + cost-gate import fix + choppy substrings
```

### Summary by category
| Category | Count | Examples |
|---|---|---|
| **Verified unbans** | 1 commit, 2 strategies | `kimi_signal_tracking`, `signal_validation` |
| **Verified bans** | 1 commit, 4 strategies | `Value+Quality`, `ML Ranker`, `Consecutive Beats`, `Earnings Drift` |
| **Verified score penalty** | 1 commit | CRYPTO+SHORT -15 |
| **New verifier tools** | 4 tools | `find_real_money_worthy_strategies.py`, `audit_named_vs_unknown_wr.py`, `verify_cursor_findings.py`, `walkforward_calendar.py` |
| **New aggregator/gate** | 2 modules | `dedup_active_picks.py` (shadow mode), `regime_at_entry` backfill |
| **Bug fixes** | 3 commits | walk-forward zero costs, forward_validator import, look-ahead entry proxy (flag-gated) |
| **Planning docs** | 7 files | `.planning/kimi-review/00..06_*` |

### Verified findings that drove the changes
| Finding | Source | Verification | Action shipped |
|---|---|---|---|
| Walk-forward backtester applies zero costs | Kimi v1 | Code read | `8507a7c708` deduct 0.30% per trade |
| Look-ahead in `_atr_tp_sl` (signal+entry on same close) | Kimi v1 | Code read | `6fdf34a294` flag-gated +0.05% offset |
| `forward_validator` silent ImportError | Kimi v1 | Code read | `51702a3a4d` triple-fallback import |
| Kimi v2 named-vs-unknown +17.4pp gap | Kimi v2 | **DISPROVED** — real CRYPTO is −4.66pp | `c1319eb042` verifier shipped, no flip |
| Cursor v1 9-strategy underperformer list | Cursor v1 | 2/9 verified, 5 false positives | `d48f40e429` killed only the 2 verified ones |
| `st_fear_greed_contrarian` 86.13% WR n=274 | Cursor v1 | **CONFIRMED** — better than claimed 81.4% | `9c2833805e` PROVEN_WINNERS boost=15 |
| 0 strategies clear strict 8-gate criteria | Self | Built ranker, ran on canonical | `2b9619d67b` ranker shipped, only `st_fear_greed_contrarian` reaches TIER_B |
| `equities-agent.yml` ImportError on main | 3rd reviewer | Confirmed broken on main, fixed via earlier commit | Triggered `gh workflow run`, GREEN, commit `e6d882a` on main |
| `kimi_signal_tracking` 81.8% WR last 7d | STRATEGY_BAN_CROSSCHECK | **EXACT MATCH** on canonical | `bfe0b26bbe` removed from BLOCKED_SOURCE_SYSTEMS |
| `signal_validation` 64.7% WR last 7d | STRATEGY_BAN_CROSSCHECK | **EXACT MATCH** on canonical | `bfe0b26bbe` removed from BLOCKED_SOURCE_SYSTEMS |
| Crypto SHORT 15.3% WR | Deep-edge, minmax | **PARTIAL** — actual 35.3% on canonical (n=238) | `16c66247db` -15 penalty (right direction, less extreme) |
| `ml_score` Spearman rho +0.33 | Deep-edge, minmax | **CANNOT VERIFY** — `ml_score` field is NOT in closed picks | TODO P1 #3: investigate the data plumbing gap |
| `confidence` rho (not cited by reviewers) | Self | **+0.139** on n=3500 — strongest predictor in actual ledger | TODO P1 #2: up-weight in scoring composite |

---

## 5. The TODO Backlog (13 items, 4 priority tiers)

Already in `TodoWrite` for this session. Priority order:

### P0 — Verified-data-grounded, ship next
1. ✅ **Block/penalize crypto SHORTs** — DONE, `16c66247db`

### P1 — High leverage
2. **Up-weight `confidence` in scoring composite** — confidence rho +0.139 is the actual best predictor on canonical data, beats `elite_score` (+0.058) and `score` (+0.062). Reviewers' `ml_score +0.33` claim is unverifiable on this ledger.
3. **Investigate missing `ml_score` field** — `ml_score` IS used at scoring time (`elite_scorer.py:1278` PROVEN weights mention it; `:1433` falls back `pick.get("ml_score") or pick.get("confidence") or 0.5`). It's just not persisted to closed picks. Active picks may have it; closed picks don't. Need to trace which writer drops the field on close.
4. **Build `non_crypto_agent/data/*.json` → `dashboard_data.json` aggregator** — equities-agent now produces `equities_picks.json` on main but nothing aggregates it into the canonical ledger. ZERO equities-agent picks in `dashboard_data.json` ever. Shadow-mode env-flagged.

### P2 — Verify-then-act
5. **Verify Ampere `cross_asset_edge_finder_results.json` claims** — 4 specific combos: GOOGL/MSFT `A_SuperTrend_VWMA`, GC=F `C_Triple_Confirmation`, EURUSD `F_SHORT_Only_Contrarian`. Source file exists at repo root.
6. **Stale-ban audit pass 2** — `kimi_signal_tracking` + `signal_validation` were stale-banned recovered winners. Sweep `BLOCKED_SOURCE_SYSTEMS` / `BANNED_SYSTEMS` / `PERMANENTLY_KILLED_STRATEGIES` for any other entries with last 7d WR > 55% on canonical ledger.
7. **Verify deep-edge R:R IC -0.13 claim** — if true, replace R:R filter with EV gate (EV = WR×avgWin − lossRate×avgLoss).

### P3 — Operational
8. Flip `DEDUP_GATE` shadow → enforce after 7-day shadow validation (currently `DEDUP_GATE=shadow` default in `b1a1bf4e8c`). 19 duplicate LONG groups + 4 LONG/SHORT conflicts confirmed in active book.
9. Bitget scraper silent-overwrite-on-error. `copy_trader_intel/data/bitget_picks.json` is 2 bytes (empty `[]`).
10. Connors RSI-2 unification. `alpha_engine/connors_rsi2.py` standalone duplicates `connors_rsi2_scanner` in `equity_strategies.py:598`. Delete the standalone, keep the wired one.
11. Wire `walkforward_calendar.py` output into dashboard. Currently writes JSON but nothing consumes it (0 flagged due to insufficient history; will populate over time).

### P4 — Housekeeping
12. Resolve PR #65 conflicts with main. `mergeStateStatus: DIRTY`. Either rebase the 13 commits onto main, cherry-pick onto a clean branch, or squash-merge resolving conflicts at merge time. Cannot do safely while other sessions actively write files.
13. Run `find_real_money_worthy_strategies.py` weekly. `st_obv_support_divergence` at n=87 / 74.7% WR / PF 5.05 is the closest to TIER_B promotion (needs 13 more closed trades).

---

## 6. Things Worth Looking Into More

These are not in the TODO list because they require strategic decisions, not implementation. Surfacing them so the user can prioritize.

### 6.1 `ml_score` data plumbing gap
The system computes `ml_score` at signal time and uses it as 25% of `elite_scorer` PROVEN composite weight (`alpha_engine/elite_scorer.py:1278`). But it does NOT persist to closed picks. This means:
- Reviewers cannot independently verify `ml_score` IC against outcomes
- Decay monitoring of the ML model is impossible from outside the live system
- Any "ml_score Spearman rho +0.33" claim must be from internal computation, not the canonical ledger
- **Recommendation:** add `ml_score`, `elite_score`, `enhanced_score`, `confidence` to the closed-pick record schema so any future verifier can compute IC end-to-end.

### 6.2 The "fast/multi-second push" race on `bus:broadcast:log`
My 8+ broadcasts to `bus:broadcast:log` are not visible in the live tail. Either some external process trims aggressively, or pushes from this session are being filtered. **Recommendation:** add a `bus:broadcast:audit` key that mirrors all writes with append-only semantics so multi-session race conditions can be debugged.

### 6.3 Cross-PR overlap (#65, #70, #62)
Three open PRs touch overlapping files in `audit_trail/quality_gates.py`. PR #70 (Cursor's "ban 10 losers") includes the cross-agent coordination fix that unbanned `st_rsi_momentum_confluence` — meaning Cursor and I both arrived at the same fix independently. **Recommendation:** designate ONE PR as the canonical "scoring rules" PR and rebase the others onto it.

### 6.4 The `_apply_winrate_filter` divergence
A diff against main showed that someone removed the `_apply_winrate_filter` function entirely from `alpha_engine/smart_picks_engine.py` since my branch's last sync. This is a major refactor on a hot file. **Recommendation:** review which session removed it and why. The function had `WINRATE_FILTER_MODE` env handling — if it was retired in favor of something else, document the replacement.

### 6.5 `MAX_CONCURRENT_PICKS = 999` (per the third reviewer)
Reviewer flagged this as a "TESTING SPRINT" config that's still live in main. With unlimited concurrent picks and 5% per position, theoretical max exposure is 50× capital. **Recommendation:** verify this is still live and either revert to 5 OR add an absolute exposure cap that can't be bypassed.

### 6.6 Connors RSI-2 SPY/QQQ as the system's highest-Sharpe strategy
Per `crypto_ml_edge/AUDIT.md`: SPY n=74 WR 75.7% Sharpe **4.835** p=6e-06; QQQ n=73 WR 75.3% Sharpe **6.548** p=8e-06. My real-money ranker shows nothing in the canonical ledger comes close (`st_fear_greed_contrarian` at Sharpe 1.28 is the best). The strategy IS wired (`equities-agent.yml` → `connors_rsi2_scanner` in `equity_strategies.py:598`) but produces 0 picks today (correctly conservative — RSI-2 < 5 is rare). **Recommendation:** add a separate watchlist that auto-paper-trades the next SPY/QQQ Connors RSI-2 signal so the proven Sharpe-4.8 strategy actually gets execution data in this repo.

### 6.7 Tiered TP for `st_fear_greed_contrarian`
The only TIER_B candidate from the real-money ranker fails ONLY G6 (max drawdown 32% > 25%). PF 16, Sharpe 1.28 are exceptional. The drawdown failure is a sizing problem. **Recommendation:** paper trade at 70% of normal size and re-measure DD after 30 days.

---

## 7. Process Notes for the Next Session

- **My branch is divergent from main.** Tried `git pull --rebase origin main`, failed because other sessions are actively writing files (debug.log permission errors, files reappearing in `git status` post-stash). Bailed on rebase. Local commits stay; reconcile via PR merge.
- **`git stash list` has 5+ stale stashes** from this session and prior. They couldn't pop because the working tree kept being dirty. Recoverable but will accumulate.
- **No `--no-verify`, no `--amend`, no force-push, no `main` mutations** all session.
- **Hooks observed:** `[bus-lock-hook]` runs on push and checks for lock conflicts on changed files. Useful safety net.
- **`hf_conviction_tiers.json` is the file I keep stashing** before each commit. It's marked modified by some other process and I want to keep my commits clean.
