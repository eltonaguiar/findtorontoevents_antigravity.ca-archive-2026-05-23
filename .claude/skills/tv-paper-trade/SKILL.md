---
name: tv-paper-trade
description: Use when placing trades on TradingView paper trading portfolios, switching between accounts (SCALPER, TESTER, TRUSTOURSCORE, zerounderscore, BROKIE), or managing paper trading positions. Aliases - tvtrade, papertrade, place-picks
---

# TradingView Paper Trading Skill

Place, close, and manage positions across 5 paper trading portfolios via TradingView MCP.

## Portfolio Definitions

| Portfolio | Balance | Theme | SL Rule | TP Rule |
|-----------|---------|-------|---------|---------|
| SCALPER | ~$2K | Momentum scalps, cut losers fast | 0.5x ATR | 1.5x ATR (3:1 R:R) |
| TESTER | ~$3K | Experimental strategies, SHORT bias | 1x ATR | 1.5x ATR |
| TRUSTOURSCORE | ~$90K | Verified alpha, highest conviction only | 1x ATR | 2x ATR |
| BROKIE | ~$1K | Low-risk proven, always set TP/SL | 0.75x ATR | 1.5x ATR |
| zerounderscore | ~$100K | Diversified smart picks, balanced L/S | 1x ATR | 2x ATR |

## CRITICAL: Account Switching (DOM click — reliable)

**DO NOT use mouse coordinates** — row y-positions shift with scroll/window size. Use DOM:

### Step 1: Open dropdown
```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`document.querySelector('button.dropdownButton-dm1wtgNn').click(); 'opened'`)
```

### Step 2: Click target account row by exact text
```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function(){
  var divs = document.querySelectorAll('div.middle-RDCgMoEQ.hasTitle-RDCgMoEQ');
  for (var i=0; i<divs.length; i++) {
    if (divs[i].textContent.trim() === 'TARGET_NAME') { divs[i].click(); return 'clicked'; }
  }
  return 'not found';
})()`)
```
Replace `TARGET_NAME` with exact row text (no "USD" suffix): `THEWINNERS`, `SCALPER`, `TESTER`, `TRUSTOURSCORE`, `BROKIE`, or `zerounderscore`.

### Step 3: VERIFY (MANDATORY)
```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`document.querySelector('span.accountName-dm1wtgNn').textContent.trim()`)
```
Returned string must match target. If not, repeat steps 1-2.

**NEVER place a trade without verifying the account name first.**

## Placing a Trade

### Step 1: Set Symbol
```
mcp__tradingview-desktop__chart_set_symbol(symbol="BINANCE:BTCUSDT")
```

### Step 1.5: FUTURES HARD BLOCK (MANDATORY — do NOT skip)

**NEVER place futures trades on accounts under $25K.** Forensic audit (2026-04-12)
found that 2 micro-futures trades (MCL1! -$125, MNG1! -$82) destroyed 20.7% of a
$1,000 account in a single day. The non-futures book was +6.2% profitable.

**Root cause:** Futures contracts have built-in multipliers (MCL1! = $100/point,
MNG1! = $1,000/point per lot). A normal -1.25 point move on MCL1! = -$125, which
is 12.5% of a $1,000 account. This is UNACCEPTABLE risk per trade.

**ABORT if the symbol matches ANY of these patterns:**
- Ends with `1!` or `2!` (front-month futures: MCL1!, MNG1!, MES1!, MNQ1!, etc.)
- Starts with `NYMEX:`, `CME:`, `CBOT:`, `COMEX:`, `CBOE:` (futures exchanges)
- Contains `=F` (Yahoo-style futures: CL=F, GC=F, ES=F, NQ=F, etc.)
- Matches known micro-futures: MCL, MNG, MES, MNQ, MYM, M2K, MGC, SIL

**Allowed exceptions (ONLY on TRUSTOURSCORE or zerounderscore with >$50K balance):**
- MES (Micro E-mini S&P 500) — $5/point, manageable on large accounts
- MNQ (Micro E-mini Nasdaq) — $2/point

```
# Before proceeding to Step 2, check the symbol:
# If chart_symbol contains any futures pattern → ABORT with message:
# "BLOCKED: Futures symbol {symbol} is not allowed on {account} (${balance}).
#  Micro-futures position sizing requires >$25K and per-contract risk math.
#  See .claude/skills/tv-paper-trade/SKILL.md Step 1.5."
```

### Step 2: Set Order Type to Market
```
mcp__tradingview-desktop__ui_click(by="text", value="Market")
```

### Step 3: Set Direction
```javascript
// For LONG:
mcp__tradingview-desktop__ui_click(by="data-name", value="side-control-buy")
// For SHORT:
mcp__tradingview-desktop__ui_click(by="data-name", value="side-control-sell")
```

### Step 4: Set TP and SL via JavaScript — **HARD BLOCKER**
The order panel has 4 visible non-quantity inputs WHEN TP/SL section is expanded:
- visible[0] = TP ticks/points (ignore)
- visible[1] = TP price (SET THIS)
- visible[2] = SL ticks/points (ignore)
- visible[3] = SL price (SET THIS)

**CRITICAL:** If the TP/SL section is collapsed, `visible.length` will be 0 or 2 and
this step returns a fail string. **YOU MUST NOT PROCEED TO STEP 5 IF THIS STEP FAILS.**
Many violators on paper accounts came from agents who ignored the fail string and
executed the market order anyway — positions opened with no protection. **DO NOT DO THIS.**

If the TP/SL inputs aren't visible, EXPAND the Exits panel first:
```
mcp__tradingview-desktop__ui_click(by="text", value="Exits")
// OR look for a toggle with data-name="exits-control-toggle" or "exit-settings-expand"
// OR use the "Limits" tab instead of "Market" if Market view hides TP/SL
```

Then run Step 4:

```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function() {
  var nativeSet = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
  var inputs = document.querySelectorAll('input');
  var visible = [];
  for (var i = 0; i < inputs.length; i++) {
    if (inputs[i].offsetParent !== null && inputs[i].id !== 'quantity-field') visible.push(inputs[i]);
  }
  if (visible.length >= 4) {
    visible[1].focus(); nativeSet.call(visible[1], 'TP_PRICE');
    visible[1].dispatchEvent(new Event('input', {bubbles: true}));
    visible[1].dispatchEvent(new Event('change', {bubbles: true}));
    visible[3].focus(); nativeSet.call(visible[3], 'SL_PRICE');
    visible[3].dispatchEvent(new Event('input', {bubbles: true}));
    visible[3].dispatchEvent(new Event('change', {bubbles: true}));
    // Verify values actually landed
    var tp_got = visible[1].value, sl_got = visible[3].value;
    if (String(tp_got) === 'TP_PRICE' && String(sl_got) === 'SL_PRICE') {
      return 'OK: TP=' + tp_got + ' SL=' + sl_got;
    }
    return 'VERIFY_FAIL: tp=' + tp_got + ' sl=' + sl_got;
  }
  return 'BLOCKER_FAIL: only ' + visible.length + ' inputs visible — TP/SL section collapsed. EXPAND Exits panel first, then re-run Step 4. DO NOT PROCEED TO STEP 5.';
})()`)
```

**GATE: Before running Step 5, check that Step 4 returned a string starting with "OK:".
If it returned "BLOCKER_FAIL" or "VERIFY_FAIL", stop and fix the state. NEVER execute
a market order without confirmed TP/SL set.**

**For LONG:** TP must be ABOVE current price, SL must be BELOW.
**For SHORT:** TP must be BELOW current price, SL must be ABOVE.

### Step 4.5: Side-Sanity Gate (MANDATORY — do NOT skip)

After Step 4 returned `OK: TP=X SL=Y`, read the current quote and assert:
- LONG → `tp > entry > sl`. If not, ABORT (do not click Buy/Sell).
- SHORT → `sl > entry > tp`. If not, ABORT (do not click Buy/Sell).

A wrong-side TP/SL fills at market and instantly stops out. Cycle-7 violators
(JTOUSDT/SUIUSDT/OPUSDT/KITEUSDT/BTCUSDT/ADAUSDT/LINKUSDT) were opened because
agents ignored the `BLOCKER_FAIL` string and clicked Buy/Sell anyway.

**`tools/tv_paper_tpsl_audit.py` now runs as a watchdog** — any position you
open without TP/SL (or with inverted TP/SL) is broadcast on the Redis bus
tagged with the time window. Do not be the agent that trips it.

### Step 5: Execute Order — **ONLY if Steps 4 AND 4.5 passed**
```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function() {
  var b = document.querySelectorAll('button');
  for (var i=0;i<b.length;i++) {
    var t = b[i].textContent.trim();
    if ((t.includes('Buy') || t.includes('Sell')) && t.includes('MARKET')) {
      b[i].click(); return 'Executed: ' + t;
    }
  }
  return 'not found';
})()`)
```

### Step 6: Verify Execution — **MANDATORY TP/SL AUDIT**
After execute, read the positions row for the newly-filled pick and **confirm TP and SL
columns are populated**. If either is blank, the trade opened without protection — use
the Protect Position dialog IMMEDIATELY to set them before doing anything else:

```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function() {
  var rows = document.querySelectorAll('table tr');
  for (var i = 0; i < rows.length; i++) {
    var cells = rows[i].querySelectorAll('td');
    if (cells.length >= 10) {
      var sym = cells[0].textContent.trim();
      if (sym === 'BINANCE:SYMBOL_HERE') {
        var tp = cells[4].textContent.trim();
        var sl = cells[5].textContent.trim();
        if (!tp || !sl) {
          return 'VIOLATION: ' + sym + ' opened without TP/SL. Click Protect Position now.';
        }
        return 'OK: TP=' + tp + ' SL=' + sl;
      }
    }
  }
  return 'nf';
})()`)
```

If the audit returns "VIOLATION:", click the `button[data-name="edit-settings-cell-button"]`
on that position's row, fill TP/SL in the Protect Position dialog, and click Confirm.

**Never leave a market order unprotected.** This is a hard rule. Positions without TP/SL
accumulate runaway losses on drawdown.

## Closing a Position

```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function() {
  var rows = document.querySelectorAll('table tr');
  for (var i = 0; i < rows.length; i++) {
    var cells = rows[i].querySelectorAll('td');
    if (cells.length > 3 && cells[0].textContent.includes('SYMBOL')) {
      var btns = rows[i].querySelectorAll('button');
      for (var j = 0; j < btns.length; j++) {
        if (btns[j].textContent.trim() === 'Close' || btns[j].getAttribute('aria-label') === 'Close') {
          btns[j].click(); return 'Closed SYMBOL';
        }
      }
    }
  }
  return 'not found';
})()`)
```

## Reading Current Positions

```javascript
mcp__tradingview-desktop__ui_evaluate(expression=`(function() {
  var rows = document.querySelectorAll('table tr');
  var positions = [];
  for (var j = 0; j < rows.length; j++) {
    var cells = rows[j].querySelectorAll('td');
    if (cells.length > 5) {
      var sym = cells[0] ? cells[0].textContent.trim() : '';
      if (sym.includes(':')) {
        positions.push(Array.from(cells).map(function(c) { return c.textContent.trim(); }).join(' | '));
      }
    }
  }
  return positions.join('\\n');
})()`)
```

## ATR-Based TP/SL Calculator

Approximate daily ATR percentages for common symbols:
| Symbol | ATR% | 0.5x ATR | 1x ATR | 1.5x ATR | 2x ATR |
|--------|------|----------|--------|----------|--------|
| BTCUSDT | 2.5% | 1.25% | 2.5% | 3.75% | 5.0% |
| ETHUSDT | 3.2% | 1.6% | 3.2% | 4.8% | 6.4% |
| SOLUSDT | 4.1% | 2.05% | 4.1% | 6.15% | 8.2% |
| BNBUSDT | 2.0% | 1.0% | 2.0% | 3.0% | 4.0% |
| XRPUSDT | 3.5% | 1.75% | 3.5% | 5.25% | 7.0% |
| ALGOUSDT | 5.0% | 2.5% | 5.0% | 7.5% | 10.0% |
| AVAXUSDT | 5.0% | 2.5% | 5.0% | 7.5% | 10.0% |
| LINKUSDT | 5.0% | 2.5% | 5.0% | 7.5% | 10.0% |
| DOGEUSDT | 4.0% | 2.0% | 4.0% | 6.0% | 8.0% |
| TRUMPUSDT | 8.0% | 4.0% | 8.0% | 12.0% | 16.0% |

## Scoring Data Integration

Before placing picks, check the scored data from:
- `audit_dashboard/data/dashboard_data.json` — scored active picks
- `alpha_engine/data/smart_picks.json` — curated top picks
- `alpha_engine/data/walkforward_results.json` — strategy validation

Key scoring rules:
- **Confidence 0.75-0.79 = SWEET SPOT** (87.4% WR)
- **Confidence 0.90+ = DANGER** (22.2% WR, overconfident)
- **Trust 6-7 = best tier** (76.9% WR)
- **Trust 1-3 = avoid** (38.0% WR)
- **SHORT outperforms LONG** in BEAR regime (56% vs 49% WR)
- **LONG + conf >= 0.80 = worst combo** (25% WR)

## Position Sizing Justification (MANDATORY)

Every trade MUST include a written justification for its position size BEFORE execution. State:

1. **Size chosen** (e.g., "3% of balance" or "5%")
2. **Why this size** — link it to one or more of: confidence score, trust tier, R:R, regime, correlation with existing positions, portfolio theme, liquidity, or volatility
3. **Deviation reason (if any)** — if you size differently than default for this portfolio, explain why (e.g., "downsized to 2% because SHORT in BEAR regime with low-trust strategy", "upsized to 8% because trust-7 PROVEN tier + 0.77 confidence sweet spot + uncorrelated to book")

### Futures Sizing Override (HARD RULE - MANDATORY)

For futures symbols (for example `NYMEX:MCL1!`, `NYMEX:MNG1!`, `CME_MINI:*`), do NOT size by notional %.  
Size by max dollar risk from stop distance:

1. `risk_cap_usd = equity * 0.02` to `equity * 0.05` (absolute max)
2. `risk_per_contract_usd = abs(entry - sl) * point_value_usd`
3. `contracts = floor(risk_cap_usd / risk_per_contract_usd)`
4. If `contracts < 1`, do not place the trade unless you can use a smaller contract spec (micro) or a tighter validated stop.

**Example (BROKIE $1,000 account):**
- `MCL1!` point value is ~$100/point
- 1 lot with a 1.25 point SL risks `1.25 * 100 = $125`
- `$125` is `12.5%` of account and violates the 2-5% cap (`$20-$50`)
- Result: **1-lot trade is forbidden** at that stop distance

Never submit a futures order until this math is written in the execution note.

Default sizing per portfolio (unless justified otherwise):
- SCALPER: 3-5% (tight stops allow larger % exposure)
- TESTER: 2-4% (experimental = smaller)
- TRUSTOURSCORE: 5-10% (high conviction allowed)
- BROKIE: 2-5% risk per trade (hard cap; futures often require micro contracts or skip)
- zerounderscore: 2-5% (diversified = smaller per-position)

If you place multiple differently-sized trades in one session, output a summary table with the size and justification for each. No trade goes in without a stated reason.

## DO NOT
- Place trades without verifying account first
- Place trades without stating position-size justification
- Size futures by notional % without a stop-based dollar-risk calculation
- Use flat commission - use percentage-based (0.04-0.05%)
- Skip TP/SL on any trade
- Go all LONGs in BEAR regime
- Trust 0.90+ confidence picks blindly
