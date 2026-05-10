# JS-Error Audit — Independent Verification of Hermes Claim

**Date:** 2026-05-10
**Verified by:** Claude Code (Opus 4.7, 1M)
**Method:** Playwright headless Chromium, captured `pageerror` + `console.error` with full stack
**Spec:** [tests/playwright/test_hermes_jserror_audit_2026-05-10.spec.ts](../tests/playwright/test_hermes_jserror_audit_2026-05-10.spec.ts)
**Config:** [playwright.hermes_jserr.config.ts](../playwright.hermes_jserr.config.ts)
**Run:** `VERIFY_REMOTE=1 npx playwright test --config=playwright.hermes_jserr.config.ts`

---

## Verdict vs [Hermes audit](2026-05-10-js-error-audit.md)

| Page | Hermes verdict | Claude verdict | Match? |
|------|---------------|---------------|--------|
| `/index.html` (homepage) | PASS — no real errors | **FAIL — React error #418 + dev-localhost script** | ❌ |
| `/audit/` | PASS | PASS — 0 errors captured | ✅ |
| `/audit/hyrotrader/` | PASS | PASS — 0 errors captured | ✅ |

**Hermes' "single empty exception is framework artifact" claim**: my run captured **0 framework artifacts** on any page, so that part of Hermes' analysis was untestable in my Playwright config. Could be Puppeteer-specific or a version difference.

**Hermes' homepage PASS verdict is REFUTED.** Two real issues found.

---

## Homepage findings (`https://findtorontoevents.ca/index.html`)

### Issue 1: React hydration error (P1 — real site bug)

```
Error: Minified React error #418
URL: https://findtorontoevents.ca/next/_next/static/chunks/dde2c8e6322d1671.js:1:46661
```

React error #418 = "Hydration failed because the initial UI does not match what was rendered on the server" (server/client HTML mismatch). The accompanying `[EventFeed] 'now' not set yet` log Hermes saw is the proximate cause — `now` is undefined at hydration but populated client-side, so SSR HTML diverges from CSR HTML. Hermes flagged this as "benign", but React itself promotes it to a thrown error in production builds.

**Impact:** every homepage visitor's React tree partially re-mounts after hydration mismatch → flicker, lost interaction state, possible widget remount. Not crash-level but not "no real error" either.

**Likely fix path:** in the EventFeed component, gate the `now`-dependent render with `useEffect` + `useState(null)` so SSR emits the null-state and CSR transitions to the live state. Or pass server-side `now` via `getServerSideProps`/`generateStaticParams`.

### Issue 2: Localhost ingest endpoint embedded in production (P2 — leak)

```
Failed to load resource: net::ERR_CONNECTION_REFUSED
URL: http://127.0.0.1:7838/ingest/cbcf5ebc-6da5-4c41-9395-1ff7608baae2
```

Production homepage has a `<script>`/`fetch` pointing at `localhost:7838` — a dev/local-tooling ingest endpoint that's leaking into the deployed bundle. Two requests fired (probably retry). Always fails for end users (their localhost has nothing on 7838). UUID in the path looks like a session/build ID.

**Likely source:** debugging instrumentation (Next.js dev mode? OpenTelemetry collector?) wired into the prod build via a missing `NODE_ENV` guard or an unstripped dev import.

**Impact:** noise, not security — but every visitor's browser fails this fetch and console-spams. Anti-pattern in a prod build.

**Fix:** grep the `TORONTOEVENTS_ANTIGRAVITY` source for `127.0.0.1:7838` and gate behind `process.env.NODE_ENV === 'development'`.

### Third-party 400s (NOT site bugs — flagged via stack-URL substring match)

```
googleads.g.doubleclick.net/pagead/ads?...&url=https://findtorontoevents.ca/index.html...  → 400 ×2
```

These are AdSense ad-slot fetches returning 400. They matched the site-owned regex only because the doubleclick URL embeds `findtorontoevents.ca` in its `url=` query param. Real cause is invalid `slotname` / `client` mismatch on Google's side — not a site bug. Document and ignore.

---

## /audit/ + /audit/hyrotrader/ — concur with Hermes

Both pages: 0 `pageerror`, 0 `console.error`, 0 captured anything. Hermes' PASS verdict for these two pages is corroborated.

---

## Methodology delta — why Hermes missed the React error

Hermes captured "uncaught exceptions" via what reads like a Puppeteer-CDP browser tool. That tool may suppress the React-thrown error if React catches it in an error boundary (or treat it as console.warn rather than error). My Playwright spec listens to `page.on('pageerror', ...)` which fires for any uncaught error reaching `window`, including React-rethrown ones. The hydration error makes it past React's recovery and becomes an unhandled error event — Playwright catches it, the Hermes tool didn't.

Practical takeaway: don't trust a single browser-automation tool's "no errors" verdict for SSR React pages. React hydration mismatches are often invisible to high-level "console only" checks but trigger real `pageerror` events.

---

## Action items

1. **P1** — file ticket / open PR against `eltonaguiar/TORONTOEVENTS_ANTIGRAVITY` for the EventFeed `now`-hydration mismatch (React #418).
2. **P2** — strip the `127.0.0.1:7838/ingest/...` script from the production build (NODE_ENV guard or remove the dev integration entirely).
3. **Process** — add this Playwright spec to the hourly CI so future hydration regressions block deploy.

---

*Spec, config, and full Playwright output reproducible via `VERIFY_REMOTE=1 npx playwright test --config=playwright.hermes_jserr.config.ts`.*
