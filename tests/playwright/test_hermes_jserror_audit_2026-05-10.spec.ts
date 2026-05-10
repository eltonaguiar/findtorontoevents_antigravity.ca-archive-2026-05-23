/**
 * Independent verification of Hermes' 2026-05-10 JS-error audit claim.
 *
 * Hermes claimed: "single reported error on every page is an empty exception
 * ({\"message\": \"\", \"source\": \"exception\"}). Playwright/Puppeteer framework
 * artifact, NOT a site error."
 *
 * This spec captures the FULL exception details (message, name, stack, line,
 * url) and asserts: any error with a non-empty message OR with a stack-trace
 * pointing at a site-owned URL = real site error and the test fails.
 *
 * Run:
 *   VERIFY_REMOTE=1 npx playwright test --config=playwright.hermes_jserr.config.ts
 */

import { test, expect, Page } from '@playwright/test';

const isRemote =
  process.env.VERIFY_REMOTE === '1' || process.env.VERIFY_REMOTE === 'true';
const BASE =
  process.env.BASE_URL || (isRemote ? 'https://findtorontoevents.ca' : 'http://localhost:5173');

interface CapturedError {
  pageUrl: string;
  message: string;
  name: string;
  stack: string;
  isSiteOwned: boolean;
}

async function auditPage(page: Page, path: string): Promise<CapturedError[]> {
  const errors: CapturedError[] = [];
  page.on('pageerror', (err) => {
    const stack = err.stack || '';
    // Site-owned = stack mentions findtorontoevents.ca, /audit/, /next/_next/, etc.
    const isSiteOwned = /findtorontoevents\.ca|audit\/|hyrotrader|\/next\/_next\/|TORONTOEVENTS_ANTIGRAVITY/.test(stack);
    errors.push({
      pageUrl: path,
      message: err.message || '(empty)',
      name: err.name || '(no-name)',
      stack: stack.slice(0, 1000),
      isSiteOwned,
    });
  });
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      const text = msg.text();
      // Treat console.error as an error too if it's non-empty
      if (text && text.length > 1) {
        errors.push({
          pageUrl: path,
          message: text,
          name: 'console.error',
          stack: msg.location().url || '',
          isSiteOwned: /findtorontoevents\.ca|\/next\/_next\//.test(msg.location().url || ''),
        });
      }
    }
  });

  await page.goto(BASE + path, { waitUntil: 'domcontentloaded', timeout: 60_000 });
  await page.waitForTimeout(5_000); // let async errors surface
  return errors;
}

test.describe.configure({ timeout: 120_000 });

test.describe('Hermes 2026-05-10 JS-error audit verification', () => {
  for (const path of ['/index.html', '/audit/', '/audit/hyrotrader/']) {
    test(`independent audit ${path}`, async ({ page }) => {
      test.skip(!isRemote, 'Requires VERIFY_REMOTE=1');
      const errs = await auditPage(page, path);

      console.log(`\n=== ${path} ===`);
      console.log(`  total errors captured: ${errs.length}`);
      const empty = errs.filter(e => !e.message || e.message === '(empty)');
      const nonEmpty = errs.filter(e => e.message && e.message !== '(empty)');
      const siteOwned = errs.filter(e => e.isSiteOwned);
      console.log(`  empty-message: ${empty.length} (Hermes claimed these are framework artifacts)`);
      console.log(`  non-empty-message: ${nonEmpty.length}`);
      console.log(`  site-owned stack: ${siteOwned.length}`);

      for (const e of nonEmpty.slice(0, 5)) {
        console.log(`  [non-empty] ${e.name}: ${e.message.slice(0, 200)}`);
        if (e.stack) console.log(`    stack: ${e.stack.slice(0, 300)}`);
      }
      for (const e of siteOwned.slice(0, 5)) {
        console.log(`  [site-owned] ${e.name}: ${e.message.slice(0, 200)}`);
      }

      // Assertion: NO non-empty errors AND NO site-owned errors.
      // Empty-message framework artifacts are tolerated only if they have no stack.
      expect(siteOwned.length, `${path}: ${siteOwned.length} site-owned errors`).toBe(0);
      expect(nonEmpty.length, `${path}: ${nonEmpty.length} non-empty errors`).toBe(0);
    });
  }
});
