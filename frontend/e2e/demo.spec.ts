import { expect, test, type Page } from "@playwright/test";
import path from "node:path";
import { DEMO_PASSWORD } from "../playwright.config";

const shots = path.resolve(import.meta.dirname, "../../docs/screenshots");

async function login(page: Page, role: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(`${role}@demo.local`);
  await page.getByLabel("Password").fill(DEMO_PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
}

test.describe.configure({ mode: "serial" });

test("import → view → QA → review → report", async ({ page }) => {
  await login(page, "admin");
  // Seeded demo: one synthetic dataset already QA'd (17 findings).
  await expect(page.getByText("Findings (latest run)")).toBeVisible();
  await expect(page.locator(".stat", { hasText: "Findings (latest run)" })).toContainText("17");
  await page.screenshot({ path: `${shots}/01-dashboard.png`, fullPage: true });

  // Import the sample CSV as a new dataset
  await page.getByRole("link", { name: "Datasets" }).click();
  await page.getByLabel("Dataset name").fill("synthetic-urban-csv");
  await page.getByLabel("File (.json or .csv)").setInputFiles(path.resolve(import.meta.dirname, "../../sample_data/synthetic-urban-001.csv"));
  await page.getByRole("button", { name: "Import" }).click();
  await expect(page.getByText("Import succeeded")).toBeVisible();
  await expect(page.locator(".kv").getByText("473")).toBeVisible();
  await page.screenshot({ path: `${shots}/02-import-summary.png`, fullPage: true });

  // Run QA on the new dataset → lands on findings
  const row = page.getByRole("row", { name: /synthetic-urban-csv/ });
  await row.getByRole("button", { name: "Run QA" }).click();
  await expect(page.getByRole("heading", { name: "Findings", exact: true })).toBeVisible();
  await expect(page.getByText(/^Page 1 of 1 · 17 findings$/)).toBeVisible();

  // Triage a finding
  await page.getByRole("button", { name: "QA-009" }).first().click();
  const panel = page.getByRole("complementary", { name: "Finding detail" });
  await expect(panel.getByText("Heuristic review warning")).toBeVisible();
  await panel.getByRole("button", { name: "Mark in review" }).click();
  await expect(panel.getByText("new → in_review")).toBeVisible();
  await panel.getByRole("button", { name: "Mark accepted" }).click();
  await panel.getByLabel("Add comment").fill("Confirmed: box jumped ~9 m between frames. Sent back for re-annotation.");
  await panel.getByRole("button", { name: "Comment" }).click();
  await expect(panel.getByText("Sent back for re-annotation")).toBeVisible();
  await page.screenshot({ path: `${shots}/03-findings-review.png`, fullPage: true });

  // Filter + export uses the same filters
  await page.getByLabel("Severity").selectOption("error");
  await expect(page.getByText(/^Page 1 of 1 · 6 findings$/)).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export CSV" }).click();
  const file = await download;
  const csv = await (await file.createReadStream()).toArray();
  const text = Buffer.concat(csv).toString("utf8");
  expect(text).toContain("# rule_set_version");
  expect(text.split("\n").filter((l) => /^\d+,QA-/.test(l))).toHaveLength(6);

  // Viewer from a finding
  await page.getByRole("link", { name: "3D Viewer" }).click();
  await expect(page.locator("canvas")).toBeVisible({ timeout: 20_000 }); // lazy three.js chunk
  await expect(page.getByText("generated")).toBeVisible();
  await page.getByRole("button", { name: "Top" }).click();
  await page.screenshot({ path: `${shots}/04-viewer.png` });

  // Audit trail records the review
  await page.getByRole("link", { name: "Audit log" }).click();
  await page.getByLabel("Action").selectOption("finding.status_changed");
  await expect(page.getByRole("cell", { name: "finding.status_changed" }).first()).toBeVisible();
  await page.screenshot({ path: `${shots}/05-audit-log.png`, fullPage: true });
});

test("viewer jumps to a flagged object from a finding", async ({ page }) => {
  await login(page, "reviewer");
  await page.goto("/findings?run_id=1&rule_id=QA-012");
  await page.getByRole("button", { name: "QA-012" }).first().click();
  await page.getByRole("link", { name: "open in 3D" }).click();
  await expect(page.getByRole("heading", { name: "car-03-ghost" })).toBeVisible();
  await expect(page.getByText("BEV IoU 0.79")).toBeVisible();
  await page.screenshot({ path: `${shots}/06-viewer-flagged-object.png` });
});

test("AI triage suggestion is applied only after the reviewer accepts", async ({ page }) => {
  await login(page, "reviewer");
  await page.goto("/findings?run_id=1&rule_id=QA-002");
  await page.getByRole("button", { name: "QA-002" }).first().click();
  const panel = page.getByRole("complementary", { name: "Finding detail" });
  const card = panel.getByRole("region", { name: "AI suggestion" });
  await card.getByRole("button", { name: "Get AI suggestion" }).click();
  await expect(card.getByText("verify before accepting")).toBeVisible();
  await expect(card.getByText(/height=0/)).toBeVisible();
  await expect(panel.locator("h2").getByText("new")).toBeVisible(); // nothing applied yet
  await page.screenshot({ path: `${shots}/08-ai-suggestion.png`, fullPage: true });
  await card.getByRole("button", { name: "Accept suggestion" }).click();
  await expect(card.getByText("Reviewer decision: accepted")).toBeVisible();
  await expect(panel.locator("h2").getByText("accepted")).toBeVisible();
  await expect(panel.getByText(/AI suggestion #\d+ accepted by reviewer/).first()).toBeVisible();
});

test("viewer role is read-only", async ({ page }) => {
  await login(page, "viewer");
  await page.goto("/findings?run_id=1");
  await page.getByRole("button", { name: /^QA-/ }).first().click();
  await expect(page.getByRole("button", { name: "Mark in review" })).toHaveCount(0);
  await page.goto("/datasets");
  await expect(page.getByRole("button", { name: "Import" })).toHaveCount(0);
});

test("mobile layout @mobile", async ({ page }) => {
  await login(page, "reviewer");
  const menu = page.getByRole("button", { name: "Menu" });
  await expect(menu).toBeVisible();
  await menu.click();
  await page.getByRole("link", { name: "Findings", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Findings", exact: true })).toBeVisible();
  await page.screenshot({ path: `${shots}/07-mobile-findings.png`, fullPage: true });
});
