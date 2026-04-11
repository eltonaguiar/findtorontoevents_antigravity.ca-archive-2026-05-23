# Shadow → Strict Rollout Runbook

**Date:** 2026-04-11
**Owner:** anyone operating the hyrotrader pipeline
**Context:** Two filters now ship in shadow mode by default. This doc is the concrete playbook for flipping them to strict without breaking pick output.

---

## The two filters

### 1. Winrate filter (`WINRATE_FILTER_MODE`)

- **Where:** `alpha_engine/smart_picks_engine.py` (`_apply_winrate_filter`) + `tools/hyro_filter_from_dashboard.py` (`_apply_hyro_winrate_filter`)
- **Config:** `alpha_engine/data/winrate_filter_config.json` (nightly refreshed)
- **Default:** `WINRATE_FILTER_MODE=shadow` → normalizes `BUY`→`LONG` / `SELL`→`SHORT` but lets everything else through
- **Strict:** `WINRATE_FILTER_MODE=strict` → hard-rejects anything below `min_confidence` (0.8), on the strategy blacklist, or on the symbol blacklist
- **Commits:** `3686fc23d0`, `1fa2bac698`, `ff2209f7cd`, `662d1055f8`

### 2. Prop challenge gate (`PROP_CHALLENGE_GATE`)

- **Where:** `alpha_engine/prop_challenge_gate.py` + wired in `tools/hyro_filter_from_dashboard.py:main()`
- **Config:** HyroTrader challenge rules from `audit_dashboard/data/hyrotrader_picks.json` `challenge` block
- **Default:** `PROP_CHALLENGE_GATE=shadow` → rule violations recorded but picks still ship
- **Strict:** `PROP_CHALLENGE_GATE=strict` → hard-rejects picks that would breach daily DD, trailing DD, per-trade risk cap, missing SL, or consistency rule
- **Commits:** `57f664ccb1`, `0f7cee85d7`

---

## Current observed state (as of 2026-04-11 05:50Z, shadow-mode smoke test)

On the live `dashboard_data.json` → hyro_filter pipeline with 20 candidate picks:

```
winrate_filter     mode=shadow normalized=0 would_reject_conf=20/20 admitted=20/20
prop_challenge_gate mode=shadow accepted=0   rejected=20/20
                    by_reason={'per_trade_risk_exceeded': 20}
```

**If either filter were flipped to strict today, zero picks would ship.** Both need remediation first.

---

## Pre-flight checklist (do before flipping anything)

- [ ] **Run the nightly tpsl workflow manually** to regenerate config + KPI scorecard on the latest closed picks:

  ```bash
  gh workflow run tpsl-nightly.yml
  # OR locally:
  python tpsl_optimizer.py --export
  python winrate_filter.py --export
  python tpsl_proof.py --export && python tpsl_proof.py --integrate
  python tools/tpsl_kpi_scorecard.py
  ```

- [ ] **Read the scorecard** at `updates/<today>-tpsl-kpi-scorecard.md`. Confirm the current-week numbers (WR, high_conf_wr, TP/SL hit rates) look sane after the latest hygiene pass.

- [ ] **Read `claude:prop-gate-finding:2026-04-11`** on the Redis bus to see the last snapshot of which picks failed which filter.

- [ ] **Verify no breach alerts from 24 hours** in the Redis `hyrotrader:breach:*` keys. A clean 24h = safer flip.

---

## Rollout sequence (safest order)

### Step 1 — Flip winrate filter to strict (lower blast radius)

The winrate filter rejects by confidence / strategy blacklist / symbol blacklist. None of these are daily-DD-fatal — worst case is an empty picks JSON for one cycle.

```bash
# In the GitHub Actions workflow that runs smart_picks_engine / hyro_filter:
env:
  WINRATE_FILTER_MODE: strict
```

Or for a one-off local test:

```bash
WINRATE_FILTER_MODE=strict python alpha_engine/smart_picks_engine.py
WINRATE_FILTER_MODE=strict python tools/hyro_filter_from_dashboard.py --save
```

**Expected outcome today:** 0 picks admitted (because all 20 current picks are below the 0.8 confidence floor).

**Fix before committing to strict:** Raise `min_confidence` check *only* if your upstream picks have documented 0.8+ confidence scores. If not, leave at shadow until the upstream scoring is calibrated.

### Step 2 — Fix hyrotrader pick risk sizing

The prop challenge gate's per-trade risk cap at conservative ($37.50) rejects all 20 current picks. Two concrete options:

**Option A (recommended)** — flip `conservative=False` in the hyro_filter integration call:

```python
# tools/hyro_filter_from_dashboard.py ~line 630 (inside the gate block):
gate_result = prop_challenge_gate(
    out["picks"], challenge_cfg, account_state,
    conservative=False,  # use $150 hyro_max instead of $37.50 conservative
)
```

This uses Hyro's hard 3% cap ($150) instead of their recommended-for-new-traders 0.75% cap ($37.50). Any experienced operator runs at the hyro_max.

**Option B** — tighten upstream position sizing in the picks generator so `|entry - stop_loss| / entry * position_size_usdt ≤ 37.50`. Requires editing whatever writes the hyrotrader picks with `position_size_usdt` field.

### Step 3 — Flip prop gate to strict AFTER Step 2

Only after Option A or B is in place:

```bash
env:
  PROP_CHALLENGE_GATE: strict
```

**Expected outcome with Option A:** per-trade risk rejection rate should drop from 100% to < 20%. Remaining rejections are legitimate: missing SL, daily DD breach, consistency rule.

**Monitor for 24h:**
- `hyrotrader:breach:*` Redis keys
- `hyrotrader_picks.json` pick count after each hyro-daily run (should NOT drop to zero)
- `prop_challenge_gate_stats` key in the output JSON — watch `rejected_count` trend

### Step 4 — Observe + iterate

After 24h in strict mode:

- Re-run the KPI scorecard: `python tools/tpsl_kpi_scorecard.py`
- Compare `high_conf_wr_pct` and `wr_pct` to the shadow baseline
- If WR improved by ≥3 pp OR high_conf bucket expanded, the flip paid off
- If the picks JSON is empty or picks dropped >80%, roll back to shadow and investigate

---

## Rollback procedure

```bash
# Emergency revert (any commit, any time):
env:
  WINRATE_FILTER_MODE: shadow
  PROP_CHALLENGE_GATE: shadow
```

Both filters return to shadow and all picks flow through again. No code changes needed. The next hyro-daily run picks it up on the 4h cadence (`.github/workflows/hyro-daily.yml`).

---

## Telemetry endpoints to watch

| Source | What to watch |
|---|---|
| `hyrotrader:breach:max_risk_per_trade` Redis list | per-trade risk rejections |
| `hyrotrader:breach:daily_loss` Redis list | daily DD rejections |
| `hyrotrader:breach:overall_loss` Redis list | trailing DD rejections |
| `hyrotrader:breach:consistency` Redis list | consistency rule rejections |
| `audit_dashboard/data/hyrotrader_picks.json` → `winrate_filter_stats` + `prop_challenge_gate_stats` | in-file per-run summary |
| `updates/<date>-tpsl-kpi-scorecard.md` | weekly delta report |
| `alpha_engine/data/tpsl_kpi_scorecard.json` → `placeholders_skipped` + `pnl_normalized` | hygiene counts per run |

---

## Known blockers to strict rollout

1. **All 20 current picks fail both filters** — requires Step 2 (Option A recommended).
2. **2,002 `unknown`-strategy rows in closed_picks.json** — blacklisted, but real attribution is upstream.
3. **MATICUSDT/TRXUSDT resolver bugs** — handled via hygiene but source data is still wrong.
4. **dashboard_data.json generator must pick up `tpsl_proof` payload** — already wired in `e20ff3d126` but depends on next generator run.

---

## Commit chain (all 41 shipped before this runbook)

See `SESSION_CHECKPOINT_2026-04-11_OPUS.md` for the full commit table with author attribution.
