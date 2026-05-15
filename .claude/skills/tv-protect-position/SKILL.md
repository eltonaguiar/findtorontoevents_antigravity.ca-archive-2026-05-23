---
name: tv-protect-position
description: Attach a Take-Profit and Stop-Loss to an ALREADY-OPEN TradingView Desktop position that filled without protection. Use for "position has empty TP/SL", "Protect Position", "VIOLATION position unprotected", "add TP/SL to open trade". Verified live 2026-05-15. Aliases - tv-protect, protect-position, tv-tpsl, fix-unprotected.
---

# tv-protect-position — TP/SL onto an already-open position

When a market order filled but the Positions table shows empty TP/SL columns.
This procedure was verified end-to-end on a live HYROTRADER BTCUSDT Long —
the row went from empty to `Take profit 80,500 / Stop loss 78,000`.

For sending the JS reliably (no quoting errors), use `/tv-eval-bridge`.

## The two traps that waste hours

1. **"Protect Position" is NOT a modal dialog.** It renders **inline in the
   right-side trading panel** (the `Exits` section). Querying `[role="dialog"]`
   returns nothing — stop looking for a modal.
2. **The TP/SL toggle is a React `input[role="switch"]`.** `.click()` the
   input ELEMENT directly — never the `switcher-*` / `thumb` wrapper span
   (React ignores wrapper events). The price input is **greyed/disabled until
   its toggle is ON** — so enable the toggle BEFORE setting the price, always.
   If you `nativeSet` a price while the toggle is off, Confirm silently
   discards it and the row stays empty.

## Procedure (P1–P5)

### P1 — open the inline Protect panel for that row
```
mcp__tradingview-desktop__ui_click(by="data-name", value="edit-settings-cell-button")
```

### P2 — enable BOTH toggles FIRST (before any price)
```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function(){
  ['Take profit, price','Stop loss, price'].forEach(function(l){
    var le=[].slice.call(document.querySelectorAll('*')).find(function(e){
      return !e.children.length && e.textContent.trim()===l;});
    if(!le)return; var b=le;
    for(var i=0;i<8;i++){b=b.parentElement;if(!b)break;
      var cb=b.querySelector('input[type=checkbox],input[role=switch]');
      if(cb){if(cb.checked!==true && cb.getAttribute('aria-checked')!=='true')cb.click();return;}}
  }); return 'toggles-on';
})()`)
```

### P3 — set TP + SL via the native setter
LONG: TP above fill, SL below. SHORT: TP below, SL above.
```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function(){
  var ns=Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype,'value').set;
  [{t:'Take profit, price',v:'TP_PRICE'},{t:'Stop loss, price',v:'SL_PRICE'}].forEach(function(it){
    var le=[].slice.call(document.querySelectorAll('*')).find(function(e){
      return !e.children.length && e.textContent.trim()===it.t;});
    if(!le)return; var b=le,inp=null;
    for(var i=0;i<8;i++){b=b.parentElement;if(!b)break;
      var c=[].slice.call(b.querySelectorAll('input')).filter(function(x){
        return x.type!=='checkbox'&&x.offsetParent!==null;});
      if(c.length){inp=c[0];break;}}
    if(!inp)return;
    inp.focus(); ns.call(inp,it.v);
    inp.dispatchEvent(new Event('input',{bubbles:true}));
    inp.dispatchEvent(new Event('change',{bubbles:true}));
    inp.dispatchEvent(new KeyboardEvent('keydown',{bubbles:true,key:'Enter'}));
    inp.blur();
  }); return 'prices-set';
})()`)
```

### P4 — Confirm
```
mcp__tradingview-desktop__ui_click(by="data-name", value="place-and-modify-button")
```
(`Discard` is `data-name="button-back"` — do not click that.)

### P5 — VERIFY (mandatory)
Re-read the row (`[data-name="Paper.positions-table"]` → `tr.ka-row`; columns:
Symbol, Side, Qty, AvgFill, TakeProfit, StopLoss, …). TP and SL MUST be
non-empty. If still empty, repeat P2 — the toggle did not take. Do NOT trade
anything else on that book until the position is protected.

## Side-sanity check (do not skip)

Before P3, assert the prices are on the correct side of the entry:
- LONG → `TP > entry > SL`
- SHORT → `SL > entry > TP`

A wrong-side TP/SL fills at market and instantly stops the position out.

## Failure modes

| Failure | Cause | Fix |
|---|---|---|
| `[role="dialog"]` query empty | Protect Position is inline, not modal | query the right-side `Exits` panel; anchor by label text |
| toggle won't flip | clicked the `switcher-*`/`thumb` span | `.click()` the `input[role=switch]` element directly |
| price input greyed/disabled | toggle still OFF | run P2 before P3 |
| Confirm leaves row empty | price set with toggle off, or no `input`/`change` events | toggle on first + native-setter + event dispatch |
| `ui eval` SyntaxError / quoting error | complex JS through a shell | use `/tv-eval-bridge` (MCP tool direct, or base64) |
| no `data-name` on elements | TV uses rotating hashed CSS classes | locate by section-label text, walk up to the field block |

## Companion skills

- `/tv-eval-bridge` — run the JS above without quoting errors
- `/tv-paper-trade` — full placement flow (this procedure is also Step 6 there)
- `/tv-positions-read` — read the positions table
