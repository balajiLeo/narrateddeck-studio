/**
 * End-to-end UI tests. Require:
 *  - built frontend (npm run build) served by the backend
 *  - NDS_E2E_DECK env var pointing at a .pptx fixture
 */
import { expect, test } from "@playwright/test";

const DECK = process.env.NDS_E2E_DECK ?? "";

test.describe("NarratedDeck Studio workflow", () => {
  test.skip(!DECK, "NDS_E2E_DECK not set");

  test("first launch shows import step and system check", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Add a presentation" })).toBeVisible();
    await page.getByRole("button", { name: "System Check" }).click();
    await expect(page.getByText("Voice engines")).toBeVisible();
  });

  test("import → voice → generate → export", async ({ page }) => {
    await page.goto("/");
    await page.getByLabel("Presentation file path").fill(DECK);
    await page.getByRole("button", { name: "Import" }).click();

    // step 2: voice
    await expect(page.getByRole("heading", { name: "Choose a voice" })).toBeVisible();
    await page.getByRole("button", { name: "Use this voice" }).first().click();

    // step 3: review, edit script, generate one slide
    await expect(page.getByLabel("Narration script")).toBeVisible();
    await page.getByLabel("Narration script").fill("Edited narration for end to end test.");
    await page.getByRole("button", { name: "Save script" }).click();
    await page.getByRole("button", { name: "Generate this slide" }).click();
    await expect(page.locator(".badge.generated, .badge.needs_review").first())
      .toBeVisible({ timeout: 60_000 });

    // full deck + progress controls
    await page.getByRole("button", { name: "Generate all slides" }).click();
    await expect(page.getByRole("progressbar")).toBeVisible();
    await expect(page.getByRole("button", { name: "Continue to export" }))
      .toBeVisible({ timeout: 120_000 });
    await page.getByRole("button", { name: "Continue to export" }).click();

    // step 4: export
    await page.getByLabel("Destination folder").fill(process.env.NDS_E2E_OUT ?? "/tmp");
    await page.getByRole("button", { name: "Export", exact: true }).click();
    await expect(page.getByText("Export complete.")).toBeVisible({ timeout: 60_000 });
  });

  test("delete project", async ({ page }) => {
    await page.goto("/");
    const del = page.getByRole("button", { name: /Delete project/ }).first();
    if (await del.isVisible()) {
      await del.click();
      await expect(del).toHaveCount(0);
    }
  });
});
