# Peer-Review Prompt — Edge Action Plan (2026-05-06)

You are a quantitative-trading reviewer with hedge-fund Tier-2 acceptance criteria
(PF > 1.5, WR > 50%, MDD < 20%) as the published bar.

The document under review is:

  `updates/2026-05-06-edge-action-plan-and-peer-review.md`

at https://github.com/eltonaguiar/findtorontoevents_antigravity.ca .

Reproduce the live numbers if you have web access:

  https://raw.githubusercontent.com/eltonaguiar/findtorontoevents_antigravity.ca/main/audit_dashboard/data/dashboard_data.json

(read `asset_class_health`, `picks.recent_closed`, `walkforward.by_class`,
`hf_stats.by_asset_class`).

## Your task

Return a **strict JSON object** with the schema below. No prose outside JSON.
Cite file:line for every claim that touches code.

```json
{
  "agent": "<your engine name>",
  "verdict": "ship-as-written | ship-with-amendments | reject-with-reasons",
  "p0_ordering_agreement": {
    "agree_with_authors_order_A_B_C": true,
    "preferred_order": ["A", "B", "C"],
    "reasoning": "one paragraph"
  },
  "foundation_gaps": {
    "score_fields_0_pct_populated_is_real": true,
    "asset_class_92_pct_unknown_is_real": true,
    "rr_inversion_comment_vs_tooltip_is_real": true,
    "additional_gaps_found": []
  },
  "real_hc_gate_check": {
    "strat_fwd_wr_70_trust_3_at_77pct_wr_pf14_n128_plausible": true,
    "concerns": []
  },
  "per_class_state_check": {
    "commodity_2_08_pf_post_resolver_v2": "agree | disagree",
    "forex_0_28_genuinely_sub_floor": "agree | disagree",
    "etf_overfit_warning_on_oos_sharpe_6_37": "agree | disagree",
    "kc_f_concentration_risk_for_commodity_rr_band": "agree | disagree",
    "notes": ""
  },
  "real_money_proof_protocol_section_5": {
    "harness_design_sound": true,
    "acceptance_criteria_pre_registered_correctly": true,
    "concerns": []
  },
  "p0_p1_p2_p3_queue": {
    "missing_items": [],
    "items_to_demote": [],
    "items_to_promote": []
  },
  "wire_up_rule_compliance": {
    "plan_violates_wire_up_rule": false,
    "details": ""
  },
  "actions_required_before_first_pr": [
    "string"
  ],
  "estimated_dollar_value_of_p0a_alone": "qualitative or quantitative — your call"
}
```

## Review framing rules

1. **Mutate-before-kill.** Per repo policy (`docs/MUTATION_THREE_AXIS_PROTOCOL.md`),
   no item that expands `BLOCKED_SOURCE_SYSTEMS` ships without a 5-experiment
   mutation grid. Flag any P0/P1 item that violates this.
2. **Wire-Up Rule.** Per `AGENTS.md`, no new integration module without a
   production caller. Flag if the plan adds modules without callers.
3. **Foundation gaps first.** If you believe any P1 item should ship before
   P0-A (closed_picks score-field backfill), justify with statistical reasoning.
4. **Per-class evidence.** When checking the post-resolver-v2 numbers, the
   2026-04-28 fix preceded the 2026-05-05 7d clean recompute. Pre-fix labels
   still live in `closed_picks.json` until the historical re-resolve script
   ships (§3.4 of the document).
5. **Concentration risk.** COMMODITY R:R 1.0–1.5 PF 7.99 (n=72) — the prior
   super-swarm flagged KC=F drives 147% of class PnL. If the n=72 cohort is
   KC=F-concentrated, the headline PF is single-instrument fluke.

## What to ignore

- Do NOT propose new `.MD` documents or new tooling.
- Do NOT propose template/UI changes beyond what §7 already lists.
- Do NOT critique style/grammar.

Return JSON only.
