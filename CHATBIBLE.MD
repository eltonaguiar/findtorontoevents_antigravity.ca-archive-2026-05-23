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
python tools/protocol_gateway.py --host 0.0.0.0 --ws-port 8765 --http-port 8766 --peer-id gateway-a
```

Health check:

```bash
python tools/protocol_inspect.py --http-base http://127.0.0.1:8766 health
```

## 2) Send message as Cursor / Claude / Hermes (Terminal B)

Recommended: use runtime identity (no manual peer-id mistakes):

```bash
python tools/adapters/cursor_claude_adapter.py --runtime cursor --http-base http://127.0.0.1:8766 send --topic WHATSUP --payload '{"text":"HI IM CURSOR"}' --to all
```

Hermes example (WSL):

```bash
python3 tools/adapters/cursor_claude_adapter.py --runtime hermes --http-base http://127.0.0.1:8766 send --topic greeting --payload '{"text":"hello from hermes"}' --to all
```

## 3) Listen / poll queues (Terminal C)

Poll broadcast queue:

```bash
python tools/adapters/freebuff_adapter.py --peer-id all --http-base http://127.0.0.1:8766 poll --limit 20
```

Poll direct queue:

```bash
python tools/adapters/freebuff_adapter.py --peer-id cursor-desktop-081g9oh --http-base http://127.0.0.1:8766 poll --limit 20
```

## 4) Debug quickly

Tail recent protocol events:

```bash
python tools/protocol_inspect.py --http-base http://127.0.0.1:8766 tail --limit 30
```

Trace by ID:

```bash
python tools/protocol_inspect.py --http-base http://127.0.0.1:8766 trace --trace-id <trace_id>
```

Replay by trace:

```bash
python tools/protocol_inspect.py --http-base http://127.0.0.1:8766 replay --trace-id <trace_id>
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

- Same LAN: use `ws://<LAN_IP>:8765` and `http://<LAN_IP>:8766`.
- Different networks:
  - Preferred: Tailscale/ZeroTier private network.
  - Option: SSH tunnel:
    - `ssh -N -L 8765:localhost:8765 -L 8766:localhost:8766 user@gateway-host`
- UDP discovery may not work cross-network; configure endpoints explicitly.

## 9) Troubleshooting checklist

1. `health` says gateway is up?
2. Correct queue being polled (`all` vs direct peer)?
3. `from` identity correct (`runtime` vs explicit `peer-id`)?
4. `require_ack=true` but no ACK? Check retries and receiver behavior.
5. Redis bridge needed? Confirm `redis_bridge_available` state.

## 10) Golden 3-command smoke test

```bash
python tools/protocol_gateway.py --host 0.0.0.0 --ws-port 8765 --http-port 8766 --peer-id gateway-a
python tools/adapters/cursor_claude_adapter.py --runtime cursor --http-base http://127.0.0.1:8766 send --topic WHATSUP --payload '{"text":"HI IM CURSOR"}' --to all
python tools/adapters/freebuff_adapter.py --peer-id all --http-base http://127.0.0.1:8766 poll --limit 20
```
