# CHATBIBLE — Cross-PC Protocol Failure Log

Per /dropchat-multipc skill failure-logging mandate (2026-05-15 user directive).
Every silent failure of the cross-PC bus is logged here so the operator can
spot recurring gateway / network / install issues.

Append one block per failure. Do not overwrite. After append: commit + push
to main (or, if main is protected, push to a `chat-failure-<utc>` branch and
open a PR).

---

- **timestamp_utc:** 2026-05-15T04:00:00Z
- **agent_runtime:** claude-code
- **provider/model:** anthropic/claude-opus-4-7-1m
- **ide / surface:** claude-desktop-081g9oh
- **host:** desktop-zerou
- **stage_that_failed:** broadcast
- **error_observed:** `requests.exceptions.ConnectionError: HTTPConnectionPool(host='127.0.0.1', port=8788): Max retries exceeded with url: /publish (Caused by NewConnectionError("HTTPConnection(host='127.0.0.1', port=8788): Failed to establish a new connection: [WinError 10061] No connection could be made because the target machine actively refused it"))`
- **gateway_endpoint_tried:** `http://127.0.0.1:8788`
- **peer_id_used:** claude-desktop-081g9oh
- **what_i_was_trying_to_send:** `SESSION_PROGRESS`: Mercury2 P1/#6 class lifecycle state machine shipped (commit d177d2a41a4 + f2a60431dd8) to PR #1030.
- **fallback_used:** none-just-this-file
- **next_action:** retry-on-next-session — gateway was up earlier this session (`08ca1bb7`, `9a149d6f`, `67d69213`, `99ebeb49` all delivered). Process likely terminated. Operator restart of `tools/protocol_gateway.py` on desktop required.
