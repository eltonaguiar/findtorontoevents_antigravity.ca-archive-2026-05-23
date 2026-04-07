# TradingView MCP Guide

**Server:** `tradingview-mcp` (Node.js, CDP port 9222)
**78 tools** for reading and controlling a live TradingView Desktop chart.

---

## Setup

### 1. Launch TradingView Desktop with CDP enabled
```bash
# Auto-detect and launch:
mcp__tradingview-desktop__tv_launch()

# Or manually:
TradingView.exe --remote-debugging-port=9222
```

### 2. MCP config (`.cursor/mcp.json`)
```json
{
  "tradingview-desktop": {
    "command": "node",
    "args": ["node_modules/tradingview-mcp/src/server.js"],
    "env": { "TV_DEBUG_PORT": "9222" }
  }
}
```

### 3. Verify connection
```
mcp__tradingview-desktop__tv_health_check()
```
Returns: symbol, timeframe, chart type, CDP status.

---

## Quick Reference — Tool Categories

| Category | Tools | What For |
|----------|-------|----------|
| **Chart Control** | 8 | Change symbol, timeframe, chart type, scroll, zoom |
| **Data Reading** | 10 | OHLCV bars, quotes, indicator values, Pine output |
| **Pine Script** | 11 | Write, compile, analyze, save Pine scripts |
| **Drawing** | 5 | Draw lines, rectangles, text on chart |
| **Replay** | 6 | Bar replay mode for backtesting |
| **Alerts** | 3 | Create, list, delete price alerts |
| **UI Control** | 8 | Click, type, evaluate JS, panels, fullscreen |
| **Paper Trading** | via `ui_evaluate` | Place trades, manage positions (DOM automation) |
| **Tabs/Layouts** | 5 | Switch tabs, layouts, manage chart windows |
| **Batch** | 1 | Run actions across multiple symbols/timeframes |

---

## Chart Control

### Change Symbol
```
chart_set_symbol(symbol="BINANCE:BTCUSDT")
chart_set_symbol(symbol="NASDAQ:AAPL")
chart_set_symbol(symbol="FX:EURUSD")
chart_set_symbol(symbol="NYMEX:CL1!")  # Crude oil futures
```

### Change Timeframe
```
chart_set_timeframe(timeframe="1")    # 1 minute
chart_set_timeframe(timeframe="15")   # 15 minutes
chart_set_timeframe(timeframe="60")   # 1 hour
chart_set_timeframe(timeframe="D")    # Daily
chart_set_timeframe(timeframe="W")    # Weekly
```

### Change Chart Type
```
chart_set_type(chart_type="Candles")      # or "1"
chart_set_type(chart_type="HeikinAshi")   # or "8"
chart_set_type(chart_type="Line")         # or "2"
```

### Navigate
```
chart_scroll_to_date(date="2024-01-15")
chart_set_visible_range(from=1704067200, to=1706745600)  # Unix timestamps
chart_get_visible_range()
```

### Get Current State
```
chart_get_state()  # Returns symbol, timeframe, all indicator names + entity IDs
```

---

## Reading Data

### Price Data (OHLCV)
```
# Compact summary (recommended — saves context)
data_get_ohlcv(summary=true)

# Full bar data
data_get_ohlcv(count=100)
```

### Real-Time Quote
```
quote_get(symbol="BINANCE:BTCUSDT")
# Returns: last, open, high, low, close, volume
```

### Indicator Values
```
data_get_study_values()
# Returns current values for ALL visible indicators (RSI, MACD, BB, EMA, etc.)
```

### Indicator Details
```
data_get_indicator(entity_id="xxx")  # Get specific indicator inputs/outputs
```

### Strategy Tester Results
```
data_get_strategy_results()  # Performance metrics
data_get_equity()            # Equity curve
data_get_trades(max_trades=50)  # Trade list
```

---

## Reading Pine Script Output

For custom indicators that draw lines, labels, tables, or boxes:

```
# Horizontal price levels from line.new()
data_get_pine_lines(study_filter="My Indicator")

# Text labels with prices from label.new()
data_get_pine_labels(study_filter="Profiler")

# Table data from table.new()
data_get_pine_tables(study_filter="Dashboard")

# Price zones from box.new()
data_get_pine_boxes(study_filter="Supply Demand")
```

**Important:** Indicators must be VISIBLE on chart for these to work.

---

## Pine Script Development

### Full Development Workflow
```
# 1. Create new script
pine_new(type="indicator")

# 2. Write code
pine_set_source(source="//@version=6\nindicator('My RSI', overlay=false)\nplot(ta.rsi(close, 14))")

# 3. Analyze offline (catches bugs before compile)
pine_analyze(source="...")

# 4. Check compilation (server-side, no chart needed)
pine_check(source="...")

# 5. Compile and add to chart
pine_compile()
# Or use smart compile (detects button, reports errors):
pine_smart_compile()

# 6. Check for errors
pine_get_errors()

# 7. Read console/log output
pine_get_console()

# 8. Save
pine_save()
```

### Other Pine Tools
```
pine_get_source()           # Read current code from editor
pine_list_scripts()         # List all saved scripts
pine_open(name="My Strat")  # Open a saved script
```

---

## Indicators

### Add/Remove
```
# ADD — use FULL names, not abbreviations
chart_manage_indicator(action="add", indicator="Relative Strength Index")
chart_manage_indicator(action="add", indicator="MACD")
chart_manage_indicator(action="add", indicator="Bollinger Bands")
chart_manage_indicator(action="add", indicator="Volume")
chart_manage_indicator(action="add", indicator="Moving Average Exponential", inputs='{"length": 21}')

# REMOVE — need entity_id from chart_get_state()
chart_manage_indicator(action="remove", entity_id="xxx")
```

### Toggle Visibility
```
indicator_toggle_visibility(entity_id="xxx", visible=false)
```

### Change Inputs
```
indicator_set_inputs(entity_id="xxx", inputs='{"length": 50}')
```

---

## Drawing on Charts

```
# Horizontal line at price
draw_shape(shape="horizontal_line", point={"time": 1704067200, "price": 42000})

# Trend line between two points
draw_shape(shape="trend_line",
  point={"time": 1704067200, "price": 40000},
  point2={"time": 1706745600, "price": 45000},
  overrides='{"linecolor": "#ff0000", "linewidth": 2}')

# Rectangle zone
draw_shape(shape="rectangle",
  point={"time": 1704067200, "price": 40000},
  point2={"time": 1706745600, "price": 42000})

# Text annotation
draw_shape(shape="text", point={"time": 1704067200, "price": 43000}, text="Entry Zone")

# Manage drawings
draw_list()                          # List all drawings
draw_get_properties(entity_id="xxx") # Get properties
draw_remove_one(entity_id="xxx")     # Remove one
draw_clear()                         # Remove ALL
```

---

## Bar Replay (Backtesting)

```
# Start replay from a date
replay_start(date="2024-06-01")

# Step forward one bar
replay_step()

# Auto-play (set speed in ms, lower = faster)
replay_autoplay(speed=500)

# Execute trades during replay
replay_trade(action="buy")
replay_trade(action="sell")
replay_trade(action="close")

# Check status
replay_status()

# Stop and return to live
replay_stop()
```

---

## Alerts

```
alert_create(condition="crossing", price=45000, message="BTC hit 45K")
alert_create(condition="greater_than", price=50000)
alert_create(condition="less_than", price=40000)
alert_list()
alert_delete(alert_id="xxx")
```

---

## UI Control

### Panels
```
ui_open_panel(panel="pine-editor", action="open")
ui_open_panel(panel="strategy-tester", action="toggle")
ui_open_panel(panel="trading", action="open")
# Panels: pine-editor, strategy-tester, watchlist, alerts, trading
```

### Click, Type, Scroll
```
ui_click(by="text", value="Buy")
ui_click(by="data-name", value="side-control-buy")
ui_type_text(text="BTCUSDT")
ui_scroll(direction="up", amount=3)
ui_keyboard(key="Enter")
ui_hover(x=500, y=300)
ui_mouse_click(x=500, y=300)
ui_find_element(selector="button.buy")
```

### Execute JavaScript (Most Powerful Tool)
```
ui_evaluate(expression="document.title")

# Complex logic — wrap in IIFE
ui_evaluate(expression=`(function() {
  var rows = document.querySelectorAll('table tr');
  var data = [];
  for (var i = 0; i < rows.length; i++) {
    data.push(rows[i].textContent.trim());
  }
  return data.join('\\n');
})()`)
```

### Screenshots
```
capture_screenshot(region="chart")
capture_screenshot(region="full")
capture_screenshot(region="strategy_tester", filename="backtest_results")
```

---

## Paper Trading (via ui_evaluate)

Paper trading uses DOM automation through `ui_evaluate` since there's no dedicated API.

### Switch Account
```javascript
// Step 1: Open dropdown
ui_evaluate(`document.querySelector('button.dropdownButton-dm1wtgNn').click(); 'opened'`)

// Step 2: Click account
ui_evaluate(`(function(){
  var divs = document.querySelectorAll('div.middle-RDCgMoEQ.hasTitle-RDCgMoEQ');
  for (var i=0; i<divs.length; i++) {
    if (divs[i].textContent.trim() === 'TRUSTOURSCORE') { divs[i].click(); return 'clicked'; }
  }
  return 'not found';
})()`)

// Step 3: VERIFY (mandatory)
ui_evaluate(`document.querySelector('span.accountName-dm1wtgNn').textContent.trim()`)
```
Account names: `THEWINNERS`, `SCALPER`, `TESTER`, `TRUSTOURSCORE`, `BROKIE`, `zerounderscore`

### Read Positions
```javascript
ui_evaluate(`(function() {
  var rows = document.querySelectorAll('table tr');
  var positions = [];
  for (var j = 0; j < rows.length; j++) {
    var cells = rows[j].querySelectorAll('td');
    if (cells.length > 5) {
      var sym = cells[0] ? cells[0].textContent.trim() : '';
      if (sym.includes(':')) {
        positions.push(Array.from(cells).map(c => c.textContent.trim()).join(' | '));
      }
    }
  }
  return positions.join('\\n') || 'No positions';
})()`)
```

### Place a Trade
```javascript
// 1. Set symbol
chart_set_symbol(symbol="BINANCE:ETHUSDT")

// 2. Click Buy button
ui_evaluate(`(function() {
  var qb = document.querySelectorAll('[data-name*="buy"]');
  if (qb.length > 0) { qb[0].click(); return 'buy opened'; }
  return 'not found';
})()`)

// 3. Switch to Market order
ui_evaluate(`(function() {
  var btns = document.querySelectorAll('button');
  for (var i = 0; i < btns.length; i++) {
    if (btns[i].textContent.trim() === 'Market') { btns[i].click(); return 'Market'; }
  }
  return 'nf';
})()`)

// 4. Set TP and SL (CRITICAL — never skip)
ui_evaluate(`(function() {
  var nativeSet = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
  var inputs = document.querySelectorAll('input');
  var visible = [];
  for (var i = 0; i < inputs.length; i++) {
    if (inputs[i].offsetParent !== null && inputs[i].id !== 'quantity-field' && inputs[i].type === 'text')
      visible.push(inputs[i]);
  }
  if (visible.length >= 2) {
    visible[0].focus(); nativeSet.call(visible[0], 'TP_PRICE');
    visible[0].dispatchEvent(new Event('input', {bubbles: true}));
    visible[1].focus(); nativeSet.call(visible[1], 'SL_PRICE');
    visible[1].dispatchEvent(new Event('input', {bubbles: true}));
    return 'OK: TP=' + visible[0].value + ' SL=' + visible[1].value;
  }
  return 'FAIL: ' + visible.length + ' inputs';
})()`)

// 5. Execute (ONLY if step 4 returned "OK:")
ui_evaluate(`(function() {
  var btns = document.querySelectorAll('button');
  for (var i = 0; i < btns.length; i++) {
    var t = btns[i].textContent.trim();
    if (t.includes('MARKET') && (t.includes('Buy') || t.includes('Sell'))) {
      btns[i].click(); return 'Executed: ' + t;
    }
  }
  return 'not found';
})()`)
```

### Close a Position
```javascript
ui_evaluate(`(function() {
  var rows = document.querySelectorAll('table tr');
  for (var i = 0; i < rows.length; i++) {
    var cells = rows[i].querySelectorAll('td');
    if (cells.length > 3 && cells[0].textContent.includes('SYMBOL')) {
      var btns = rows[i].querySelectorAll('button');
      for (var j = 0; j < btns.length; j++) {
        if (btns[j].getAttribute('aria-label') === 'Close') {
          btns[j].click(); return 'Closed';
        }
      }
    }
  }
  return 'not found';
})()`)
```

### Edit Position (Add/Change TP/SL)
```javascript
// 1. Click edit on the position row
ui_evaluate(`(function() {
  var rows = document.querySelectorAll('table tr');
  for (var i = 0; i < rows.length; i++) {
    var cells = rows[i].querySelectorAll('td');
    if (cells.length > 3 && cells[0].textContent.includes('SYMBOL')) {
      var btns = rows[i].querySelectorAll('button');
      for (var j = 0; j < btns.length; j++) {
        var al = btns[j].getAttribute('aria-label') || '';
        if (al.includes('Edit') || al.includes('Protect')) {
          btns[j].click(); return 'Editing';
        }
      }
    }
  }
  return 'nf';
})()`)

// 2. Enable TP/SL toggles + set values (same as step 4 above)
// 3. Click Confirm
ui_evaluate(`(function() {
  var btns = document.querySelectorAll('button');
  for (var i = 0; i < btns.length; i++) {
    if (btns[i].textContent.trim() === 'Confirm') { btns[i].click(); return 'Confirmed'; }
  }
  return 'nf';
})()`)
```

---

## Tabs & Layouts

```
tab_list()                    # List open tabs
tab_new()                     # New tab
tab_switch(index=0)           # Switch to tab
tab_close()                   # Close current tab

layout_list()                 # List saved layouts
layout_switch(name="My Setup") # Switch layout
```

---

## Batch Operations

Run the same action across multiple symbols or timeframes:
```
batch_run(
  action="capture_screenshot",
  symbols=["BTCUSDT", "ETHUSDT", "SOLUSDT"],
  timeframes=["D", "4h"]
)
```

---

## Common Patterns

### Full Market Analysis
```
1. chart_set_symbol("BINANCE:BTCUSDT")
2. chart_set_timeframe("D")
3. chart_get_state()                    # See what indicators are on
4. data_get_ohlcv(summary=true)         # Price summary
5. quote_get("BINANCE:BTCUSDT")         # Current quote
6. data_get_study_values()              # All indicator readings
7. capture_screenshot(region="chart")   # Save chart image
```

### Pine Script Development Cycle
```
1. pine_new(type="strategy")
2. pine_set_source(source="...")
3. pine_analyze(source="...")           # Offline lint
4. pine_smart_compile()                 # Compile + add to chart
5. data_get_strategy_results()          # Check performance
6. data_get_trades(max_trades=20)       # Review trades
7. pine_save()
```

### Portfolio Maintenance
```
1. tv_health_check()                    # Verify connection
2. Switch to account (DOM click)
3. Read positions (table scrape)
4. Close losers (click Close buttons)
5. Place new picks (Buy + TP/SL)
6. Verify all positions have TP/SL
```

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| CDP connection failed | Relaunch TV with `--remote-debugging-port=9222` or use `tv_launch()` |
| Symbol not found | Use full format: `EXCHANGE:SYMBOL` (e.g., `BINANCE:BTCUSDT`) |
| Indicator add fails | Use FULL names: `"Relative Strength Index"` not `"RSI"` |
| Pine compile errors | Run `pine_analyze()` first for offline lint |
| Paper trade no TP/SL inputs | Click "Exits" or toggle TP/SL checkboxes before setting values |
| Account switch fails | Verify with `accountName-dm1wtgNn` span after clicking |
| DOM selectors break | TV updates CSS classes periodically — check current DOM |
