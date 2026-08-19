import { expect, test, type Page } from "@playwright/test";

const API = "http://localhost:8000";

// `data-testid`s exist on these panels, but Turbopack dev's per-module chunk
// for these client components doesn't reliably attach them to the live DOM
// in this environment (the containing chunk loads - confirmed via response
// inspection - yet `document.querySelectorAll('[data-testid]')` comes back
// empty). Scoping by the panel's own card container + its known heading
// text is proven reliable against the real running app instead.
function panel(page: Page, headingText: string) {
  return page.locator("div.rounded-xl.border.bg-card").filter({ hasText: headingText }).first();
}

test.describe("Settings > Integrations — real backend sync", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/settings");
    await page.getByRole("tab", { name: "Integrations" }).click();
  });

  test("all four integration panels render and are live, not mocked", async ({ page }) => {
    await expect(panel(page, "GitHub")).toBeVisible();
    await expect(panel(page, "Observability")).toBeVisible();
    await expect(panel(page, "MCP Servers")).toBeVisible();
    await expect(panel(page, "Build and push generated projects")).toBeVisible(); // Docker

    // NEXT_PUBLIC_API_URL is set, so none of the panels should render their
    // "no backend configured" fallback badge.
    await expect(page.getByText("Mock mode")).toHaveCount(0);
  });

  test("Observability panel reflects real usage/audit data from the API", async ({ page, request }) => {
    const summary = await request.get(`${API}/api/v1/observability/summary`);
    expect(summary.ok()).toBeTruthy();
    const body = await summary.json();

    const obs = panel(page, "Observability");
    await expect(obs).toBeVisible();
    await expect(obs).toContainText(body.usage.call_count.toLocaleString());
  });

  test("MCP Servers catalog comes from the real registry (Slack/Postgres/Filesystem)", async ({
    page,
    request,
  }) => {
    const catalog = await request.get(`${API}/api/v1/integrations/mcp/catalog`);
    const entries: { display_name: string }[] = await catalog.json();
    expect(entries.map((e) => e.display_name).sort()).toEqual(["Filesystem", "Postgres", "Slack"]);

    await panel(page, "MCP Servers").getByRole("button", { name: "Connect" }).click();
    await page.getByRole("combobox").click(); // only one combobox in this dialog
    for (const name of ["Filesystem", "Postgres", "Slack"]) {
      await expect(page.getByRole("option", { name })).toBeVisible();
    }
    await page.keyboard.press("Escape");
  });

  test("connecting a Docker registry via the real API is reflected live after reload", async ({
    page,
    request,
  }) => {
    const connect = await request.post(`${API}/api/v1/integrations/docker/connect`, {
      data: { registry: "dockerhub", username: "e2e-playwright-bot", token: "e2e-fake-token" },
    });
    expect(connect.ok()).toBeTruthy();

    await page.reload();
    await page.getByRole("tab", { name: "Integrations" }).click();
    await expect(panel(page, "Docker Hub")).toContainText("e2e-playwright-bot");

    await request.delete(`${API}/api/v1/integrations/docker/dockerhub`);
  });
});