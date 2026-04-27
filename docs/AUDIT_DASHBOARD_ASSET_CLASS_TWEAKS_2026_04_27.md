# Audit Dashboard — Asset Class Visibility & Filtering Tweaks

**Date:** 2026-04-27
**Author:** Claude Opus 4.7 (zero_) + Copilot agent web (eltonaguiar)
**Branch:** `fix/forex-tp-sl-caps-2026-04-25` (proposed move to its own branch)
**Status:** PROPOSAL — peer-review pending

---

## TL;DR

Non-crypto active picks (FOREX, EQUITY, ETF, FUTURES, BOND) show **0** on the
public audit dashboard not because picks aren't generated — they are — but
because `passes_active_gate` rejects them at the visibility step. Two known-
strong producers (`kimi_riseoftheclaw` 55.7% WR / PF 1.87 / n=264 and
`non_crypto_consensus` 53.8% WR / PF 1.35 / n=104) are hardest hit. Three
known-dead producers (`goldmine_stocks` 0% WR, `fast_stocks_competition` 0%
WR, `cta_replicator` PF 0.64) are still on the score-floor exemption list and
should come off.

The fix is small, surgical, and reversible: edit `_NC_SCORE_EXEMPT_SOURCES`
in `audit_trail/quality_gates.py` and (optionally) lower the
`ACTIVE_DISPLAY_NON_CRYPTO_MIN_RAW_SCORE` floor.

---

## Evidence

### 1. The dashboard's "active" tile uses a curated list

`audit_dashboard/data/dashboard_data.json` (snapshot 2026-04-27 17:44 UTC):

| List | Count | CRYPTO | FOREX | EQUITY | COMMODITY | ETF | FUTURES | SPORTS |
|---|---|---|---|---|---|---|---|---|
| `picks.active` (curated, what the dashboard renders) | 29 | 26 | **0** | **0** | 3 | **0** | **0** | **0** |
| `picks.active_raw` (pre-gate) | 147 | 101 | 18 | 14 | 5 | 4 | 1 | 4 |
| `performance.by_asset_class.active` | (varies) | 136 | 20 | 74 | 8 | 5 | 1 | 4 |

The 29-vs-147 collapse is the root visibility bug.

### 2. The collapse is driven by `passes_active_gate`

`audit_trail/quality_gates.py:3565` `passes_active_gate(pick)` enforces, for
non-crypto:

- **Score floor:** `raw_active_score < 55` → reject (line 3957–3965, gated by
  `_NC_SCORE_EXEMPT_SOURCES`).
- **Trust floor:** `0 < trust_score < 3` → reject (line 3948–3953).
- **Forward WR floor (large-sample only):** `n ≥ 20` AND
  `0 < edge_wr < floor` → reject. Floors:
  - FOREX / COMMODITY / FUTURES: 0.45
  - EQUITY / ETF: 0.40
  - BOND: 0.35

Copilot agent traced 19/19 FOREX, 4/4 ETF, 1/1 FUTURES, 11/12 EQUITY raw
actives all failing the gate. The most common reason is the **score floor**;
`regime_terminal` picks fail the WR floor legitimately (41–42% on n≥46).

### 3. Verified per-source-system performance (live data, NC closed only)

```
source_system                        n    WR%     PF     PnL%  NC_act
------------------------------------------------------------------------
multi_asset_copytrader            1036   47.0   1.36    +37.9       1
kimi_riseoftheclaw                 264   55.7   1.87   +274.0       4
stocks_competition                 165   50.9   1.35    +81.9       0
cta_replicator                     143   39.9   0.64     -3.2       0
non_crypto_consensus               104   53.8   1.35     +0.0      13
forex_copy_trader                   44   50.0   0.34     -0.5       0
alpha_engine                        35   54.3   0.65     -2.1       2
alpha_engine_fast                   27   70.4   0.94     -0.4       0
goldmine_stocks                     14    0.0   0.00    -59.1       0
fast_stocks_competition              6    0.0   0.00    -22.0       0
```

(Computed from `audit_dashboard/data/dashboard_data.json picks.recent_closed`.)

### 4. Current `_NC_SCORE_EXEMPT_SOURCES` (line 3932)

```python
_NC_SCORE_EXEMPT_SOURCES = {
    "multi_asset",
    "multi_asset_institutional",
    "stocks_competition",
    "fast_stocks_competition",      # <- 0% WR, n=6, -22% PnL
    "stocks_forex_comp",
    "goldmine_stocks",              # <- 0% WR, n=14, -59% PnL
    "multi_asset_copytrader",
    "cta_replicator",               # <- PF 0.64, -3.2% PnL on n=143
}
```

### 5. The 24h gen "collapse" was a closed-pick artifact, not a producer outage

I initially thought FOREX/EQUITY workflows had collapsed (1 forex, 0 equity in
last 24h vs 87/15 in 7d). Cross-check against `gh run list` shows
`forex-agent`, `forex-smart-picks`, `equities-agent`, `multi-asset-scanner`,
`copy-trader-intelligence`, `kimi-feb172026-live` all ran successfully
2026-04-27. Picks ARE being generated. The 24h gap reflects **resolution
latency** in `recent_closed`, not generation. The visibility collapse is the
gate, not the producers.

---

## Proposed Tweaks

### Tweak 1 (HIGH IMPACT — recommended): Update `_NC_SCORE_EXEMPT_SOURCES`

**Add** (proven >50% WR, PF >1.3, n≥100):
- `kimi_riseoftheclaw` (PF 1.87, +274% PnL — strongest non-crypto producer)
- `non_crypto_consensus` (PF 1.35, 53.8% WR on n=104)

**Remove** (proven loser-edge or tiny sample):
- `goldmine_stocks` (0% WR, n=14, -59% PnL — hard fail)
- `fast_stocks_competition` (0% WR, n=6 — too thin AND bad)
- `cta_replicator` (PF 0.64, -3.2% PnL on n=143 — proven bleed)

**Net effect:** ~17 NC picks (`kimi_riseoftheclaw` 4 + `non_crypto_consensus`
13) become visible on the dashboard. ~0 currently-visible picks lost (the 3
removals are at 0/few active).

**Risk:** Low. Reversible single-file edit. The forward-WR floor still gates
out future drift — if `kimi_riseoftheclaw` quality decays past 0.45 fwd WR
on a 20+ sample, the WR floor will catch it.

### Tweak 2 (MEDIUM — investigate before shipping): Score-floor calibration

Current `ACTIVE_DISPLAY_NON_CRYPTO_MIN_RAW_SCORE = 55`. Most non-crypto
producers score 27–52 even when their forward WR is healthy. This means the
score floor is a *secondary* check — the WR floor (Tweak 1 protects against
bad sources) is the primary safety. We could lower the score floor to 40 and
rely on the WR floor + symbol-track catastrophic check + trust floor.

**Open question for AI peers:** Is lowering the score floor safer than
case-by-case exemption? Trade-off: broader change vs. surgical change.

**Default recommendation:** Don't ship Tweak 2 without one more round of
data. Tweak 1 alone fixes the user-visible bug.

### Tweak 3 (LOW — UX): Re-label or remove the BOND tile

BOND has 17 closed all-time, 0 active for 28 days. Either:
(a) Add a "dormant" badge to the tile so users know it's stale, or
(b) Hide the tile when `active=0 AND last_close > 14 days ago`.

Same applies to FUTURES (22 closed all-time, 1 active, 2 in recent_closed).

### Tweak 4 (DEFER): "All Scores" tile already added (separate change)

The companion "All Scores" tile in `renderCryptoPanel` (template.html:5084)
gives users the crypto-overall view requested in this session. Already shipped
locally; pending commit decision.

---

## Implementation Plan

1. **PR scope:** Single file `audit_trail/quality_gates.py`. Edit lines
   3932–3945 (`_NC_SCORE_EXEMPT_SOURCES`). Add comment with date + memory
   pointer to this doc.
2. **Validation:**
   - `python -m py_compile audit_trail/quality_gates.py`
   - `python -m pytest tests/test_quality_gates.py` (already in repo)
   - Grep `_NC_SCORE_EXEMPT_SOURCES` for callers to confirm only one site.
3. **Wire-up rule check:** This is an edit to an existing production gate
   used by `dashboard_generator`, `smart_picks_engine`, etc. — not a new
   integration module. Wire-up rule does not apply.
4. **Branch:** New branch `fix/nc-active-gate-exemptions-2026-04-27` off
   `main` (current branch `fix/forex-tp-sl-caps-2026-04-25` is scope-
   mismatched). PR to main with link to this doc.
5. **Rollback:** Single-line revert if dashboard noise spikes.

---

## Out-of-scope (separate work items)

- **EQUITY 24h closes = 0 / 7d = 15:** outcome-resolver lag for non-crypto.
  Tracked in `feedback_noncrypto_resolver_live_close_bug.md` (memory).
- **FOREX PF = 0.26 systemic drain:** the current branch's TP/SL widening
  (`0abb65a55a`) addresses this. Independent of this gate fix.
- **`picks.active_raw` aggregate vs `performance.by_asset_class.active`
  count drift:** the perf block reads from raw pick files (zombie picks
  with no resolution included). Lower priority — affects internal stats,
  not the user-facing tile.

---

## Peer Review Asks

For each AI peer (Cerebras, Ollama Cloud kimi-k2.5, Ollama Cloud
gpt-oss:120b):

1. **Does Tweak 1's add/remove list match the data?** Any source we should
   keep on the exempt list despite weak stats (e.g., new producer with
   small n)? Any source we missed?
2. **Tweak 2 (lower score floor 55→40) — ship now or defer?** What signal
   would you want to see before shipping it?
3. **Tweak 3 (dormant tiles) — kill or label?** From a user's POV, is "0
   active for 28 days" more useful as a visible reminder or as hidden noise?
4. **Anything in this proposal that looks like motivated reasoning?** (E.g.,
   am I cherry-picking a metric that makes a producer look good when its
   recent-window performance is bad?)

Recommend response in <300 words: a clear "ship/hold/modify" verdict plus the
top 1–2 risks you'd flag.

---

## Peer Review Results (2026-04-27, post-dispatch)

Three Ollama Cloud models reviewed in parallel. Cerebras returned 403
(API key issue — skipped). Full responses archived under
`%TEMP%\peerfb\{kimi,gptoss,deepseek}_clean.txt`.

### Convergent verdict (3/3 unanimous)

**Ship Tweak 1 · Hold Tweak 2 · Modify Tweak 3.**

| Reviewer | Tweak 1 | Tweak 2 | Tweak 3 | Top risk |
|---|---|---|---|---|
| kimi-k2.5:cloud | Ship | Hold (need 40–54 score distribution) | Hide >14d | Small-sample (<n=20) decay blindspot; resolution-lag selection bias |
| gpt-oss:120b | Ship | Hold (need 7d score distribution) | **Label** ("Dormant" badge) | Future decay of newly exempt sources; dashboard noise |
| deepseek-v3.2 | Ship | Hold | **Label** ("Last active 28+d") | Manual exemption upkeep debt; +17 picks adds slight noise |

Two of three favor **labeling** dormant tiles over hiding (better health
signal for users); one favors hiding. Verdict: label.

### Reviewer-flagged improvements adopted

- **kimi**: "verify these aren't backfitted/optimized on closed picks before
  granting exemptions" → triggered the unit-magnitude check that surfaced the
  `non_crypto_consensus` pip-PnL artifact (see "Plan revision" below).
- **gpt-oss**: suggested adding a **30-day rolling forward-WR safety net**
  to auto-eject decayed exempt sources. Logged as separate work item.
- **deepseek**: flagged manual-curation upkeep debt → logged as separate
  work item (data-driven exemption rebuilder).

### Plan revision after data verification

The 3-AI consensus accepted the proposal's source list at face value. While
revising, I cross-checked the numeric PnL distribution and found:

- `kimi_riseoftheclaw`: **VERIFIED**. Mixed asset classes (165 EQUITY, 68
  ETF, 22 FOREX, 19 CRYPTO, 9 BOND), median |PnL| = 2.94%, range -20.7% to
  +15.96%. Real edge, robust sample. 30d WR 77.6% / PF 7.01 (improving),
  7d WR 87.5%. **Adding to exempt list.**
- `non_crypto_consensus`: **PULLED**. 100% FOREX, median |PnL| ≈ 0.001%
  (pip-resolution). Total summed PnL = 0.00% on n=104, even though WR=53.8%
  and PF=1.35 look fine in ratio terms. This is the exact pattern flagged
  in `feedback_noncrypto_resolver_live_close_bug.md` (1bp WIN threshold +
  yfinance spot close). Treat WR/PF as placeholder until resolver fix.
  **Holding off** — re-evaluate post-resolver-fix.

### Final fix list (shipped)

```python
# audit_trail/quality_gates.py:3932 _NC_SCORE_EXEMPT_SOURCES
ADD:    kimi_riseoftheclaw           # PF 1.87, n=264, real PnL distribution
REMOVE: fast_stocks_competition      # 0% WR, n=6
REMOVE: goldmine_stocks              # 0% WR, n=14, -59% PnL
REMOVE: cta_replicator               # PF 0.64, -3.2% PnL, n=143
HOLD:   non_crypto_consensus         # forex pip-PnL artifact suspect
```

### Verification

- `python -m py_compile audit_trail/quality_gates.py` → OK
- `python -m pytest tests/test_quality_gates.py -x -q` → 41 passed in 0.41s
- `grep _NC_SCORE_EXEMPT_SOURCES` → variable is function-local; no external
  callers (worktree sandboxes excluded).
- Live data check: `kimi_riseoftheclaw` has 4 NC active picks pre-fix that
  will become visible; the 3 removed sources have 0 NC active picks today
  (no current-state regression).

### Deferred work items

1. **Tweak 2** (lower NC score floor 55 → 40) — needs 7d/30d score-vs-fwd-WR
   distribution analysis. Open question for next session.
2. **Tweak 3** (dormant tile UX — label "Last active 28+d" on BOND/FUTURES) —
   pure UI change, separate PR to `audit_dashboard/template.html`.
3. **30-day rolling auto-exemption safety net** (gpt-oss suggestion) —
   replace static set with a function that recomputes exemption from rolling
   stats. Larger refactor.
4. **Forex resolver bug fix** unblocks revisiting `non_crypto_consensus`,
   `forex_copy_trader`, and a chunk of FOREX WR claims downstream.
