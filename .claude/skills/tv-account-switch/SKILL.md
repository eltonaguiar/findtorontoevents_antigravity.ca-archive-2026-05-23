---
name: tv-account-switch
description: Switch between TradingView paper portfolios reliably using DOM index-click (NOT text-match, which has substring collisions on this user's account names). Verifies the post-switch account name, handles the dropdown's between-call auto-close, and warns when the user has manually clicked into a different account. Aliases — tv-switch, tv-account, tv-pick-acct.
---

# tv-account-switch

The user has ~13 paper portfolios with overlapping name substrings (`HIGHFWWRABV55_SCOREABOVE50`, `…_V2`, `…_V3`, `…_V4`). Text-match clicks pick the wrong row. Use DOM index instead.

## When to use

- Any workflow that operates on a specific paper account.
- After `tv-cdp-launch` returned green.
- Before reading positions, placing trades, or closing positions.

## Hard rules

1. **Never assume the current account.** Read `span.accountName-dm1wtgNn` before AND after every switch.
2. **Never trust text-match for the click.** Use index from a freshly-enumerated dropdown.
3. **Two MCP eval calls do not share dropdown state.** Each `ui_evaluate` is a fresh Runtime context; the dropdown auto-closes when focus shifts. Sequence: enumerate-in-one-eval → click-in-next-eval. Don't insert a third eval between them.
4. **The user can switch the account manually.** After any user message, re-verify before trading.

## Step 1 — Install helpers (once per page load)

```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function(){
  window.__curAcct = function(){
    return document.querySelector('span.accountName-dm1wtgNn')?.textContent.trim() || '';
  };
  window.__openDD = function(){
    document.querySelector('button.dropdownButton-dm1wtgNn').click();
    return 'opened';
  };
  window.__listAccts = function(){
    var divs = document.querySelectorAll('div.middle-RDCgMoEQ.hasTitle-RDCgMoEQ');
    var out = [];
    divs.forEach((d,i)=>out.push({i, txt: d.textContent.trim()}));
    return out;
  };
  window.__pickIdx = function(idx){
    var divs = document.querySelectorAll('div.middle-RDCgMoEQ.hasTitle-RDCgMoEQ');
    if (idx >= divs.length) return 'oob:' + divs.length;
    divs[idx].click();
    return 'clicked:' + divs[idx].textContent.trim();
  };
  return 'helpers ready';
})()`)
```

## Step 2 — Enumerate accounts

Open the dropdown and read the row list. The dropdown closes between MCP calls, so the read must be the very next eval.

Call 1:
```javascript
ui_evaluate(expression=`document.querySelector('button.dropdownButton-dm1wtgNn').click(); 'opened'`)
```

Call 2 (immediately after):
```javascript
ui_evaluate(expression=`(function(){var d=document.querySelectorAll('div.middle-RDCgMoEQ.hasTitle-RDCgMoEQ');return JSON.stringify(Array.from(d).map((x,i)=>({i, txt:x.textContent.trim()})));})()`)
```

You get something like:
```
[{"i":0,"txt":"HIGHFWWRABV55_SCOREABOVE50_V3"},
 {"i":1,"txt":"HIGHFWWRABV55_SCOREABOVE50_V2"},
 {"i":2,"txt":"_MANUALBROKIE_CONV_TRUST6p4"},
 {"i":3,"txt":"__VERIFIEDALPHA"},
 ...
 {"i":10,"txt":"The Leap CryptoTradingView"},
 ...]
```

The last row is `Create account…` — skip it. `The Leap Crypto` is a TV-native account with a badge appended (`TradingView`) — also skip unless explicitly requested.

**Watch for invisible prefix differences.** `_MANUALBROKIE_CONV_TRUST6p4` has ONE underscore; `__VERIFIEDALPHA` has TWO. The user's reminder list often types both as `__…` — trust the DOM enumeration, not the user's message.

## Step 3 — Click by index

Re-open + click in two sequential calls. **Do not insert any other call between** — the dropdown will close.

Call 1:
```javascript
ui_evaluate(expression=`document.querySelector('button.dropdownButton-dm1wtgNn').click(); 'opened'`)
```

Call 2:
```javascript
ui_evaluate(expression=`(function(){var d=document.querySelectorAll('div.middle-RDCgMoEQ.hasTitle-RDCgMoEQ');d[8].click();return 'clicked:'+d[8].textContent.trim();})()`)
```

Expected return: `clicked:<target name>`. If you get `Cannot read properties of undefined (reading 'click')`, the dropdown closed between calls — retry.

## Step 4 — Wait + verify (MANDATORY)

```bash
sleep 4    # account-switch animation + table refresh
```

```javascript
ui_evaluate(expression=`document.querySelector('span.accountName-dm1wtgNn')?.textContent.trim()`)
```

The returned string MUST equal the target. If not, repeat Step 3. Never proceed to position reads, trades, or closes without this match.

## Step 5 — Trade or read

You can now call `tv-positions-read`, `tv-paper-trade`, or `tv-close-positions` for this account.

## Anti-patterns (do NOT do these)

| Anti-pattern | Why it fails |
|---|---|
| `ui_click(by="text", value="HIGHFWWRABV55_SCOREABOVE50_V3")` | Matches the first row containing that substring — picks V2 or V4 if listed first |
| Single eval that opens dropdown, waits 500ms, then clicks | The Promise/setTimeout return value isn't awaited by MCP; result `{}` |
| Skipping the post-switch verify | Account-drift causes trades on the wrong portfolio (production outage 2026-05-09 — `feedback_tv_cdp_orchestrator_lessons_2026-05-09.md`) |
| Hard-coding indexes from memory | Order shifts when user adds/removes accounts. Always re-enumerate before clicking |

## Companion skills

- `tv-cdp-launch` — pre-flight
- `tv-positions-read` — what to call after the verified switch
- `tv-paper-trade` — placing orders (existing skill)
- `tv-close-positions` — bulk close
