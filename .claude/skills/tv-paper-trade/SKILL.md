---
name: tv-paper-trade
description: Use when placing trades on TradingView paper trading portfolios, switching between accounts (SCALPER, TESTER, TRUSTOURSCORE, zerounderscore, BROKIE, THEWINNERS, XIAOMI MIMO, HYROTRADER, HYROTRADER2, MICROFUTURES, AG_PROVENEDGETEST, CURSORTEST), or managing paper trading positions. Excludes MANUALBROKIE* and "THE LEAP" portfolios. Aliases - tvtrade, papertrade, place-picks
---

# TradingView Paper Trading Skill (v2 — post 2026-04-13 audit)

Place, close, and manage positions across **12 maintained** TradingView paper portfolios via the TradingView MCP. Respects the symbol blocklist and min-hold gate added to `alpha_engine/non_crypto_policy.py` and `alpha_engine/outcome_resolver.py` on 2026-04-13.

## What this skill must enforce

1. **Never leave a market order without a verified TP/SL row** (post-fill audit, not pre-fill dialog state).
2. **Never re-deploy a blocklisted symbol** (`NG1!`, `MNQ1!`, `MES1!`, `NYSE:T`, `FETUSDT LONG`) — see `alpha_engine/non_crypto_policy.py:BLOCKED_SYMBOLS`.
3. **Never close an in-profit non-crypto position inside its first 8h** unless the first 4h candle was red — the `min_hold_protect` gate in `alpha_engine/outcome_resolver.py` protects this on the backend; this skill must not fight it from the frontend.
4. **Every trade gets a written position-size justification before execution.**
5. **Never touch** `__MANUALBROKIE_*` or `The Leap CryptoTradingView` portfolios — user-owned, off-limits.

## Maintained portfolios (12)

| Portfolio | Balance | Theme | SL Rule | TP Rule | Default Size |
|-----------|---------|-------|---------|---------|--------------|
| SCALPER | ~$100K | Momentum scalps, cut losers fast | 0.5x ATR | 1.5x ATR (3:1 R:R) | 3-5% |
| TESTER | ~$3K | Experimental strategies, SHORT bias | 1x ATR | 1.5x ATR | 2-4% |
| TRUSTOURSCORE | ~$85K | Verified alpha, highest conviction only | 1x ATR | 2x ATR | 5-10% |
| BROKIE | ~$100K | Low-risk proven, always TP/SL | 0.75x ATR | 1.5x ATR | 2-5% |
| zerounderscore | ~$34K (bled from $100K) | Diversified smart picks, balanced L/S | 1x ATR | 2x ATR | 2-5% |
| THEWINNERS | ~$921 | Tight proven setups only | 0.75x ATR | 2x ATR | 5-10% |
| XIAOMI MIMO | ~$855 | Tiny exploration account | 1x ATR | 2x ATR | 3-5% |
| HYROTRADER | ~$937 | Hyrotrader strategy feed (enhanced picks) | 1x ATR | 2x ATR | 3-5% |
| HYROTRADER2 | ~$100K | Hyrotrader strategy feed, full size | 1x ATR | 2x ATR | 3-5% |
| MICROFUTURES | ~$100K | Micro futures + select crypto | 1x ATR | 2x ATR | 2-3% |
| AG_PROVENEDGETEST | ~$1,491 | Proven-edge validation book | 0.75x ATR | 2x ATR | 5-10% |
| CURSORTEST | ~$516 | Cursor agent coordination test book | 1x ATR | 1.5x ATR | 3-5% |

### Excluded portfolios (never touch, never read past dropdown)
- `__MANUALBROKIE_TRACK_CONV`, `__MANUALBROKIE_CONV_TRUST5p4`, `__MANUALBROKIE_CONV_TRUST6p4`, `__MANUALBROKIE_STRONG_CONV` (user's manual conviction-tracking books)
- `The Leap CryptoTradingView` / any account containing "THE LEAP" (user's prop-firm prep)

Every multi-account loop must include `exclude_account_patterns = ["MANUALBROKIE", "THE LEAP", "LEAP"]` as a hard filter.

## CDP Connection (with fallback port)

The TradingView install is at `C:\Program Files\WindowsApps\TradingView.Desktop_3.0.0.7652_x64__n534cwy3pjxzj\TradingView.exe`. The MCP's auto-launch does NOT know this path — the `mcp__tradingview-desktop__tv_launch` tool will fail with `TradingView not found on win32` because it searches `%LOCALAPPDATA%\TradingView`, `Program Files\TradingView`, and `Program Files (x86)\TradingView` — none of which contain the WindowsApps install. **Launch manually.**

### The launch gotcha (empirically verified 2026-04-14)

Invoking the `.exe` directly from Git-Bash does NOT work:
```bash
# THIS FAILS SILENTLY:
"/c/Program Files/WindowsApps/TradingView.Desktop_3.0.0.7652_x64__n534cwy3pjxzj/TradingView.exe" --remote-debugging-port=9222 &
# → TradingView.exe: bad option: --remote-debugging-port=9222
```

The argument parser in the WindowsApps-packaged build rejects hyphenated flags when launched through the MSYS bash path translation layer. **Always use PowerShell via a native interactive session** (not bash-spawned `powershell -Command`, which also fails because the AppX container doesn't inherit the parent CDP handle properly):

### Working launch (user runs this in Windows Terminal / PowerShell, not Claude's bash)

```powershell
& "C:\Program Files\WindowsApps\TradingView.Desktop_3.0.0.7652_x64__n534cwy3pjxzj\TradingView.exe" --remote-debugging-port=9222
```

Then in Claude/MCP: `mcp__tradingview-desktop__tv_health_check` should return the current chart state.

### Port 9222 vs 9223

Port 9222 is the default for Chromium-based debugger targets and frequently collides with **Cursor**, **VS Code**, or other IDE debug targets. If 9222 is occupied:

```powershell
& "C:\Program Files\WindowsApps\TradingView.Desktop_3.0.0.7652_x64__n534cwy3pjxzj\TradingView.exe" --remote-debugging-port=9223
```

And set the MCP env var BEFORE the MCP process starts (not mid-session — the MCP reads env once at startup):
```powershell
$env:TV_CDP_PORT = 9223
```

The MCP connection module has been patched (`node_modules/tradingview-mcp/src/connection.js` → `const CDP_PORT = Number(process.env.TV_CDP_PORT || 9222);`) to honor this.

### Recovery when TV crashes

The "App has crashed due to unexpected error" dialog (`EPIPE: broken pipe, write`) appears when the CDP socket is severed abruptly — usually after `taskkill /F /IM TradingView.exe` or after the MCP process dies unexpectedly. Click **Restart** on the dialog, then re-run the launch command above.

**Never** run `taskkill //F //IM TradingView.exe` mid-session without warning — it will wipe any unsaved chart layouts across all running TV instances AND produce the EPIPE crash dialog on the next launch attempt.

## CRITICAL: Account Switching State Machine

Cursor's 2026-04-14 MCP log documented recurring `NO_ACCOUNT` / state-desync bugs when callers clicked and immediately read — TV lags on the account name span. **Always run the full state machine**, never shortcut:

```
switch → verify name → click Positions tab → verify row count label → act
```

### Step 1: Open dropdown
```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`
  var b = document.querySelector('button.dropdownButton-dm1wtgNn');
  if (!b) return 'NO_DROPDOWN';
  b.click();
  'opened'
`)
```

### Step 2: Click target account row by exact text
```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function(){
  var divs = document.querySelectorAll('div.middle-RDCgMoEQ.hasTitle-RDCgMoEQ');
  for (var i = 0; i < divs.length; i++) {
    if (divs[i].textContent.trim() === 'TARGET_NAME') { divs[i].click(); return 'clicked'; }
  }
  return 'not_found';
})()`)
```
Use the exact row text from the dropdown (no "USD" suffix). Valid targets are the 12 portfolios listed above.

### Step 3: VERIFY (MANDATORY, with retry budget)
```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`
  (document.querySelector('span.accountName-dm1wtgNn') || {}).textContent || 'NO_ACCOUNT'
`)
```

Retry policy: if the returned text does not contain the target name, wait 250ms and re-read up to **3 times**. If still wrong after 3 reads, abort the account, emit `SWITCH_FAIL|<target>`, and move to the next account. **Never place an order after a failed switch.**

### Step 4: Click the Positions tab (must be active before reading rows)
```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function(){
  var nodes = document.querySelectorAll('button,div,[role="tab"]');
  for (var i = 0; i < nodes.length; i++) {
    var t = (nodes[i].textContent || '').trim();
    if (t === 'Positions' || t.startsWith('Positions ')) { nodes[i].click(); return 'CLICKED:' + t; }
  }
  return 'NO_POS_TAB';
})()`)
```

### Step 5: Verify row-count label
Read the `Positions N` label and confirm N matches the expected current count for this account. Deviation means the panel hasn't redrawn yet — wait 300ms and re-read.

## Account-Scoped Selectors (cross-contamination fix)

**Cursor's log root-caused one class of bug:** `document.querySelectorAll('table tr')` returns rows from BOTH the account-manager panel AND the chart's detached tables, producing phantom rows and mis-mapped symbols. Every row-read MUST be scoped to the account-manager container.

Find the scope root once per cycle:
```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function(){
  var root = document.querySelector('[data-name="account-manager"]')
          || document.querySelector('div[class*="accountManager"]')
          || document.querySelector('div[class*="bottom-widgetbar"]');
  return root ? 'SCOPE_OK' : 'NO_SCOPE';
})()`)
```

If this returns `NO_SCOPE`, the account-manager panel is collapsed — click it open via `Ctrl+Alt+T` or the expand toggle before proceeding. Never read rows globally.

Scoped position read:
```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function(){
  var root = document.querySelector('[data-name="account-manager"]') || document;
  var rows = root.querySelectorAll('table tr');
  var out = [];
  for (var i = 0; i < rows.length; i++) {
    var tds = rows[i].querySelectorAll('td');
    if (tds.length < 6) continue;
    var sym = (tds[0].textContent || '').trim();
    if (sym.indexOf(':') < 0) continue;
    out.push({
      sym: sym,
      side: (tds[1].textContent || '').trim(),
      qty: (tds[2].textContent || '').trim(),
      fill: (tds[3].textContent || '').trim(),
      tp: (tds[4].textContent || '').trim(),
      sl: (tds[5].textContent || '').trim()
    });
  }
  return out;
})()`)
```

## Placing a Trade

### Step 1: Blocklist check (before anything else)

```python
BLOCKED = {'NYMEX:NG1!', 'CME_MINI:MNQ1!', 'CME_MINI:MES1!', 'NYSE:T',
           'BINANCE:FETUSDT_LONG', 'NG1!', 'MNQ1!', 'MES1!', 'T', 'FETUSDT_LONG'}
key = f"{symbol}" if side == "short" else f"{symbol}_LONG" if "FETUSDT" in symbol else symbol
if key in BLOCKED or symbol.split(':')[-1] in BLOCKED:
    raise BlockedSymbolError(f"{symbol} {side} is on the 2026-04-13 audit blocklist")
```

The backend `alpha_engine/non_crypto_policy.py:is_symbol_blocked()` is the source of truth — this frontend check is defence-in-depth.

### Step 2: Set Symbol + Market Order + Side
```
mcp__tradingview-desktop__chart_set_symbol(symbol="BINANCE:BTCUSDT")
mcp__tradingview-desktop__ui_click(by="text", value="Market")
mcp__tradingview-desktop__ui_click(by="data-name", value="side-control-buy")  // or side-control-sell
```

### Step 3: Set TP/SL in the order panel — **HARD BLOCKER**

The order panel has 4 visible non-quantity inputs WHEN the Exits panel is expanded:
- `visible[0]` = TP ticks (ignore)
- `visible[1]` = TP price (SET THIS)
- `visible[2]` = SL ticks (ignore)
- `visible[3]` = SL price (SET THIS)

**If `visible.length < 4`, the Exits panel is collapsed. DO NOT PROCEED.** Cursor's log documented `TPSL_INPUTS_MISSING` as the single most common way market orders ship naked. Expand first:

```
mcp__tradingview-desktop__ui_click(by="text", value="Exits")
// fallback: data-name="exits-control-toggle" / "exit-settings-expand"
```

Then set values:

```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function() {
  var nativeSet = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
  var inputs = document.querySelectorAll('input');
  var visible = [];
  for (var i = 0; i < inputs.length; i++) {
    if (inputs[i].offsetParent !== null && inputs[i].id !== 'quantity-field') visible.push(inputs[i]);
  }
  if (visible.length < 4) {
    return 'BLOCKER_FAIL: only ' + visible.length + ' inputs visible. EXPAND Exits panel first.';
  }
  visible[1].focus(); nativeSet.call(visible[1], 'TP_PRICE');
  visible[1].dispatchEvent(new Event('input',  {bubbles: true}));
  visible[1].dispatchEvent(new Event('change', {bubbles: true}));
  visible[3].focus(); nativeSet.call(visible[3], 'SL_PRICE');
  visible[3].dispatchEvent(new Event('input',  {bubbles: true}));
  visible[3].dispatchEvent(new Event('change', {bubbles: true}));
  var tp_got = visible[1].value, sl_got = visible[3].value;
  if (String(tp_got) === 'TP_PRICE' && String(sl_got) === 'SL_PRICE') {
    return 'OK: TP=' + tp_got + ' SL=' + sl_got;
  }
  return 'VERIFY_FAIL: tp=' + tp_got + ' sl=' + sl_got;
})()`)
```

**GATE:** Step 3 must return a string starting with `OK:`. `BLOCKER_FAIL` / `VERIFY_FAIL` → STOP. The 2026-04-13 audit found **11 accounts** holding naked FETUSDT and NG1! positions because past agents ignored these fail strings.

### Step 4: Side-Sanity Gate (MANDATORY)
- LONG → must satisfy `tp > entry > sl`. Abort otherwise.
- SHORT → must satisfy `sl > entry > tp`. Abort otherwise.

### Step 5: Execute Order — **only if Steps 1, 3, 4 all passed**
```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function() {
  var b = document.querySelectorAll('button');
  for (var i = 0; i < b.length; i++) {
    var t = b[i].textContent.trim();
    if ((t.includes('Buy') || t.includes('Sell')) && t.includes('MARKET')) {
      b[i].click(); return 'Executed: ' + t;
    }
  }
  return 'exec_nf';
})()`)
```

### Step 6: Post-fill row audit (HARD GATE)

After execute, re-read the scoped positions table and verify the newly-filled symbol appears WITH non-empty TP and SL cells. This is the gate that catches the NG1!-style silent failure:

```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function(){
  var root = document.querySelector('[data-name="account-manager"]') || document;
  var rows = root.querySelectorAll('table tr');
  for (var i = 0; i < rows.length; i++) {
    var tds = rows[i].querySelectorAll('td');
    if (tds.length < 6) continue;
    if ((tds[0].textContent || '').indexOf('SYMBOL_HERE') < 0) continue;
    var tp = (tds[4].textContent || '').trim();
    var sl = (tds[5].textContent || '').trim();
    var tpf = parseFloat(tp.replace(/[^\d.\-]/g,''));
    var slf = parseFloat(sl.replace(/[^\d.\-]/g,''));
    if (!tp || !sl || isNaN(tpf) || isNaN(slf) || tpf === 0 || slf === 0) {
      return 'VIOLATION_NAKED: ' + tds[0].textContent.trim();
    }
    return 'OK: TP=' + tp + ' SL=' + sl;
  }
  return 'ROW_NOT_FOUND';
})()`)
```

On `VIOLATION_NAKED`, immediately:
1. Click `button[data-name="edit-settings-cell-button"]` on that row.
2. Fill TP/SL in the Protect Position dialog.
3. Click `button[data-name="place-and-modify-button"]` (NOT "Confirm" — that selector has moved in recent TV builds).
4. Re-run the Step 6 audit. If still `VIOLATION_NAKED`, flatten the position via Close and log `FLATTENED_UNPROTECTED|<account>|<symbol>` on the Redis bus.

**The Step 6 audit is the final line of defence.** It is non-negotiable.

## Closing a Position

Scoped close with hover/mousedown fallback (TV disables the row Close button if the cursor hasn't entered the row first):

```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function(){
  var symbol = 'BINANCE:LINKUSDT';
  var root = document.querySelector('[data-name="account-manager"]') || document;
  var rows = root.querySelectorAll('table tr');
  for (var i = 0; i < rows.length; i++) {
    var tds = rows[i].querySelectorAll('td');
    if (tds.length < 1) continue;
    if ((tds[0].textContent || '').indexOf(symbol) < 0) continue;
    var btn = rows[i].querySelector('button[data-name="close-settings-cell-button"]');
    if (!btn) return 'NO_CLOSE_BUTTON';
    btn.dispatchEvent(new MouseEvent('mouseover', {bubbles: true}));
    btn.dispatchEvent(new MouseEvent('mousedown', {bubbles: true}));
    btn.dispatchEvent(new MouseEvent('mouseup',   {bubbles: true}));
    btn.click();
    return 'CLOSE_CLICKED';
  }
  return 'ROW_NOT_FOUND';
})()`)
```

**Verify the close landed.** Cursor's log noted a specific recurring bug: for `NYSE:T` the close click registered but the row persisted on the next read. The fix is a bounded re-read loop:

```python
for attempt in range(3):
    rows = read_scoped_positions()
    if symbol not in [r['sym'] for r in rows]:
        return 'CLOSED_VERIFIED'
    time.sleep(0.4)
return 'CLOSE_FAILED_ROW_PERSISTS'
```

## Min-Hold Gate Awareness (backend coordination)

`alpha_engine/outcome_resolver.py:min_hold_protect()` will refuse to close a non-crypto pick that is:
- In profit
- Less than `MIN_HOLD_HOURS = 8` since entry
- Whose first 4h candle was NOT red (or unknown)

**This skill must not fight that gate.** Before manually closing any non-crypto position, verify it's either:
- In loss (losers always released), OR
- At least 8h past entry, OR
- First 4h candle was red (trend broke early)

If a human-operator wants an override close inside 8h on a winner, document the override reason on the Redis bus as `MIN_HOLD_OVERRIDE|<account>|<symbol>|<reason>` so the watchdog doesn't flag it as an accidental scalp-flip.

## Audit Dashboard Integration

Before placing picks, read the canonical scored data:

```python
import json
with open('audit_dashboard/data/dashboard_data.json', 'r', encoding='utf-8') as f:
    d = json.load(f)
active = d['picks']['active']  # list of ~86 currently-active scored picks
```

Do NOT fetch from the live URL (`findtorontoevents.ca/audit`) — it's a SPA and returns loading placeholders to non-JS fetchers. The JSON on disk is the same data the dashboard renders from.

### Filter rules (enforced before deployment)

| Rule | Threshold | Rationale |
|------|-----------|-----------|
| Confidence sweet spot | `0.70 ≤ conf ≤ 0.85` | 87.4% WR inside, 22.2% WR at 0.90+ (overconfidence trap) |
| Smart score floor | `score ≥ 50` | Below = speculative, not book-grade |
| Asset class exclude | `SPORTS`, `BETTING` | Not tradeable on TV |
| Blocklist | see `BLOCKED_SYMBOLS` above | 2026-04-13 audit losers |
| Trust tier | prefer 6-7 (76.9% WR) | Avoid 1-3 (38% WR) |
| Direction | SHORT allowed in BEAR; LONG+conf≥0.80 is worst combo (25% WR) | Regime-aware |

## Position Sizing Justification (MANDATORY)

Every trade MUST state before execution:

1. **Size** (e.g., "3% of balance")
2. **Why this size** — tied to confidence, trust tier, R:R, regime, correlation, portfolio theme, liquidity, or volatility
3. **Deviation reason** if differing from portfolio default

Multi-trade sessions: output a summary table with size + justification per trade. No trade ships without a stated reason.

## Multi-Account Loop Discipline

Loops that iterate across portfolios must enforce:

1. **Exclude filter** applied FIRST: `exclude_account_patterns = ["MANUALBROKIE", "THE LEAP", "LEAP"]`.
2. **Retry budget** per account: max 3 switch attempts, max 2 TP/SL retries, max 1 close retry. After budget exhaustion, abort account and log.
3. **Hard abort trigger**: if 2 consecutive accounts fail on switch, STOP the entire loop — TV state is corrupted, do not continue fanning orders.
4. **Checkpoint screenshots** via `capture_screenshot(region="chart")` before and after each account's batch. Store in `tmp/tv_checkpoints/<account>_<timestamp>.png` for forensic replay.
5. **Redis handoff**: after each account's batch, publish `tv_paper_execution_progress` with `{account, symbols_placed, symbols_failed, naked_violations}`. Lets other agents observe and the watchdog track invariants.

## Known Failure Modes (from Cursor 2026-04-14 log)

| Failure | Root cause | Mitigation |
|---------|-----------|------------|
| `NO_ACCOUNT` after dropdown click | Account-name span updates async | 3-attempt verify loop with 250ms waits |
| TP/SL text set but not persisted to row | Dialog lost focus before change event | Use `nativeSet` + dispatch `input` AND `change` |
| Row `Close` / `Protect` buttons disabled | Row not hover-focused | Dispatch `mouseover`+`mousedown`+`mouseup` before click |
| `place-and-modify-button` not visible | Old selector name; TV renamed it | Use `button[data-name="place-and-modify-button"]` not `Confirm` |
| Phantom rows from other chart panels | Global `table tr` selector | Scope to `[data-name="account-manager"]` |
| `EXECUTED_NO_ROW` | Fill completed but panel hasn't repainted | 400ms wait + re-read, up to 3 times |
| Port 9222 collision with IDE | Two Chromium debuggers on same port | Use `TV_CDP_PORT=9223` |

## DO NOT
- Place trades without verifying account first (3-attempt verify loop)
- Place trades without stating position-size justification
- Place trades when Step 3 (TP/SL set) returns `BLOCKER_FAIL` or `VERIFY_FAIL`
- Skip the Step 6 post-fill row audit
- Use unscoped `document.querySelectorAll('table tr')` — always scope to account-manager
- Touch `__MANUALBROKIE_*` or `THE LEAP` portfolios, ever
- Deploy blocklisted symbols (NG1!, MNQ1!, MES1!, NYSE:T, FETUSDT LONG)
- Close an in-profit non-crypto winner inside 8h without a `MIN_HOLD_OVERRIDE` reason
- Go all LONGs in BEAR regime
- Trust 0.90+ confidence picks blindly (they WR 22.2%)
- Use flat commission — use percentage-based (0.04-0.05%)
- `taskkill /F /IM TradingView.exe` mid-session