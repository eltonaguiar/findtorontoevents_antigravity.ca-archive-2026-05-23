/**
 * Public sports dashboard JSON (no auth). Catches regressions in stale-pending + core metrics keys.
 * Run: npx playwright test tests/sports_api_dashboard.spec.ts
 * Override: SPORTS_DASHBOARD_URL=https://...
 */
import { test, expect } from '@playwright/test';

const DASHBOARD_URL =
  process.env.SPORTS_DASHBOARD_URL ||
  'https://findtorontoevents.ca/live-monitor/api/sports_bets.php?action=dashboard';

test('sports_bets dashboard JSON has required keys', async ({ request }) => {
  const res = await request.get(DASHBOARD_URL);
  expect(res.ok(), `dashboard HTTP ${res.status()} for ${DASHBOARD_URL}`).toBe(true);
  const d = await res.json();
  expect(d.ok, 'dashboard ok field').toBe(true);

  for (const k of [
    'bankroll',
    'clv_quadrants',
    'by_market',
    'pending_exposure_by_sport',
    'risk_budget',
    'by_sport',
    'pending_stale_14d_count',
    'pending_stale_14d_stake',
    'oldest_stale_pending_commence',
    'stale_pending_hint',
  ]) {
    expect(d, `missing ${k}`).toHaveProperty(k);
  }

  expect(typeof d.pending_stale_14d_count).toBe('number');
  expect(typeof d.pending_stale_14d_stake).toBe('number');
});
