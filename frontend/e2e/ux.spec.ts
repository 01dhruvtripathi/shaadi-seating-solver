import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

async function runAxeAudit(page: Page, screenName: string): Promise<void> {
  const results = await new AxeBuilder({ page }).analyze();
  const bySeverity = {
    critical: 0,
    serious: 0,
    moderate: 0,
    minor: 0,
  };
  for (const v of results.violations) {
    if (v.impact === "critical") bySeverity.critical += 1;
    else if (v.impact === "serious") bySeverity.serious += 1;
    else if (v.impact === "moderate") bySeverity.moderate += 1;
    else if (v.impact === "minor") bySeverity.minor += 1;
  }

  console.log(
    `[axe-ux] ${screenName}: total=${results.violations.length} critical=${bySeverity.critical} serious=${bySeverity.serious} moderate=${bySeverity.moderate} minor=${bySeverity.minor}`,
  );

  const severe = results.violations.filter(
    (v) => v.impact === "serious" || v.impact === "critical",
  );
  if (severe.length > 0) {
    const details = severe.map((v) => ({
      id: v.id,
      impact: v.impact,
      help: v.help,
      nodes: v.nodes.map((n) => ({
        target: n.target,
        html: n.html.slice(0, 180),
        failureSummary: n.failureSummary,
      })),
    }));
    console.error(`[axe-ux] SEVERE on "${screenName}":`, JSON.stringify(details, null, 2));
  }
  expect.soft(
    severe,
    `Expected 0 serious/critical axe violations on "${screenName}"`,
  ).toEqual([]);
}

test.describe("Phase 3 UX Flows Desktop (1280x800)", () => {
  test("U1-U2-U4-U7-U8: welcome ribbon, demo solve, summary, search Why here, click-to-move + undo/redo, lock + re-solve, Hindi toggle, tour, story, confirm + axe", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    await page.goto("/");
    await expect(page.getByRole("status").filter({ hasText: "Baseline · Ready" })).toBeVisible();
    const welcomeRibbon = page.locator(".welcome-ribbon");
    await expect(welcomeRibbon).toBeVisible();
    await expect(page.locator(".aws-header-chip")).toContainText(/Amplify/i);

    // Axe (1): welcome ribbon state
    await runAxeAudit(page, "ux-welcome-ribbon");

    // Task 1: Try the demo wedding
    await welcomeRibbon.getByRole("button", { name: /Try the demo wedding/i }).click();
    await expect(page.locator(".hero-pill").filter({ hasText: /0 Hard Violations/i })).toBeVisible();
    const summaryCard = page.getByRole("region", { name: /Seating plan summary/i });
    await expect(summaryCard).toBeVisible();
    await expect(summaryCard).toContainText(/400/);

    // Task 2: Search for elder / Chacha -> open Why here?
    const searchInput = page.locator("#guest-search-input");
    await searchInput.fill("Chacha");
    await page.locator(".search-match-btn").first().click();
    const whyPanel = page.getByRole("region", { name: /Guest explanation panel/i });
    await expect(whyPanel).toBeVisible();
    await expect(whyPanel.getByRole("heading", { name: /Why here\?/i })).toBeVisible();
    const selectedName = (await whyPanel.locator("h2").textContent())?.trim() ?? "";
    expect(selectedName.length).toBeGreaterThan(0);
    await page.getByRole("button", { name: /Clear guest search/i }).click();

    // Task 5: Click-to-move + Undo/Redo
    await page.getByRole("button", { name: /Move .+ to another table/i }).click();
    await expect(page.locator(".move-mode-bar")).toBeVisible();
    await page.locator("svg g.fp-table-group").nth(1).click();
    await expect(page.locator(".move-mode-bar")).toBeHidden();

    const undoBtn = page.locator(".utility-bar").getByRole("button", { name: /Undo/i });
    const redoBtn = page.locator(".utility-bar").getByRole("button", { name: /Redo/i });
    if (await undoBtn.isEnabled()) {
      await undoBtn.click();
      await expect(redoBtn).toBeEnabled();
      await redoBtn.click();
    }

    // Task 6: Lock guest + Re-solve around locked guests
    const freezeBtn = whyPanel.getByRole("button", { name: /Freeze \/ Printed Card/i });
    await freezeBtn.click();
    await expect(whyPanel.getByRole("button", { name: /Printed Card Frozen/i })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await page.locator(".utility-bar").getByRole("button", { name: /Re-solve around locked guests/i }).click();
    await expect(page.locator(".hero-pill").filter({ hasText: /0 Hard Violations/i })).toBeVisible();

    // Task 7: Toggle EN -> Hindi (guest names stay untouched!)
    await page.locator(".lang-toggle").click();
    await expect(page.locator(".lang-toggle")).toContainText(/EN/i);
    await expect(page.locator(".brand-title")).toContainText(/शादी/);
    await runAxeAudit(page, "ux-hindi-mode");
    await page.locator(".lang-toggle").click();
    await expect(page.locator(".brand-title")).toContainText("Shaadi Seating Solver");

    // Task 8a: Copy summary & Share link
    await page.locator(".utility-bar").getByRole("button", { name: /Copy summary/i }).click();
    await page.locator(".utility-bar").getByRole("button", { name: /Copy link|Share link/i }).click();
    expect(page.url()).toContain("event=demo-baseline");

    // Task 8b: GuidedTour (5 steps)
    await page.locator(".utility-bar").getByRole("button", { name: /tour/i }).click();
    const tourCard = page.getByRole("dialog", { name: /tour|guide|Quick tour/i }).or(
      page.locator('[data-tour-card], [role="dialog"]'),
    ).first();
    await expect(tourCard).toBeVisible();
    await runAxeAudit(page, "ux-guided-tour");
    await page.getByRole("button", { name: /Skip/i }).click();

    // Task 8c: DemoStoryBar (Play, Pause, Next, Skip)
    await page.locator(".utility-bar").getByRole("button", { name: /Play demo story/i }).click();
    const storyBar = page.getByRole("region", { name: /Demo story/i });
    await expect(storyBar).toBeVisible();
    await runAxeAudit(page, "ux-demo-story-bar");
    await storyBar.getByRole("button", { name: /Pause/i }).click();
    await storyBar.getByRole("button", { name: /Skip/i }).click();

    // Task 8d: ConfirmDialog (Reset)
    await page.locator(".utility-bar").getByRole("button", { name: /^Reset$/i }).click();
    const confirmDialog = page.getByRole("alertdialog");
    await expect(confirmDialog).toBeVisible();
    await runAxeAudit(page, "ux-confirm-dialog");
    await confirmDialog.getByRole("button", { name: /Cancel/i }).click();

    expect(pageErrors).toEqual([]);
  });

  test("U1-U3: WelcomeScreen modal, SetupWizard, GuestImportModal (3 bad rows + 5 valid), GuestManagerModal (add + keep apart) + axe", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    await page.goto("/");
    await expect(page.getByRole("status").filter({ hasText: "Baseline · Ready" })).toBeVisible();

    // Full WelcomeScreen modal from emblem
    await page.getByRole("button", { name: /Open welcome screen/i }).click();
    const welcomeModal = page.getByRole("dialog");
    await expect(welcomeModal).toBeVisible();
    await runAxeAudit(page, "ux-welcome-screen-modal");
    await page.keyboard.press("Escape");

    // SetupWizard
    await page.locator(".welcome-ribbon").getByRole("button", { name: /Start with my guests/i }).click();
    const wizard = page.getByRole("dialog");
    await expect(wizard).toBeVisible();
    await runAxeAudit(page, "ux-setup-wizard");
    await page.keyboard.press("Escape");

    // Task 3: GuestImportModal with 3 bad rows -> import 5 valid rows
    await page.locator(".utility-bar").getByRole("button", { name: /Import CSV/i }).click();
    const importDialog = page.getByRole("dialog", { name: /Import Guests from CSV/i });
    await expect(importDialog).toBeVisible();
    await importDialog.getByRole("button", { name: /Try CSV with 3 bad rows/i }).click();
    await expect(importDialog.getByRole("alert")).toContainText(/3 rows skipped/i);
    await runAxeAudit(page, "ux-guest-import-modal");
    await importDialog.getByRole("button", { name: /Import 5 valid rows/i }).click();
    await expect(importDialog).toBeHidden();

    // Wait for custom event save toast/URL
    await expect(page.locator(".hero-pill")).toContainText(/Ready|Hard Violations/i);

    // Task 4: GuestManagerModal -> add guest + Keep apart rule
    await page.locator(".utility-bar").getByRole("button", { name: /Add guests/i }).click();
    const managerDialog = page.getByRole("dialog", { name: /Manage Guests & Rules/i });
    await expect(managerDialog).toBeVisible();
    await managerDialog.getByLabel(/Full name/i).fill("Kamla Nani");
    await managerDialog.getByRole("button", { name: /^Add guest$/i }).click();
    await managerDialog.getByLabel(/Search guests/i).fill("Kamla Nani");
    await expect(managerDialog).toContainText("Kamla Nani");

    await managerDialog.getByRole("tab", { name: /Keep apart/i }).click();
    await managerDialog.getByLabel(/Guest A/i).selectOption({ index: 1 });
    await managerDialog.getByLabel(/Guest B/i).selectOption({ index: 2 });
    await managerDialog.getByRole("button", { name: /^Keep apart$/i }).click();
    await expect(managerDialog).toContainText(/must sit at separate tables/i);
    await runAxeAudit(page, "ux-guest-manager-modal");
    await managerDialog.getByRole("button", { name: /Close guest manager/i }).click();

    expect(pageErrors).toEqual([]);
  });
});

test.describe("Phase 3 UX Mobile (375x812)", () => {
  test("zero horizontal overflow with welcome ribbon, summary, zoom controls, and bottom sheet @mobile", async ({
    page,
  }) => {
    await page.goto("/");
    await expect(page.getByRole("status").filter({ hasText: "Baseline · Ready" })).toBeVisible();
    await expect(page.locator(".welcome-ribbon")).toBeVisible();

    const pre = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
    }));
    console.log(`[e2e-ux-mobile] pre-solve ${pre.scrollWidth}/${pre.innerWidth}`);
    expect(pre.scrollWidth).toBeLessThanOrEqual(pre.innerWidth + 1);

    await page.locator(".welcome-ribbon").getByRole("button", { name: /Try the demo wedding/i }).click();
    await expect(page.locator(".hero-pill").filter({ hasText: /0 Hard Violations/i })).toBeVisible();
    await expect(page.getByRole("region", { name: /Seating plan summary/i })).toBeVisible();

    // Open mobile bottom sheet by clicking first guest chip
    await page.locator("svg g.fp-guest-chip").first().click();
    await expect(page.getByRole("region", { name: /Guest explanation panel/i })).toBeVisible();

    const post = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
    }));
    console.log(`[e2e-ux-mobile] post-solve+sheet ${post.scrollWidth}/${post.innerWidth}`);
    expect(post.scrollWidth).toBeLessThanOrEqual(post.innerWidth + 1);
  });
});
