import { defineConfig, devices } from '@playwright/test';

// Isolated config to run PR #860 spec in isolation.
// Default playwright.config.ts has testDir='.' which trips EPERM on
// .worktrees/.../.pytest_cache during glob scan.
//
// Usage:
//   VERIFY_REMOTE=1 npx playwright test --config=playwright.pr860.config.ts

export default defineConfig({
  testDir: 'tests/playwright',
  testMatch: ['test_pr860_dating_today_visible.spec.ts'],
  timeout: 180_000,
  reporter: 'list',
  use: {
    headless: true,
    viewport: { width: 1280, height: 900 },
    actionTimeout: 10_000,
    navigationTimeout: 60_000,
  },
  projects: [
    { name: 'Desktop Chrome', use: { ...devices['Desktop Chrome'] } },
  ],
});
