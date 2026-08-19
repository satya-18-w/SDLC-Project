import { expect, test } from "@playwright/test";

const API = "http://localhost:8000";

/**
 * Drives the real composer UI against the real backend (real LLM calls,
 * `MOCK_LLM=false` per this project's .env) for the first two steps, then
 * switches to API-driven review + a browser reload to prove the frontend
 * actually re-renders real backend state rather than caching stale UI - the
 * "frontend/backend sync" property, not just "the button click worked."
 *
 * Serial: each test depends on the task created by the one before it.
 */
test.describe.serial("Full workflow — real UI driving the real backend", () => {
  let taskId = "";

  test.afterAll(async ({ request }) => {
    if (taskId) await request.delete(`${API}/api/v1/workflow/${encodeURIComponent(taskId)}`);
  });

  test("starting a project via the composer reaches the real backend", async ({ page }) => {
    await page.goto("/new");
    await page
      .getByLabel("Describe your software project")
      .fill("I want to build a Playwright E2E Test Project. Verifies frontend and backend stay in sync.");
    await page.getByRole("button", { name: "Start planning" }).click();

    await page.waitForURL(/\/project\//, { timeout: 20_000 });
    taskId = decodeURIComponent(page.url().split("/project/")[1]);
    expect(taskId).toMatch(/^e2e-playwright-user:sdlc-/);

    // First interrupt gate: get_user_requirements, rendered via ReviewCard.
    // `.first()`: a second, non-visible match exists in the DOM (confirmed
    // via failure screenshots that only one is ever actually rendered/
    // visible at this viewport) - a testing nuisance, not a user-facing bug.
    await expect(page.getByRole("button", { name: "Approve requirements" }).first()).toBeVisible({
      timeout: 15_000,
    });
  });

  test("approving requirements via the real UI advances real backend state (real LLM call)", async ({
    page,
  }) => {
    test.setTimeout(120_000); // real Groq completion for generate_user_stories, not mocked
    await page.goto(`/project/${taskId}`);
    await page.getByRole("button", { name: "Approve requirements" }).first().click();

    // generate_user_stories runs for real against the configured LLM provider,
    // then the graph interrupts at review_user_stories.
    // `exact`: the card's own summary line ("The user stories generated has
    // been produced...") also contains this text, and getByText's default
    // substring match is case-insensitive, so a loose match is ambiguous.
    // `.first()`: same duplicate-DOM pattern as "Approve requirements" above
    // (AppShell's desktop-only `hidden lg:block` context panel re-renders
    // gate/timeline text) - it isn't limited to the currently-awaiting card,
    // so apply this defensively to every gate-title text match in this file.
    await expect(page.getByText("User Stories Generated", { exact: true }).first()).toBeVisible({
      timeout: 90_000,
    });
  });

  test("an API-driven review decision is reflected after a browser reload", async ({ page, request }) => {
    test.setTimeout(120_000); // real Groq completion for create_design_documents, not mocked
    // Confirms the frontend isn't caching/inventing state client-side: approve
    // via a direct backend call (bypassing the UI entirely), then prove a
    // fresh page load reflects that real, server-side state change.
    const before = await request.get(`${API}/api/v1/workflow/${encodeURIComponent(taskId)}`);
    expect(before.ok()).toBeTruthy();
    expect((await before.json()).state.next_node).toBe("review_user_stories");

    const review = await request.post(`${API}/api/v1/workflow/${encodeURIComponent(taskId)}/review`, {
      data: { review_type: "review_user_stories", status: "approved" },
    });
    expect(review.ok()).toBeTruthy();

    await page.goto(`/project/${taskId}`);
    // `.first()`: see the comment on the previous test - the duplicate-DOM
    // pattern applies here too.
    await expect(page.getByText("Design Documents Generated", { exact: true }).first()).toBeVisible({
      timeout: 90_000,
    });

    // The now-resolved user-stories gate should show up in the review history.
    await expect(page.getByText("User Stories Generated", { exact: true }).first()).toBeVisible();
    await expect(page.getByText("Approved").first()).toBeVisible();
  });

  test("deleting the project via the UI removes it from the real backend", async ({ page, request }) => {
    // /dashboard is never client-navigated to earlier in this suite (only
    // `globalSetup`'s plain `fetch()` warms it, which doesn't prime Turbopack
    // dev's client-side RSC navigation the way visiting it in-browser does),
    // so the router.push below can hit a slow first compile - give it the
    // same headroom as this file's real-LLM-call gates rather than the
    // default 15s.
    test.setTimeout(60_000);
    await page.goto(`/project/${taskId}`);
    // `.first()`: see the comment on "starting a project..." above - the
    // duplicate-DOM pattern applies to this toolbar button too.
    await page.getByRole("button", { name: "More actions" }).first().click();
    page.once("dialog", (d) => d.accept());
    await page.getByRole("menuitem", { name: "Delete project" }).click();

    await page.waitForURL(/\/dashboard/, { timeout: 45_000 });

    const after = await request.get(`${API}/api/v1/workflow/${encodeURIComponent(taskId)}`);
    expect(after.status()).toBe(404);
    taskId = ""; // already gone - afterAll shouldn't try again
  });
});