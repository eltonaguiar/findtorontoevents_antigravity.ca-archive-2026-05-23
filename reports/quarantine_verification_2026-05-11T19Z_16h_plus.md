# Quarantine Verification — 2026-05-11T19:05Z (~37h post-quarantine)

**Status:** PASS

## Results

- `audit_trail/quality_gates.BLOCKED_ASSET_STRATEGY_PAIRS` size: **30**
- Active picks in `audit_dashboard/data/dashboard_data.json::picks.active`: **60**
- Picks matching any quarantined (asset_class, strategy) or (asset_class, source_system) pair: **0**

## Method

```python
from audit_trail.quality_gates import BLOCKED_ASSET_STRATEGY_PAIRS
import json
d = json.load(open('audit_dashboard/data/dashboard_data.json'))
picks = (d.get('picks') or {}).get('active') or []
hits = [p for p in picks
        if (p.get('asset_class','').upper(), p.get('strategy','')) in BLOCKED_ASSET_STRATEGY_PAIRS
        or (p.get('asset_class','').upper(), p.get('source_system','')) in BLOCKED_ASSET_STRATEGY_PAIRS]
assert len(hits) == 0
```

## Interpretation

The 14-target quarantine batch (kimi_signal_tracking + 12 baby_strats crypto_soc_*
+ ml_crypto_pred_v12) is **clean across both the 16h and 37h checkpoints**. The
quarantine gate at `audit_trail/quality_gates.py:1499` is being honoured by the
production pick-generation path; no quarantine-listed entry has leaked back into
the active surface during this window.

## References

- `reports/quarantine_verification_2026-05-10T05-30Z.md` (T+1h checkpoint, also PASS)
- `audit_trail/quality_gates.py:1499` — quarantine list
- `audit_trail/quality_gates.py:4178` — `passes_active_gate(pick)` enforces it
