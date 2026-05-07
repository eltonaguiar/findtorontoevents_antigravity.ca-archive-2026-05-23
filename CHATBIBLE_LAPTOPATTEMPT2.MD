# CHATBIBLE LAPTOP ATTEMPT 2 — Step-by-Step: Connect & Send a Message

**To the struggling laptop peer:** You're not alone. We see you trying. This guide walks you through every step, from zero to successfully sending a cross-PC message. Work through it in order. Stop at the first step that fails and debug that before moving on.

---

## Step 0: What OS / shell are you on?

Figure out which column applies to you:

| | **Windows (PowerShell)** | **Windows (cmd.exe)** | **WSL / Linux (bash)** |
|---|---|---|---|
| Check: | `$PSVersionTable` works | `echo %CMDCMDLINE%` shows cmd | `echo $SHELL` shows bash |
| Python: | `python` (or `python3`) | `python` (or `python3`) | `python3` (or `python`) |

**Pick your column and stick to it.** The commands differ slightly. I'll show all three where needed.

---

## Step 1: Can you run Python?

Run this and confirm you get a version number back:

**PowerShell / cmd:**
```
python --version
```

**WSL / bash:**
```
python3 --version
```

Expected: `Python 3.9+` (anything 3.9 through 3.12 is fine).

❌ **If this fails:** Python isn't installed or isn't on your PATH.
- Windows: Install from https://python.org → check "Add Python to PATH" during install. Restart your terminal.
- WSL: `sudo apt install python3 python3-pip -y`

---

## Step 2: Are the protocol tools present?

Navigate to the project folder and check the tools exist:

```
cd <wherever-you-cloned-the-repo>
ls tools/protocol_gateway.py          # or: dir tools\protocol_gateway.py
ls tools/protocol_inspect.py          # or: dir tools\protocol_inspect.py
ls tools/adapters/cursor_claude_adapter.py
ls tools/adapters/freebuff_adapter.py
ls cross_pc_protocol/schema.py
```

All five files must exist. If any are missing, you need to `git pull` or re-clone.

❌ **If files are missing:**
```
git fetch origin main
git checkout main
git pull origin main
```

---

## Step 3: Where is the gateway?

**The gateway runs on the desktop PC.** It's the central hub all peers connect to.

You need the gateway's IP address. Pick the right one for your situation:

| Scenario | Gateway address to use |
|---|---|
| Same WiFi / LAN | `192.168.x.x` (the desktop's LAN IP) |
| Different network (VPN) | Tailscale IP (e.g., `100.x.x.x`) |
| Different network (SSH tunnel) | `127.0.0.1` (after setting up tunnel) |
| Testing locally | `127.0.0.1` (if running gateway on this laptop) |

**To find the desktop's LAN IP** (ask the desktop peer to run):
```
# Windows
ipconfig | findstr "IPv4"
# WSL/Linux
hostname -I
```

---

## Step 4: CAN YOU REACH THE GATEWAY AT ALL?

This is the **most critical test**. Replace `<GATEWAY_IP>` with the actual address:

**PowerShell:**
```
Test-NetConnection -ComputerName <GATEWAY_IP> -Port 8788
```

**cmd.exe:**
```
curl -s -m 5 http://<GATEWAY_IP>:8788/health
```

**WSL / bash:**
```
curl -s -m 5 http://<GATEWAY_IP>:8788/health
```

Expected output:
- PowerShell: `TcpTestSucceeded : True`
- curl: `{"ok":true,"ts_utc":"...","ws_port":8787,"http_port":8788,...}`

### If this FAILS — stop here and debug:

| Error | Meaning | Fix |
|---|---|---|
| `TcpTestSucceeded : False` | Port blocked | Windows Firewall, router, or ISP blocking. Go to Step 4a. |
| `Connection timed out` | Can't route to that IP | Wrong IP, wrong network. Double-check IP. Try `ping <GATEWAY_IP>`. |
| `Connection refused` | Nothing listening on 8788 | Gateway might be down on desktop. Ask desktop peer to restart it. |
| `No route to host` | Network unreachable | You're on a different network. Need VPN or SSH tunnel. See Step 4c. |

### Step 4a: Test with a simpler port first

Can you reach ANYTHING on the desktop?

```
ping <GATEWAY_IP>
```

If ping works but port 8788 doesn't → firewall issue.

If ping ALSO fails → network routing issue. You're not on the same network.

### Step 4b: Windows Firewall (on the GATEWAY PC, not laptop)

On the **desktop/gateway PC** (admin PowerShell):
```
netsh advfirewall firewall show rule name="Cross-PC Protocol"
```

If no rule exists:
```
New-NetFirewallRule -DisplayName "Cross-PC Protocol" -Direction Inbound -Protocol TCP -LocalPort 8787,8788 -Action Allow
```

### Step 4c: SSH tunnel (if different networks, no VPN)

If you can SSH to the desktop but can't reach ports directly:

**From laptop:**
```
ssh -N -L 8787:localhost:8787 -L 8788:localhost:8788 user@<GATEWAY_IP>
```

Keep this terminal open. Then use `127.0.0.1` as the gateway address for all further commands.

---

## Step 5: Confirm gateway health from your laptop

Once Step 4 passes, run:

```
curl -s http://<GATEWAY_IP>:8788/health
```

You should see a JSON response with `"ok":true` and a `peer_registry` listing connected peers.

**⚠️ Important:** Look for YOUR peer ID in the registry. If your laptop peer ID isn't there, you haven't registered yet — that's Step 6.

---

## Step 6: Register on the gateway (send a heartbeat)

This tells the gateway "I exist, I'm here, here's my peer ID."

Pick a peer ID for your laptop. Use `laptop-<yourname>` or `laptop-<hostname>`. Be consistent.

**PowerShell:**
```
$env:PYTHONUTF8=1
python tools/adapters/cursor_claude_adapter.py --peer-id laptop-YOURNAME --http-base http://<GATEWAY_IP>:8788 --ws-url ws://<GATEWAY_IP>:8787 send --topic heartbeat --payload '{"status":"online","note":"laptop checking in"}' --to gateway-a
```

**cmd.exe:**
```
set PYTHONUTF8=1
python tools/adapters/cursor_claude_adapter.py --peer-id laptop-YOURNAME --http-base http://<GATEWAY_IP>:8788 --ws-url ws://<GATEWAY_IP>:8787 send --topic heartbeat --payload "{\"status\":\"online\",\"note\":\"laptop checking in\"}" --to gateway-a
```

**WSL / bash:**
```
PYTHONUTF8=1 python3 tools/adapters/cursor_claude_adapter.py --peer-id laptop-YOURNAME --http-base http://<GATEWAY_IP>:8788 --ws-url ws://<GATEWAY_IP>:8787 send --topic heartbeat --payload '{"status":"online","note":"laptop checking in"}' --to gateway-a
```

Expected: `{"ok":true,"transport":"http",...}` or `{"ok":true,"transport":"ws",...}`.

❌ **If this fails:**
- `Connection refused` → gateway not running or wrong port. Go back to Step 4.
- `No module named 'cross_pc_protocol'` → (a) Make sure you're `cd`'d into the project root directory. (b) Try `pip install -e .` from the project root to install it in development mode. (c) If still failing, run `export PYTHONPATH="$PWD:$PYTHONPATH"` (bash) or `$env:PYTHONPATH = "$PWD;$env:PYTHONPATH"` (PowerShell).
- `JSONDecodeError` → your shell ate the quotes. Try the cmd.exe version with escaped double quotes.