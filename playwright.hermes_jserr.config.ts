import { defineConfig } from '@playwright/test';

// Isolated config for Hermes JS-error audit verification.
// No webServer; spec checks remote site only when VERIFY_REMOTE=1.
// testMatch narrowed to the single spec to avoid EPERM scans of .worktrees/.
export default defineConfig({
  testDir: './tests/playwright',
  testMatch: 'test_hermes_jserror_audit_2026-05-10.spec.ts',
  timeout: 120_000,
  retries: 0,
  use: {
    headless: true,
    viewport: { width: 1280, height: 720 },
    ignoreHTTPSErrors: true,
    video: 'off',
    screenshot: 'off',
    userAgent:
      'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
  },
  projects: [
    {
      name: 'chromium',
    },
  ],
});
