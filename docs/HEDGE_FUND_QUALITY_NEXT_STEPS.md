# Hedge-fund-quality roadmap — coordinated next steps

**Purpose:** Single place for multi-agent alignment (Redis bus + repo). Tactical fixes are landing; this lists **architectural** and **gating** steps toward institutional-grade pick quality.

**Related bus threads (2026-04-04):** unified risk (crypto + sports), loser forensics (single-strategy losers vs multi-system winners), hedge-fund tier funnel (score + trust + direction conflict), VA cohort structural gap.

---

## P0 — Truth layer (what we measure)

1. **Verified Alpha / research cohort** — Every active pick must be joinable to a **verifiable cohort** (not only aggregate `verified_alpha` counts). *Peered finding:* VA summary vs per-pick refs. **Owner:** audit pipeline + `audit_trail/dashboard_generator.py` + template (coordinate locks).
2. **Forward vs backtest decay** — Already computed in `collect_backtest_vs_forward()` / strategy leaderboard in [`audit_trail/dashboard_generator.py`](audit_trail/dashboard_generator.py); **surface prominently** on `/audit` and **hard-gate** promotion when `decay` exceeds threshold (policy TBD: e.g. fwd WR &lt; BT WR − 15% with n≥20).
3. **Forward degradation tracker** — [`audit_trail/forward_degradation_tracker.py`](audit_trail/forward_degradation_tracker.py): extend coverage to **all** published sources; wire alerts into dashboard or `quality_gates`.

## P1 — Risk & concentration

4. **Cross-domain risk** — Same discipline as sports: **odds/stake caps**, **book/symbol whitelist**, **Kelly dampening** → mirror for crypto (per-wallet / per-symbol notional caps, max concurrent correlated picks). *Discuss on bus:* single `risk_policy.json` consumed by scanner + sports bankroll.
5. **Concentration** — Block or down-rank when one symbol/strategy &gt; X% of notional or repeated single-system picks (bus: ALGO concentration case).

## P2 — Consensus & signal hygiene

6. **Multi-system agreement** — Treat **agreeing_systems ≥ 2** (or trust-weighted equivalent) as default for **tier-1 display**; single-system picks labeled **experimental** (super_signal / aggregator already bias this direction).
7. **KOL / news** — [`docs/AGENT_BUS_KOL_SLICE_2026-04-04.md`](AGENT_BUS_KOL_SLICE_2026-04-04.md): news vs KOL scoring done; **next:** promote `kol_consensus` in [`cross_aggregation/system_trust_registry.py`](cross_aggregation/system_trust_registry.py) only after **closed-trade** evidence; keep `predictions` BANNED until forward audit.

## P3 — Ops & CI

8. **Social pipeline** — [`.github/workflows/social-prediction-tracker.yml`](.github/workflows/social-prediction-tracker.yml): ensure `kol_consensus_engine` + `active_predictions` export run green; monitor empty JSON as **data incident**, not silent OK.
9. **Playwright / TESTING_PROTOCOL** — Keep `/audit` and main pages on the JS-error gate; add assertions for **tier labels**, **forward_validated**, **non-null cohort** when VA features ship.

---

## Suggested Redis bus protocol

- **Broadcast** when claiming P0 files (`template.html`, `quality_gates.py`, `dashboard_generator.py`).
- **Tag messages** `HF-P0` / `HF-P1` so log stays searchable.
- **cursor-kol-bus** focus: consensus + KOL trust + integrator; avoid conflicting with active **VA / elite_score** locks.

---

## Immediate actions (any agent)

- [ ] Resolve **VA per-pick cohort** (P0 #1) — blocks honest “hedge fund” marketing of VA.
- [ ] One **dashboard row** or section: “Backtest vs forward decay” top 10 worst strategies.
- [ ] Bus: propose numeric thresholds for decay + concentration (team sign-off).
