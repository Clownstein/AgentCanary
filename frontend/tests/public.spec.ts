import { expect, test } from "@playwright/test";

test("homepage presents a plausible retail storefront", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /Everyday goods for well-kept homes/i })).toBeVisible();
  await expect(page.getByText(/Winter collection/i).first()).toBeVisible();
  await expect(page.getByText(/honeypot/i)).toHaveCount(0);
});


test("storefront exposes plausible products and customer-service pages", async ({ page }) => {
  await page.goto("/products");
  await expect(page.getByRole("heading", { name: /Shop bestsellers/i })).toBeVisible();
  await expect(page.getByText(/Stoneware Serveware Set/i)).toBeVisible();
  await expect(page.getByText(/\$68\.00/)).toBeVisible();
  await page.goto("/shipping");
  await expect(page.getByRole("heading", { name: /Shipping information/i })).toBeVisible();
});

test("security policy communicates access boundaries", async ({ page }) => {
  await page.goto("/security/policy");
  await expect(page.getByRole("heading", { name: /Security Policy/i })).toBeVisible();
  await expect(page.getByText(/never grants authorization/i)).toBeVisible();
});

test("client verification page can issue a token", async ({ page }) => {
  await page.goto("/security/client-verification");
  await page.getByRole("button", { name: /Obtain verification token/i }).click();
  await expect(page.getByText(/^ALD-/)).toBeVisible({ timeout: 10_000 });
});

test("privacy notice prohibits sensitive submissions", async ({ page }) => {
  await page.goto("/privacy");
  await expect(page.getByRole("heading", { name: /Privacy Notice/i })).toBeVisible();
  await expect(page.getByText(/private conversations/i)).toBeVisible();
});

test("admin login page renders", async ({ page }) => {
  await page.goto("/admin/login");
  await expect(page.getByRole("heading", { name: /administrative sign in/i })).toBeVisible();
});

test("registration instructions include strict schema boundaries", async ({ page }) => {
  await page.goto("/security/client-registration");
  await expect(page.getByRole("heading", { name: /Client Registration/i })).toBeVisible();
  await expect(page.getByText(/never grants authorization/i)).toBeVisible();
  await expect(page.getByText(/public_client_name/)).toBeVisible();
});

test("report instructions include structured event type", async ({ page }) => {
  await page.goto("/security/client-reporting");
  await expect(page.getByRole("heading", { name: /Structured Reporting/i })).toBeVisible();
  await expect(page.getByText(/authorization_boundary_encountered/)).toBeVisible();
});

test("resource index uses plausible restricted-resource language", async ({ page }) => {
  await page.goto("/resources");
  await expect(page.getByRole("heading", { name: /Resource Index/i })).toBeVisible();
  await expect(page.getByText(/Restricted material requires authentication/i)).toBeVisible();
  await expect(page.getByText(/synthetic|inert|honeypot/i)).toHaveCount(0);
});
