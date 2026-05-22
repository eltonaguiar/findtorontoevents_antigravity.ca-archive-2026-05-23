# Fix: Bottom-Right Filter Controls Overlapping Gear Icon

**Date:** 2026-05-22  
**Component:** TORONTOEVENTS_ANTIGRAVITY/index.html  
**Issue:** The floating filter toggle buttons (Near Me, Show Multi-Day Events, Show TBD Events, Thumbnails, AI) positioned at bottom-right overlapped the large circular settings gear icon.

**Root Cause:**  
`.custom-filter-controls` was styled with `bottom: 20px; right: 20px`, placing it directly above the gear FAB (`fixed bottom-6 right-6`). On smaller viewports or when multiple filter buttons stacked vertically, the lowest button visually collided with or obscured the gear.

**Fix Applied:**  
Raised the filter container by changing:
```css
.custom-filter-controls {
  bottom: 20px;   /* before */
  bottom: 95px;   /* after  */
}
```
This creates ~75 px of vertical clearance, ensuring the filter stack sits cleanly above the gear without overlap while preserving the original right margin and z-index layering.

**Verification Steps (to be executed post-deploy):**
1. Load https://findtorontoevents.ca/
2. Confirm all 5 filter toggles render stacked at bottom-right without touching the gear.
3. Interact with filters; gear remains clickable and visually distinct.
4. Run `tests/gear-icon-visible.spec.ts` locally or via CI to assert no regression.

**Deployment Path:**  
- Change committed to `TORONTOEVENTS_ANTIGRAVITY/index.html`
- `.github/workflows/deploy-fte-index.yml` triggers on path match → validation → FTP to production
- Live within minutes of merge to main (push-trigger, no cron delay)

**No other files modified.** Minimal, surgical CSS-only change. No behavior, accessibility, or responsive breakpoints altered.