# Events Counter Sync — Bug Investigation & Fix

## Summary

The "N EVENTS FOUND" counter in the site header showed a number that did not match the actual number of event cards visible on screen. This document covers the full investigation, confirmed root cause, and the fix applied.

---

## The Bug

| What the user saw | What the counter showed |
|---|---|
| 4 visible event cards | "11 EVENTS FOUND" |

---

## Architecture: Two Independent Filter Layers

The site has **two completely separate filtering mechanisms** that run sequentially:

```
events.json (4330 total events)
       │
       ▼
┌──────────────────────────────────────────────────────────────────┐
│  LAYER 1 — React (Next.js bundle via js-proxy-v2.php)            │
│  • Filters by: date range, past events, sold-out, price          │
│  • Result: renders e.g. 11 event cards for "Today"               │
│  • Also sets the "N EVENTS FOUND" counter in the DOM to 11       │
└──────────────────────────────────────────────────────────────────┘
       │  (React renders, counter = 11)
       ▼
┌──────────────────────────────────────────────────────────────────┐
│  LAYER 2 — Vanilla JS overlay in TORONTOEVENTS_ANTIGRAVITY/      │
│            index.html → applyFilters()                           │
│  • Filters by: multi-day events, TBD dates, past-date (string    │
│    comparison), distance/near-me                                 │
│  • Result: hides 7 of the 11 cards → 4 remaining visible         │
│  • NEVER updated the counter → still showed 11                   │
└──────────────────────────────────────────────────────────────────┘
       │  (DOM has 4 visible cards, but counter still reads 11)
       ▼
       User sees: "11 EVENTS FOUND" with only 4 cards displayed ← BUG
```

Console evidence from the live site:
```
📊 [Filter Results] Input: 4330, Output: 11, Filtered out: 4319
📋 [EventFeed] Display events: 11 (validEvents: 11, liveEvents: 4330)
[FILTERS] Shown: 4 Hidden: 7
```

---

## Playwright DOM Inspection

A custom diagnostic script (`tools/inspect_counter_dom.js`) was run with Playwright against the live site (`findtorontoevents.ca`). This confirmed the **exact counter DOM structure**:

```html
<!-- Confirmed via Playwright inspect_counter_dom.js — April 24, 2026 -->
<div class="flex flex-col">
  <span class="text-[4rem] font-black leading-none tracking-tighter text-white tabular-nums glow-text">
    1169             ← THE COUNTER SPAN (class: glow-text)
  </span>
  <span class="text-[10px] font-black uppercase tracking-widest text-[var(--pk-300)] mt-[-0.5rem] ml-1">
    Events Found (4330 node total)    ← LABEL SPAN
  </span>
</div>
```

Key findings:
- The counter is in a **sibling** `<span class="glow-text">` of the label span
- Both are direct children of the same `<div class="flex flex-col">`
- Previous fix code only found the **label** text node and rewrote `"(4330 node total)"` — it never touched the `glow-text` span with the actual big number

---

## Root Cause of the Previous Fix Failing

The fix applied in commit `8f44dedcaa` had a logic error. The code was:

```javascript
// BROKEN: only updates the label text "(N node total)"
if (lower.indexOf('events found') !== -1 && /\(\d+\s*node\s*total\)/i.test(raw)) {
  tNode.textContent = raw.replace(/\(\d+\s*node\s*total\)/i, '(' + shownCount + ' node total)');
  break;  // ← breaks immediately, never updates the BIG counter span
}
```

This changed `"Events Found (11 node total)"` → `"Events Found (4 node total)"` in the small sub-label, but the **big `<span class="glow-text">11</span>` was never touched**.

---

## The Fix

The corrected `applyFilters()` counter-sync code in `TORONTOEVENTS_ANTIGRAVITY/index.html`:

```javascript
// At the end of applyFilters(), after computing shownCount:
try {
  var _cw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null, false);
  var _ct;
  while ((_ct = _cw.nextNode())) {
    if ((_ct.textContent || '').toLowerCase().indexOf('events found') === -1) continue;

    // DOM structure (confirmed by Playwright):
    //   <div class="flex flex-col">
    //     <span class="...glow-text">1169</span>  ← UPDATE THIS SIBLING
    //     <span>Events Found (4330 node total)</span>  ← _ct lives inside HERE
    //   </div>
    var _labelSpan = _ct.parentElement;           // the "Events Found" span
    var _flexDiv   = _labelSpan ? _labelSpan.parentElement : null;  // the flex div

    var _updated = false;
    if (_flexDiv) {
      var _kids = _flexDiv.children;
      for (var _ki = 0; _ki < _kids.length; _ki++) {
        var _kid = _kids[_ki];
        if (_kid === _labelSpan) continue;        // skip the label
        var _kidText = (_kid.textContent || '').trim();
        if (_kid.children.length === 0 && /^\d+$/.test(_kidText)) {
          _kid.textContent = String(shownCount);  // ← UPDATE THE BIG NUMBER
          _updated = true;
          break;
        }
      }
    }

    // Also rewrite the "(N node total)" sub-label for consistency
    if (/\(\d+\s*node\s*total\)/i.test(_ct.textContent || '')) {
      _ct.textContent = (_ct.textContent || '').replace(
        /\(\d+\s*node\s*total\)/i,
        '(' + shownCount + ' node total)'
      );
    }

    // Fallback: if parentElement chain failed, try querySelectorAll up 4 levels
    if (!_updated) {
      var _leg = _ct.parentNode;
      for (var _step = 0; _step < 4 && _leg; _step++) _leg = _leg.parentNode;
      if (_leg && _leg.querySelectorAll) {
        var _desc = _leg.querySelectorAll('*');
        for (var _di = 0; _di < _desc.length; _di++) {
          if (_desc[_di].children.length === 0 && /^\d+$/.test((_desc[_di].textContent || '').trim())) {
            _desc[_di].textContent = String(shownCount);
            break;
          }
        }
      }
    }

    break;
  }
} catch (_e) {
  console.warn('[FILTERS] Counter sync error:', _e);
}
```

---

## Playwright Test Coverage

A new spec file covers this bug permanently:

**`tests/events_counter_sync.spec.ts`**

| Test | Description |
|---|---|
| `diagnostic: DOM structure and card breakdown` | Always-pass diagnostic — logs counter value, visible cards, hidden card titles, and DOM context |
| `counter matches visible card count after all filter layers` | **Core assertion**: `readCounter() === countVisibleCards()` |
| `counter stays correct after TBD toggle` | Counter must update correctly when TBD events are revealed/hidden |

Run:
```powershell
# Against live site (recommended):
$env:VERIFY_REMOTE="1"; npx playwright test tests/events_counter_sync.spec.ts --project="Desktop Chrome"

# Locally (needs serve_local.py):
npx playwright test tests/events_counter_sync.spec.ts --project="Desktop Chrome"
```

The `readCounter()` helper uses three strategies in priority order:
1. `document.querySelector('.glow-text')` — direct class selector (fastest, confirmed class name)
2. Sibling walk via `parentElement` chain from the label text node
3. `querySelectorAll('*')` walk up 5 ancestor levels (fallback)

---

## Why Only 4 Events Are Shown

The overlay `applyFilters()` hides events in three ways (all default-on):

| Filter | Condition | Default |
|---|---|---|
| **TBD** | `eventData.date` is null/empty/invalid, or card text contains "date unavailable" | Hidden |
| **Multi-day** | `isMultiDayEvent(eventData)` returns true | Hidden |
| **Past date** | `eventData.date.substring(0,10) < todayStr` | Hidden |

Of the 11 events React surfaced for "Today", 7 were hidden by these rules (likely multi-day events spanning multiple days). This is **correct filter behaviour** — the counter just wasn't updated to reflect it.

---

## Files Changed

| File | Change |
|---|---|
| `TORONTOEVENTS_ANTIGRAVITY/index.html` | Fixed `applyFilters()` counter sync to target the `glow-text` sibling span, not just rewrite the label text |
| `tests/events_counter_sync.spec.ts` | New Playwright spec with 3 tests verifying counter ↔ visible card parity |
| `playwright.config.ts` | Registered `events_counter_sync.spec.ts` in `testMatch` array |
| `tools/inspect_counter_dom.js` | Diagnostic tool used for DOM investigation (not part of test suite) |

---

## Commit

```
fix: correct events counter sync — update glow-text sibling span not just label text
```
