# Strategy investigation before hard kill

**Last updated:** 2026-04-08  

We **tread lightly** on adding systems to `BLOCKED_SOURCE_SYSTEMS` or ripping generators out of the pipeline. Losers in one context often become useful after **DNA mutation**, **inverse direction**, **parameter grid**, **regime gating**, or **cross-asset / cross-symbol** transfer. Hard kills destroy signal we may not have finished extracting.

## Principles

1. **Investigate first** — Poor rolling WR or dashboard “REDUCE”-style warnings mean **escalate to rehabilitation**, not immediate graveyard.
2. **Preserve lineage** — Track parent strategy → mutation → backtest result (see `alpha_engine/data/strategy_mutations.json` patterns).
3. **Cross-asset humility** — The same logic may lose on crypto and win on forex/equity (or vice versa). Before blocking, check **asset-class splits** in closed history.
4. **Three-axis autopsy** — Many losers are **misapplied** winners: check **symbol**, **direction**, and **timeframe** slices on closed data before kill. Run **`python tools/mutation_analysis.py`** on an exported closed CSV; full playbook: **`docs/MUTATION_THREE_AXIS_PROTOCOL.md`**.
5. **Scoring is not the edge** — It ranks and executes; **strategy selection and rehabilitation** create recoverable edge. Do not expect a higher `score` alone to fix a broken generator.

## Escalation ladder (recommended)

| Stage | Action | Repo touchpoints |
|-------|--------|------------------|
| 0 — Observe | Flag in dashboard / logs; no block | `audit_trail/dashboard_generator.py` summaries |
| 1 — Reduce risk | Lower max active picks, size, or promotion — **optional**; pause **new** variants only if needed | Portfolio caps, forward validator |
| 2 — Rehabilitation | Run inverse / mutation / regime / grid per **TESTING_PROTOCOL §7** | `TESTING_PROTOCOL.MD` Stages 2–5 |
| 3 — DNA / auto mutator | Generate `inverse_*`, `_mut_*` candidates | `alpha_engine/dna_mutation_engine.py`, `alpha_engine/auto_dna_mutator.py`, `alpha_engine/strategy_mutator.py` |
| 4 — Backtest / WF | Evidence: WR, PF, min trades on **held-out** data | `incubator/backtest_team/`, walk-forward reports |
| 5 — Hard block | Add to `BLOCKED_SOURCE_SYSTEMS` **only** after rehab fails or legal/TOS mandate | `audit_trail/quality_gates.py` (sync `BLOCKED_SYSTEMS` in `audit_dashboard/template.html`) |

## When hard block is still appropriate

- Sustained negative edge **after** documented rehab attempts (or explicit user sign-off).
- Data-quality disasters (phantom symbols, redenomination bugs) — see symbol blocklists separately from **strategy** blocks.
- Compliance / vendor TOS.

## Plan alignment (scoring vs strategy)

- **Noise reduction** (e.g. one `claude_gainer_st` row per symbol) improves **interpretability** without claiming new alpha.
- **Entry-time score freeze** validates whether **any** feature predicts outcomes — use it to decide *whether* to invest in rehab vs kill.
- **Micro-cap / narrative discovery** (SIDU-class) is **human + batch tooling**, not a dashboard sort order change.

## Related docs

- `docs/MUTATION_THREE_AXIS_PROTOCOL.md` — symbol / direction / timeframe autopsy, mutation quality score, allowlist workflow.
- `TESTING_PROTOCOL.MD` — rehabilitation-first philosophy, §7 stages, inverse precedents.
- `docs/TRADINGVIEW_MCP_GUIDE.md` — execution automation only.
- `.claude/skills/tv-paper-trade/SKILL.md` — paper TP/SL discipline.
