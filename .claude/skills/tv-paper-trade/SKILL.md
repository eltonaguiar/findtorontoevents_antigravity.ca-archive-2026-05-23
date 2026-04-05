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

### Step 4: Set TP and SL via JavaScript
The order panel has 4 visible non-quantity inputs:
- visible[0] = TP ticks/points (ignore)
- visible[1] = TP price (SET THIS)
- visible[2] = SL ticks/points (ignore)
- visible[3] = SL price (SET THIS)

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
    return 'TP=TP_PRICE SL=SL_PRICE';
  }
  return 'fail: ' + visible.length + ' inputs';
})()`)
```

**For LONG:** TP must be ABOVE current price, SL must be BELOW.
**For SHORT:** TP must be BELOW current price, SL must be ABOVE.

### Step 5: Execute Order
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

### Step 6: Verify Execution
Take screenshot and confirm the position appeared in the positions list.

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

Default sizing per portfolio (unless justified otherwise):
- SCALPER: 3-5% (tight stops allow larger % exposure)
- TESTER: 2-4% (experimental = smaller)
- TRUSTOURSCORE: 5-10% (high conviction allowed)
- BROKIE: 5-10% (tiny account, must meaningfully move balance)
- zerounderscore: 2-5% (diversified = smaller per-position)

If you place multiple differently-sized trades in one session, output a summary table with the size and justification for each. No trade goes in without a stated reason.

## DO NOT
- Place trades without verifying account first
- Place trades without stating position-size justification
- Use flat commission - use percentage-based (0.04-0.05%)
- Skip TP/SL on any trade
- Go all LONGs in BEAR regime
- Trust 0.90+ confidence picks blindly
