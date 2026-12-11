import { defineConfig, devices } from '@playwright/test'

/**
 * End-to-end tests: a real browser against a real ZIM served by kiwix-serve.
 *
 * E2E_BASE_URL: where the ZIM built from the reference selection is served,
 *   (see scraper/tests-integration/README.md)
 * E2E_CHROMIUM_PATH: a Chromium to use instead of the one Playwright installs
 */
// pages are opened relative to it: it takes a trailing slash
const baseURL = (process.env.E2E_BASE_URL ?? 'http://localhost:8080/content/ted_tests').replace(
  /\/*$/,
  '/'
)
const executablePath = process.env.E2E_CHROMIUM_PATH || undefined

export default defineConfig({
  testDir: './e2e',
  // not *.spec.ts: these are for vitest
  testMatch: '**/*.e2e.ts',
  outputDir: './e2e-results',
  // tests share one small server and play videos: one at a time is plenty
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  timeout: 60_000,
  reporter: process.env.CI ? [['list'], ['github']] : 'list',
  use: {
    baseURL,
    // a click on what is not there fails soon, not when the test runs out of time
    actionTimeout: 10_000,
    launchOptions: { executablePath },
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure'
  },
  projects: [
    {
      name: 'desktop',
      use: { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 } }
    },
    {
      name: 'phone',
      // a phone, played by Chromium: touch, small screen
      use: { ...devices['Pixel 7'] }
    }
  ]
})
