# v0.2 Run Log

## Round 1 (deepseek)
  rc=0
  GROUND_TRUTH_FAIL: 4/4 paths fake: ['findtorontoevents.ca/audit/audit_dashboard/data/dashboard_data.json (Tier-2 system metrics)', 'findtorontoevents.ca/audit/docs/PERFORMANCE_CHARTER.md (risk-budgeting requirements)', 'findtorontoevents.ca/audit/audit_dashboard/riskfolio_integration.py (would be created — 50 lines for HRP + CVaR)', 'Riskfolio-Lib GitHub: https://github.com/dcajasn/Riskfolio-Lib/blob/master/examples/1.%20Mean%20Risk.ipynb (CVaR optimization example)']
## Meta-round 1
  rc=0
  meta-deepseek: validated, overlap=0.15 drift=True
  meta-xai: validated, overlap=0.09 drift=True
  meta-cerebras: schema-fail ['next_round_question: length 1244 not in [10, 800]']
  chosen meta engine: deepseek (drift=True, overlap=0.15)
  consecutive_drift_count=1/2
## Round 2 (xai)
  rc=0
  GROUND_TRUTH_FAIL: 2/2 paths fake: ['findtorontoevents.ca/audit/audit_dashboard/data/dashboard_data.json (Tier-2 system metrics and walk-forward data)', 'findtorontoevents.ca/audit/docs/PERFORMANCE_CHARTER.md (Tier-1 risk-budgeting rule)']
## Meta-round 2
  rc=0
  meta-deepseek: validated, overlap=0.11 drift=True
  meta-xai: validated, overlap=0.11 drift=True
  meta-cerebras: validated, overlap=0.12 drift=True
  chosen meta engine: cerebras (drift=True, overlap=0.12)
  consecutive_drift_count=2/2
  EARLY_TERMINATE: 2 consecutive drift rounds. Stopping.

## Summary
- Rounds completed: 2
- Meta-rounds: 2
- Fabrication flags: 2
- Drift overlap history: [0.15298507462686567, 0.1166077738515901]
- Fabricated paths: [['findtorontoevents.ca/audit/audit_dashboard/data/dashboard_data.json (Tier-2 system metrics)', 'findtorontoevents.ca/audit/docs/PERFORMANCE_CHARTER.md (risk-budgeting requirements)', 'findtorontoevents.ca/audit/audit_dashboard/riskfolio_integration.py (would be created — 50 lines for HRP + CVaR)', 'Riskfolio-Lib GitHub: https://github.com/dcajasn/Riskfolio-Lib/blob/master/examples/1.%20Mean%20Risk.ipynb (CVaR optimization example)'], ['findtorontoevents.ca/audit/audit_dashboard/data/dashboard_data.json (Tier-2 system metrics and walk-forward data)', 'findtorontoevents.ca/audit/docs/PERFORMANCE_CHARTER.md (Tier-1 risk-budgeting rule)']]
