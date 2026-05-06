# Pre-Swarm Skill

## Description

Run a structured multi-round debate between two swarm factions (Systematic and Adaptive) before deploying a real swarm. Generates an approach document that is refined through critique and synthesis.

## Invocation

```
/pre-swarm <mission description>
```

Or with file:
```
/pre-swarm --from-file mission.md
```

## Arguments

- `--mission` — One-line mission description (required if not using `--from-file`)
- `--from-file` — Path to a Markdown file containing the mission
- `--rounds` — Number of debate rounds (default: 3)
- `--faction-a-tier` — Tier for Systematic faction: free | paid | hybrid (default: hybrid)
- `--faction-b-tier` — Tier for Adaptive faction: free | paid | hybrid (default: hybrid)
- `--coordinator-tier` — Tier for Coordinator: free | paid | hybrid (default: hybrid)
- `--timeout` — Seconds per API call (default: 180)
- `--output` — Output Markdown file path
- `--output-json` — Output JSON metadata path
- `--trigger-real` — After final approach, trigger the real swarm(s)
- `--append-dailyideas` — Append final approach to DAILYIDEAS_AUDIT.MD

## Examples

```bash
# Basic: 3-round debate on asset-class edge
/pre-swarm --mission "Review asset-class performance and find statistically valid edge for pick filtering"

# Save approach and auto-trigger real swarms
/pre-swarm --mission "Deep-dive FOREX sub-floor performance" --trigger-real --append-dailyideas

# Custom rounds with free tier only
/pre-swarm --from-file docs/missions/crypto_edge_mission.md --rounds 5 --faction-a-tier free --faction-b-tier free
```

## How it works

1. **Initial Approach** — Coordinator generates a draft approach (7 sections: Objective, Hypotheses, Data Sources, Methodology, Success Criteria, Risk Register, Tooling).
2. **Round N** —
   - Faction A (Systematic) critiques for statistical rigor, reproducibility, backtest/forward alignment.
   - Faction B (Adaptive) critiques for missed opportunities, novel data sources, free-tier shortcuts.
   - Coordinator synthesizes both critiques into the next draft.
3. **Final Approach** — After all rounds, Coordinator produces a polished document with Swarm Deployment Plan and Acceptance Checklist.
4. **Real Swarm** (optional) — The final approach is passed as the `--task` to both `tools/SWARM/swarm_run.py` and `.ruflo/orchestrator.py --swarm brainstorm_review`.

## Artifacts

- `swarm_runs/pre_swarm_approaches/approach_<run_id>.md` — Final approach document
- `swarm_runs/pre_swarm_approaches/approach_<run_id>.json` — Full round log and metadata
- `DAILYIDEAS_AUDIT.MD` — Appended approach (if `--append-dailyideas`)

## Wiring

This skill invokes `tools/SWARM/pre_swarm.py`.  It is a production-caller per the Wire-Up Rule.
