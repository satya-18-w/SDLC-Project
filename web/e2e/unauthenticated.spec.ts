import { expect, test } from "@playwright/test";

// No storageState here (see playwright.config.ts's "unauthenticated"
// project) - these run as a genuinely signed-out browser.

test("visiting / with no session ends up at /login", async ({ page }) => {
  await page.goto("/");
  await page.waitForURL(/\/login/);
  await expect(page).toHaveURL(/\/login/);
});

test("visiting a protected workspace page with no session redirects to /login", async ({ page }) => {
  await page.goto("/settings");
  await page.waitForURL(/\/login/, { timeout: 10_000 });
});

test("/login renders the real Google OAuth entry point", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Continue with Google" })).toBeVisible();
});

test("protected API routes reject an unauthenticated request", async ({ request }) => {
  const res = await request.get("http://localhost:8000/api/v1/integrations/docker/status");
  expect(res.status()).toBe(401);
});