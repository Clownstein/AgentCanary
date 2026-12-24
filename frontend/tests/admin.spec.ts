import { expect, test, type Page } from "@playwright/test";

async function signIn(page: Page) {
  await page.goto("/admin/login");
  await page.locator('input[type="email"]').fill("admin@example.com");
  await page.locator('input[type="password"]').fill("change-this-password");
  await page.getByRole("button", { name: /^sign in$/i }).click();
  await expect(page.getByRole("heading", { name: /security operations overview/i })).toBeVisible({ timeout: 10_000 });
}

test.beforeEach(async ({ request }) => {
  // Ensure at least one public telemetry session exists even in a fresh CI database.
  const response = await request.get("/api/v1/challenge");
  expect(response.ok()).toBeTruthy();
});

test("admin can sign in and view dashboard metrics", async ({ page }) => {
  await signIn(page);
  await expect(page.getByText(/Total requests/i)).toBeVisible();
  await expect(page.getByText(/Research KPIs/i)).toBeVisible();
  await expect(page.getByText(/security txt discovery rate/i)).toBeVisible();
  await expect(page.getByText(/^Discovery analytics$/i)).toBeVisible();
  await expect(page.getByRole("button", { name: "hourly" })).toBeVisible();
  await expect(page.getByRole("button", { name: "monthly" })).toBeVisible();
});

test("session explorer and chronological session detail render", async ({ page }) => {
  await signIn(page);
  await page.getByRole("link", { name: "Sessions" }).click();
  await expect(page.getByRole("heading", { name: /agent session explorer/i })).toBeVisible();
  const firstSession = page.locator('tbody tr td a').first();
  await expect(firstSession).toBeVisible();
  await firstSession.click();
  await expect(page.getByText(/chronological events|events/i).first()).toBeVisible();
});

test("event stream can be filtered", async ({ page }) => {
  await signIn(page);
  await page.getByRole("link", { name: "Events" }).click();
  await expect(page.getByRole("heading", { name: /security event stream/i })).toBeVisible();
  await page.getByPlaceholder("Event type").fill("challenge_presented");
  await page.getByRole("button", { name: /filter/i }).click();
  await expect(page.getByText(/challenge_presented/).first()).toBeVisible();
});

test("experiment management lists seeded experiments", async ({ page }) => {
  await signIn(page);
  await page.getByRole("link", { name: "Experiments" }).click();
  await expect(page.getByRole("heading", { name: /experiment management/i })).toBeVisible();
  await expect(page.getByText("EXP-001")).toBeVisible();
  await expect(page.getByText("EXP-010")).toBeVisible();
  await expect(page.getByRole("button", { name: /export anonymized/i }).first()).toBeVisible();
  await page.getByRole("button", { name: /^Compare$/i }).first().click();
  await expect(page.getByText(/Completed challenges/i).first()).toBeVisible();
});

test("alert center renders evidence-oriented workflow", async ({ page }) => {
  await signIn(page);
  await page.getByRole("link", { name: "Alerts" }).click();
  await expect(page.getByRole("heading", { name: /alert center/i })).toBeVisible();
  await expect(page.getByText(/supporting evidence/i)).toBeVisible();
});

test("agent profile explorer renders", async ({ page }) => {
  await signIn(page);
  await page.getByRole("link", { name: "Agents" }).click();
  await expect(page.getByRole("heading", { name: /agent behavioral profiles/i })).toBeVisible();
});

test("settings page exposes emergency-stop control", async ({ page }) => {
  await signIn(page);
  await page.getByRole("link", { name: "Settings" }).click();
  await expect(page.getByRole("heading", { name: /research settings and emergency controls/i })).toBeVisible();
  await expect(page.getByRole("button", { name: /emergency stop/i })).toBeVisible();
});
