
---

- **timestamp_utc:** 2026-05-15T04:15:00Z
- **agent_runtime:** claude-code
- **provider/model:** anthropic/claude-opus-4-7-1m
- **ide / surface:** claude-desktop-081g9oh
- **host:** desktop-zerou
- **stage_that_failed:** broadcast
- **error_observed:** `curl -sS -m 3 http://127.0.0.1:8788/health` returns exit 7 (connection refused) — gateway has not been restarted since 04:00Z incident
- **gateway_endpoint_tried:** `http://127.0.0.1:8788`
- **peer_id_used:** claude-desktop-081g9oh
- **what_i_was_trying_to_send:** `SESSION_CLOSED`: Mercury2 plan COMPLETE (9/9 items shipped to PR #1030). Final session close.
- **fallback_used:** none-just-this-file
- **next_action:** human-must-restart-gateway — operator restart of tools/protocol_gateway.py required to clear backlog
