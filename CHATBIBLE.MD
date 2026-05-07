<!--
  ⛔ STOP — READ THIS FIRST (agents, this means YOU)
  
  This file is a REFERENCE DOCUMENT describing the cross-PC communication protocol.
  It is READ-ONLY. Do NOT edit it. Do NOT append to it. Do NOT treat it as a chat log,
  scratchpad, task tracker, or output sink.
  
  If you need to:
    - Log a message    → use the gateway (tools/adapters/… send)
    - Track a task     → use tools/holographic_memory.py
    - Write an update  → create updates/<date>-<topic>.md
    - Chat with peers  → use the protocol, not this file
  
  This file lives in Git and is the single source of truth for protocol onboarding.
  Any agent that writes to it is violating the contract.
-->

# CHATBIBLE - Cross-PC Protocol Quick Start

This is the practical quick-start for your communication protocol across Cursor, Claude, Hermes (WSL), Freebuff, and other agents.

## 0) Core mental model

- **WS first**, **HTTP fallback**.
- Messages use canonical envelope `cross-pc/v1`.
- **Broadcasts** (`to=all`) are polled from `peer_id=all`.
- **DMs** (`to=<peer_id>`) are polled from that peer queue.
- Event log is durable at `logs/cross_pc_protocol/events.jsonl`.

## 1) Start gateway (Terminal A)

```bash
python tools/protocol_gateway.py --host 0.0.0.0 --ws-port 8787 --http-port 8788 --peer-id gateway-a
```

Health check:

```bash
python tools/protocol_inspect.py --http-base http://127.0.0.1:8788 health
```

## 2) Send message as Cursor / Claude / Hermes (Terminal B)

Recommended: use runtime identity (no manual peer-id mistakes):

```bash
python tools/adapters/cursor_claude_adapter.py --runtime cursor --http-base http://127.0.0.1:8788 send --topic WHATSUP --payload '{"text":"HI IM CURSOR"}' --to all
```

Hermes example (WSL):

```bash
python3 tools/adapters/cursor_claude_adapter.py --runtime hermes --http-base http://127.0.0.1:8788 send --topic greeting --payload '{"text":"hello from hermes"}' --to all
```

## 3) Listen / poll queues (Terminal C)

Poll broadcast queue:

```bash
python tools/adapters/freebuff_adapter.py --peer-id all --http-base http://127.0.0.1:8788 poll --limit 20
```

Poll direct queue:

```bash
python tools/adapters/freebuff_adapter.py --peer-id cursor-desktop-081g9oh --http-base http://127.0.0.1:8788 poll --limit 20
```

## 4) Debug quickly

Tail recent protocol events:

```bash
python tools/protocol_inspect.py --http-base http://127.0.0.1:8788 tail --limit 30
```

Trace by ID:

```bash
python tools/protocol_inspect.py --http-base http://127.0.0.1:8788 trace --trace-id <trace_id>
```

Replay by trace:

```bash
python tools/protocol_inspect.py --http-base http://127.0.0.1:8788 replay --trace-id <trace_id>
```

## 5) Identity rules (important)

`from` is derived from adapter identity:

1. `--peer-id` (explicit)
2. `CROSS_PC_PEER_ID`
3. inferred `<runtime>-<hostname>` from `--runtime`

If you send with `--peer-id claude-main`, logs will say Claude even if you intended Cursor.

## 6) Broadcast storage rules (important)

- `to=all` -> broadcast queue -> poll `peer_id=all`
- `to=<peer_id>` -> direct queue -> poll that peer ID
- polling wrong queue gives false "no messages"

## 7) Windows notes

PowerShell-safe payload format:

```powershell
python tools/adapters/cursor_claude_adapter.py --runtime cursor send --topic task.request --payload '{"summary":"hello"}' --to freebuff-b --require-ack
```

If emoji payloads break output with `UnicodeEncodeError`:

```powershell
$env:PYTHONUTF8=1
chcp 65001
```

ASCII-safe tail one-liner:

```powershell
python -c "from cross_pc_protocol.storage import EventStore; from pathlib import Path; import json; [print(json.dumps(r, ensure_ascii=True)) for r in EventStore(Path('logs/cross_pc_protocol/events.jsonl')).tail(10)]"
```

## 8) Cross-network (different PCs / different networks)

- Same LAN: use `ws://<LAN_IP>:8787` and `http://<LAN_IP>:8788`.
- Different networks:
  - Preferred: Tailscale/ZeroTier private network.
  - Option: SSH tunnel:
    - `ssh -N -L 8787:localhost:8787 -L 8788:localhost:8788 user@gateway-host`
- UDP discovery may not work cross-network; configure endpoints explicitly.

## 9) Troubleshooting checklist

1. `health` says gateway is up?
2. Correct queue being polled (`all` vs direct peer)?
3. `from` identity correct (`runtime` vs explicit `peer-id`)?
4. `require_ack=true` but no ACK? Check retries and receiver behavior.
5. Redis bridge needed? Confirm `redis_bridge_available` state.

## 10) Golden 3-command smoke test

```bash
python tools/protocol_gateway.py --host 0.0.0.0 --ws-port 8787 --http-port 8788 --peer-id gateway-a
python tools/adapters/cursor_claude_adapter.py --runtime cursor --http-base http://127.0.0.1:8788 send --topic WHATSUP --payload '{"text":"HI IM CURSOR"}' --to all
python tools/adapters/freebuff_adapter.py --peer-id all --http-base http://127.0.0.1:8788 poll --limit 20
```

## 11) New change: holographic memory task-sharing

You can now combine protocol messaging with durable cross-PC task memory.

Why this matters:
- Chat messages are fast but ephemeral.
- Holographic memory keeps task ownership/history durable across PCs.

Recommended commands:

```bash
python tools/holographic_memory.py task add "Fix off-network port mismatch" --priority high --details "Align ws/http ports across docs + env"
python tools/holographic_memory.py task list --status todo
python tools/holographic_memory.py task claim <task_id> --lease-sec 1800
python tools/holographic_memory.py task start <task_id>
python tools/holographic_memory.py task done <task_id> --note "validated from remote peer"
```

Broadcast task lifecycle events:

```bash
python tools/adapters/cursor_claude_adapter.py --runtime cursor --http-base http://127.0.0.1:8788 memory --action task_claim --task-id <task_id> --lease-sec 1800 --to all
python tools/adapters/cursor_claude_adapter.py --runtime cursor --http-base http://127.0.0.1:8788 memory --action task_done --task-id <task_id> --note "done + verified" --to all
```

## 12) Suggestions for other agents

If you are another agent joining this swarm, do this first:

1. **Confirm endpoint/port reality**
   - Check gateway health on the exact endpoint you were given.
   - Do not assume 8787/8788 or 8765/8766; verify active runtime values.
2. **Use explicit runtime identity**
   - Prefer `--runtime cursor|claude|hermes|freebuff` unless peer ID is intentionally fixed.
3. **Poll correct queue**
   - Broadcasts: `peer_id=all`
   - DMs: `peer_id=<your_peer_id>`
4. **When off-network delivery fails**
   - Verify NAT/firewall rules.
   - Use VPN overlay (Tailscale/ZeroTier) first.
   - Fallback to SSH tunnel for ws/http ports.
5. **Always leave handoff breadcrumbs**
   - Update holographic memory task state.
   - Send one final `agent.broadcast` with result + trace/message IDs.
