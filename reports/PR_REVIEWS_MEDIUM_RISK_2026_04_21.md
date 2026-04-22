# PR Reviews — Medium Risk Batch (2026-04-21)

Scope: 8 open PRs on `eltonaguiar/findtorontoevents_antigravity.ca`.
Reviewer: Claude (forensic audit thread, multi-agent).
Method: `gh pr view` + `gh pr diff` (no local checkout, no test runs per directive).

---

### PR #314: Phase 4 M1: unified feed risk-metrics pipeline
**Verdict:** APPROVE_WITH_NITS (draft; hold on merge, but the methodology is solid)
**Top-3 concerns (if any):**
- Reads `fear_greed` / `btc_trend` keys not populated in `dashboard_data.json` (PR author already flagged — regime decomposition is a no-op until Phase 1 stamping ships)
- DSR saturates at p=1.0 for all feeds; gate choice between options (a)-(d) in PR body needs owner pick before banner wiring
- Banner gate currently uses `bca_95_gross` — should swap to `bca_95_net` per Mercury-quant convention (author explicitly asked reviewer about this)
**Comment to post (if posting):** n/a — draft, already has 5 open questions from author, skipping comment to avoid noise.

---

### PR #309: exp: regime × strategy-style matcher — replaces #305, complements #307
**Verdict:** APPROVE_WITH_NITS
**Top-3 concerns (if any):**
- Live regime detector depends on Binance BTC 1d klines + alternative.me Fear/Greed with a 4-endpoint fallback chain — compliant with API failover rule, good
- Self-reported backtest numbers (55.8% → 67.9% WR on 2026-04-20) should be spot-checked with the universal ledger — we know `dashboard_data.json` reads inflated PF 2.6-4x on kimi/claude_gainer_st per cursor_audit_2026-04-13 memo
- `classify_strategy_style` includes `luxalgo_confluence` in MEAN_REV markers based on a single day — name-based heuristic is brittle; flag for post-merge revisit
**Comment to post (if posting):** n/a (APPROVE_WITH_NITS, author proposes shadow mode first — appropriate)

---

### PR #308: [codex] split autohedge swarm-intelligence work
**Verdict:** APPROVE_WITH_NITS (draft; additive-only, no production wiring)
**Top-3 concerns (if any):**
- Schemas only (Pydantic v2) + unwired swarm layer; cannot break production until a follow-up wires it into `production_scanner.py`
- Overlaps conceptually with #306 (both import `alpha_engine/autohedge_schemas.py`); confirm these will not both land the same file at different versions
- 748-line `swarm_intelligence_layer.py` uses hard-coded agent weights summing to 1.0 with no walk-forward validation — typical committee overfitting risk (same concern as #298/#304)
**Comment to post (if posting):** n/a — draft, additive.

---

### PR #306: feat(alpha_engine): AutoHedge-inspired multi-agent prediction pipeline
**Verdict:** REQUEST_CHANGES
**Top-3 concerns (if any):**
- **Overfitting-prone persona/committee scoring without walk-forward validation** — PR body shows 17 unit tests (structural), but ZERO backtest evidence; committee-based selection with hand-tuned weights (0.5/0.25/0.15 quant blend, elite grade bonus 25/18/12/6) is exactly the pattern that blows up in production
- **Modifies `ensemble_gate.py` from 2-of-3 to 2-of-4** with a new sentiment signal source — this is a production-path change, not "backward-compatible" as claimed. Needs shadow mode before enforce
- **Duplicates PR #308 (autohedge_schemas.py)** and **conceptually overlaps with #298 (committee scorer)** and **#304 (persona-critic)** — pick one path and merge the others through
**Comment to post (if posting):** YES

---

### PR #298: exp: AutoHedge-style committee scorer — +1.30 PF lift on equity
**Verdict:** REQUEST_CHANGES (exp branch, but has a specific worry)
**Top-3 concerns (if any):**
- PR body cites `audit_trail/data/dashboard_payload.json` as ground truth for a +1.30 PF lift on equity — but `dashboard_payload.json` is downstream of the non-crypto resolver bug (live-price close → 1700+ mislabeled picks). Equity PF 2.73 is highly suspect given this
- "Aggregate PF 0.74 → 0.59" is an honest red flag buried in the report — do NOT deploy aggregate
- **Three overlapping AutoHedge variants** (#298 scorer, #306 pipeline, #308 swarm layer) + #304 personas. Need one to win, not all to merge.
**Comment to post (if posting):** YES

---

### PR #294: enh: extend Phase-1 TOD block (16-21 UTC) + add conf dead-zone gate
**Verdict:** APPROVE_WITH_NITS
**Top-3 concerns (if any):**
- TOD hour expansion is data-supported (n=460 over 6 hours with mean −0.48% to −1.03%) and matches feedback_quick_guess_horizons.md
- Dead-zone gate (0.65-0.75 conf → 20% WR inside HC-pass crypto) is orthogonal to HC gate and sample sizes are adequate (n=820 in the band)
- **Minor:** default is `PHASE1_CONF_DEADZONE_ENABLED=1` (enforce, not shadow) — user's feedback_proactive_implement.md supports this, and Phase-1 TOD gate already ships in enforce mode, so this is consistent
**Comment to post (if posting):** n/a (APPROVE_WITH_NITS)

---

### PR #288: Tighten active gates by asset class
**Verdict:** BLOCK_RECOMMENDED
**Top-3 concerns (if any):**
- **Draft-state claim of "52 → 17 active rows under new gate" is directly derived from `dashboard_data.json` forward WR fields** — per `project_futures_kill_without_replacement.md` and cursor_audit_2026-04-13, these fields are known 2.6-4x inflated vs the universal ledger, AND the non-crypto resolver closes at live price (1700+ picks mislabeled). Non-crypto 45% WR floor + 20-trade bar will mass-reject strategies on a fake baseline
- **Uses generic large-sample WR floor (40% crypto / 45% non-crypto) rather than the specific symbols flagged by mutation_analysis** (MATIC/UUSDT/ESPUSDT/TRX/EURJPY/HG=F/AVAX/ONDO). This is exactly the "kill without mutate" pattern feedback_mutate_before_kill.md warns against
- **No `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` or `docs/MUTATION_THREE_AXIS_PROTOCOL.md` citation** — CLAUDE.md mandates both before expanding blocking behavior. The 3-test regression is structural, not forensic
**Comment to post (if posting):** YES

---

### PR #274: feat: additional enhancements for dashboard and leveraged ETFs
**Verdict:** REQUEST_CHANGES
**Top-3 concerns (if any):**
- **Routes all Yahoo v8/v7/v6 traffic through `api.allorigins.win/raw?url=...` proxy** — single third-party dependency in the critical stock-price path. Yahoo calls were previously direct (with Yahoo-side rate limits as the only risk); now the ENTIRE dashboard goes dark if allorigins.win goes down or rate-limits. Violates API failover rule (env_news_apis / feedback_api_failover)
- Edits `audit_dashboard/template.html` (correct, not index.html — respects feedback_template_not_index)
- Chunking to 50-symbol batches is fine, but the `chunkArray` recursive impl will blow stack at very large lists; minor, replace with simple loop
**Comment to post (if posting):** YES

---

## Summary

| PR | Verdict | Draft | Posted? |
|----|---------|-------|---------|
| 314 | APPROVE_WITH_NITS | YES | No |
| 309 | APPROVE_WITH_NITS | No | No |
| 308 | APPROVE_WITH_NITS | YES | No |
| 306 | REQUEST_CHANGES | No | **Yes** |
| 298 | REQUEST_CHANGES | No | **Yes** |
| 294 | APPROVE_WITH_NITS | No | No |
| 288 | BLOCK_RECOMMENDED | YES | **Yes** |
| 274 | REQUEST_CHANGES | No | **Yes** |

**Duplicate / overlap cluster:** #306, #298, #308, #304 — four variants of "AutoHedge + persona/committee" architecture. User should pick one winner; the rest close.

**Best-to-merge first:** #294 (data-supported, narrow, orthogonal to known bugs). Then #309 shadow-mode. Skip #288 until it's gated on universal-ledger data instead of dashboard_data.json.

**Cycle10 metric contamination:** Affects #288 most severely. PR #298 equity backtest may also be suspect given payload.json origin.
