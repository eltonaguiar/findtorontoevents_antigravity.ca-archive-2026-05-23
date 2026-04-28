"""One-shot validation: how many recent_closed picks would the new gates block?

Usage:  python tools/_validate_blocklist_2026_04_27.py
Reads:  audit_trail/data/dashboard_payload.json
Prints: per-reason counts + sample justification dicts.
"""
import json
from collections import Counter
from alpha_engine.strategy_blocklist import (
    is_blocked_pick, pick_block_reason, block_justification,
)

with open("audit_trail/data/dashboard_payload.json", "r", encoding="utf-8") as f:
    payload = json.load(f)

closed = (payload.get("picks") or {}).get("recent_closed") or []
print(f"generated_at: {(payload.get('metadata') or {}).get('generated_at')}")
print(f"recent_closed rows: {len(closed)}")

reasons = Counter()
for p in closed:
    if is_blocked_pick(p):
        reasons[pick_block_reason(p)] += 1

print("\nWould-block counts by reason:")
for k, v in reasons.most_common():
    print(f"  {k:>24s}  {v}")
print(f"  {'TOTAL':>24s}  {sum(reasons.values())}")

# Show 3 sample justifications so we can confirm the metadata is queryable.
print("\nSample justifications (machine-readable):")
for k in ["macd_rsi_confluence", "CRYPTO:TONUSDT", "EQUITY:JNJ"]:
    j = block_justification(k)
    print(f"\n  {k}: {json.dumps(j, indent=2) if j else 'None'}")
