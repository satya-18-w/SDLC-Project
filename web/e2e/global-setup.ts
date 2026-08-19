import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

/**
 * Mints one real backend session (scripts/e2e_create_session.py) and writes
 * it as Playwright `storageState` so the "authenticated" project's tests
 * start every page load with a real, valid `sdlc_session` cookie - the same
 * shape the backend itself sets after a real Google OAuth login, just
 * without driving a consent screen headlessly.
 *
 * Requires the backend's Python environment. Set E2E_PYTHON to a venv
 * python with `requirements.txt` installed if `python3` on PATH isn't it.
 */
const REPO_ROOT = path.resolve(__dirname, "..", "..");
const AUTH_DIR = path.join(__dirname, ".auth");
const SESSION_COOKIE = "sdlc_session";
const E2E_SUB = "e2e-playwright-user";

/**
 * Next.js dev mode (Turbopack) compiles each route on its *first* request,
 * which can take several seconds - long enough to blow past a test's
 * `toBeVisible`/`waitForURL` timeout on a cold route even though the app
 * itself is fine. Hitting every route once here, before any test's timer
 * starts, means the suite measures real app behavior instead of dev-server
 * JIT-compile latency. Not needed against `next start` (a production build).
 */
const ROUTES_TO_WARM = ["/login", "/new", "/settings", "/dashboard", "/artifacts", "/sessions"];

async function warmRoutes(baseURL: string): Promise<void> {
  for (const route of ROUTES_TO_WARM) {
    try {
      await fetch(`${baseURL}${route}`);
    } catch {
      // best-effort - a route that fails to warm just falls back to the
      // per-test timeout, it doesn't fail setup
    }
  }
}

export default async function globalSetup(): Promise<void> {
  await warmRoutes(process.env.E2E_BASE_URL || "http://localhost:3000");

  const python = process.env.E2E_PYTHON || "python3";
  const sessionId = execFileSync(
    python,
    ["scripts/e2e_create_session.py", E2E_SUB, "e2e-playwright@test.local", "Playwright E2E"],
    { cwd: REPO_ROOT, encoding: "utf-8" },
  ).trim();

  if (!sessionId) {
    throw new Error("e2e_create_session.py produced no session id — check E2E_PYTHON / backend deps");
  }

  fs.mkdirSync(AUTH_DIR, { recursive: true });
  fs.writeFileSync(
    path.join(AUTH_DIR, "state.json"),
    JSON.stringify({
      cookies: [
        {
          name: SESSION_COOKIE,
          value: sessionId,
          domain: "localhost",
          path: "/",
          expires: -1,
          httpOnly: true,
          secure: false,
          sameSite: "Lax",
        },
      ],
      origins: [],
    }),
  );
}