import { defineConfig, devices } from "@playwright/test";

/**
 * Real-browser E2E suite against the actually-running dev servers (not a
 * mocked API layer) - `npm run dev` on :3000 and `uvicorn` on :8000 must
 * both already be up. `globalSetup` mints one real backend session so the
 * "authenticated" project starts every test already signed in, without
 * driving a real Google OAuth consent screen headlessly.
 */
export default defineConfig({
  testDir: "./e2e",
  globalSetup: require.resolve("./e2e/global-setup"),
  // Serial, not fullyParallel: several concurrent headless Chromium
  // instances plus a Turbopack dev server easily starve each other for CPU
  // in a constrained WSL2 sandbox, which reads as flaky "element not found"
  // timeouts rather than a real app bug (confirmed via failure screenshots
  // showing the correct, fully-rendered state after the timeout fired).
  fullyParallel: false,
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"], ["html", { open: "never", outputFolder: "e2e/report" }]],
  timeout: 60_000,
  expect: { timeout: 10_000 },
  use: {
    baseURL: process.env.E2E_BASE_URL || "http://localhost:3000",
    // AppShell's right context panel is `hidden lg:block` (lg = 1024px) and
    // duplicates some of the main content's actions for convenience at
    // desktop widths - below 1024px it's cleanly absent from the a11y tree,
    // avoiding ambiguous double-matches on role queries.
    viewport: { width: 900, height: 900 },
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
    video: "retain-on-failure",
  },
  projects: [
    {
      // `devices["Desktop Chrome"]` carries its own 1280x720 viewport, which
      // would otherwise win over the top-level `use.viewport` above since
      // project-level `use` merges over (not under) it - re-asserted here.
      name: "unauthenticated",
      testMatch: /unauthenticated\.spec\.ts/,
      use: { ...devices["Desktop Chrome"], viewport: { width: 900, height: 900 } },
    },
    {
      name: "authenticated",
      testIgnore: /unauthenticated\.spec\.ts/,
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 900, height: 900 },
        storageState: "e2e/.auth/state.json",
      },
    },
  ],
});