## What was broken

- In `audit_dashboard/template.html`, `buildVerifiedEdgeIndex()` computed `trackStrats` before `verifiedStrats` was initialized and populated.
- In the same function, `trackCombos` was computed before `goldenCombos` was populated.
- In `getVerifiedTier()`, `idx`, `s`, and `combo_key` were referenced before assignment, and there was unreachable code after an early return.

## What was changed

- Reordered `buildVerifiedEdgeIndex()` so `goldenCombos` and `verifiedStrats` are built first, then `trackCombos` and `trackStrats` are derived from those finalized indexes.
- Reordered `getVerifiedTier()` so index/key values are initialized before any access that depends on them.
- Removed unreachable code path by moving tier checks into a single reachable flow (`GOLDEN`/`VERIFIED` first, then `TRACK`, then `null`).

## How it was verified

- Ran repository test script before edits:
  - `npm run test:hc-filter` (passes)
- Ran syntax/lint-focused validation after edits:
  - Extracted inline `<script>` blocks from `audit_dashboard/template.html`
  - `npx -y eslint --no-config-lookup --parser-options '{"ecmaVersion":2021,"sourceType":"script"}' --global window --global document --global console --global fetch --global Date --global URL --rule '{"no-use-before-define":[2,{"functions":false,"classes":true,"variables":true}],"no-unreachable":2}' tmp_template_scripts.js audit_dashboard/dashboard_enhancements.js`
  - Confirmed the forward-reference/unreachable findings in the verified-edge functions are resolved.
