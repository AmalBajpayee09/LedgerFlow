import path from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test } from "@playwright/test";

const sample = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../data/samples/payments.csv");

test("analyst imports, reconciles, investigates, and reports", async ({ page }) => {
  test.setTimeout(120000);
  await page.goto("/login");
  await expect(page.getByLabel("Email")).toHaveValue("analyst@ledgerflow.demo");
  await expect(page.getByLabel("Password")).toHaveValue("DemoAnalyst#2026");
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("heading", { name: "Executive overview" })).toBeVisible();

  await page.getByRole("link", { name: "Work queue" }).click();
  await expect(page.getByRole("heading", { name: "Exception work queue" })).toBeVisible();
  const firstCase = page.getByRole("row").filter({ has: page.getByRole("button", { name: "Claim", exact: true }) }).first();
  await firstCase.getByRole("button", { name: "Claim", exact: true }).click();
  await page.getByLabel("Assignment").selectOption("mine");
  await expect(page.getByRole("button", { name: "Release", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Release", exact: true }).click();
  await expect(page.getByText("No active cases match these filters.")).toBeVisible();

  await page.getByRole("link", { name: "Ingestion" }).click();
  await page.getByLabel("File", { exact: true }).setInputFiles(sample);
  await page.getByRole("button", { name: "Validate" }).click();
  await expect(page.getByText("Accepted 1, rejected 2")).toBeVisible();

  await page.getByRole("link", { name: "Reconciliation" }).click();
  await page.getByRole("button", { name: "Run reconciliation" }).click();
  await expect(page.getByText("succeeded").first()).toBeVisible();

  await page.getByRole("link", { name: "Revenue assurance" }).click();
  await page.getByRole("row", { name: /unexplained_shortfall/ }).click();
  await expect(page.getByText(/unexplained 80/)).toBeVisible();
  await page.getByPlaceholder("Investigation note").fill("Playwright checked the £80 bridge.");
  await page.getByRole("button", { name: "Add note" }).click();
  await expect(page.getByText("Playwright checked the £80 bridge.")).toBeVisible();

  await page.getByRole("link", { name: "Reporting" }).click();
  await page.getByRole("button", { name: "Generate" }).click();
  await expect(page.getByText("succeeded").first()).toBeVisible();
  await expect(page.getByText(/1579\.00|1,579/).first()).toBeVisible();
});
