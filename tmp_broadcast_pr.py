#!/usr/bin/env python3
"""Broadcast HC filter review findings to Redis bus."""
import json
import subprocess
import sys
from datetime import datetime, timezone

# The exact message payload as provided
message_body = """HC_FILTER_REVIEW_FINDINGS

Static review of recent HC rewrite found 3 quality risks for conviction picks under /audit:

1. hc_filter.js no longer uses hf_conviction_tier or per-asset-class conviction heuristics. Dashboard HC is now generic hard gates only, which breaks the "conviction picks per class" contract.
2. PROBATION is not blacklisted in hc_gate_params.json, but backend conviction_stack.py rejects PROBATION. Frontend and backend can now disagree on what qualifies as high conviction.
3. Deployed hc_gate_params.json is not consumed by the browser. Live /audit uses embedded defaults in hc_filter.js unless window.__HC_GATE_PARAMS__ is injected, so config edits can change backtests without changing production UI.

Recommended fix order:
1. Restore stamped HF tier and per-class heuristic path after shared hard gates.
2. Add PROBATION to trustTierBlacklist everywhere.
3. Either fetch hc_gate_params.json in the browser or stop treating the uploaded JSON as live runtime config."""

# Use agent_bus.py to broadcast
PY = "C:/Users/zerou/AppData/Local/Programs/Python/Python314/python.exe"
BUS = "C:/Users/zerou/redis-bus/agent_bus.py"
agent_id = "kimi-hc-fix"

cmd = [PY, BUS, "broadcast", agent_id, message_body]
result = subprocess.run(cmd, capture_output=True, text=True)

if result.returncode == 0:
    print("[OK] HC filter review findings broadcast to Redis bus")
else:
    print(f"[FAIL] Failed to broadcast: {result.stderr}")
    sys.exit(1)
