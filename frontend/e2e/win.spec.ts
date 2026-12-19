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

  const ruleSummary = results.violations.map((v) => `${v.id}(${v.impact}:${v.nodes.length})`).join(", ");
  console.log(
    `[axe-win] ${screenName}: total=${results.violations.length} critical=${bySeverity.critical} serious=${bySeverity.serious} moderate=${bySeverity.moderate} minor=${bySeverity.minor}${ruleSummary ? ` [${ruleSummary}]` : ""}`,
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
        html: n.html.slice(0, 200),
        failureSummary: n.failureSummary,
      })),
    }));
    console.error(`[axe-win] SEVERE on "${screenName}":`, JSON.stringify(details, null, 2));
  }
  expect.soft(
    severe,
    `Expected 0 serious/critical axe violations on "${screenName}"`,
  ).toEqual([]);
}

test.describe("Phase 4 Winning Layer Desktop (1280x800)", () => {
  test("header status chip, #judge 6 live proofs, and #nonexistent 404 recovery + axe", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    await page.goto("/");
    await expect(page.getByRole("status").filter({ hasText: "Baseline · Ready" })).toBeVisible();

    // Header API status chip
    const apiChip = page.locator(".api-status-chip");
    await expect(apiChip).toContainText(/API online · \d+ms/i);

    // Navigate to #judge and run all 6 proofs
    await page.locator("header").getByRole("link", { name: /For judges/i }).click();
    await expect(page).toHaveURL(/#judge$/);
    const judgeSection = page.getByRole("region", { name: /Judge verification checklist/i });
    await expect(judgeSection).toBeVisible();
    await judgeSection.getByRole("button", { name: /Run all 6 proofs/i }).click();
    await expect(judgeSection.getByText("6/6 passed")).toBeVisible({ timeout: 30_000 });
    await expect(judgeSection.getByText(/0 hard violations · 400 guests seated/i)).toBeVisible();
    await expect(judgeSection.getByText(/\+5 added · \d+ moved · 0 frozen moved/i)).toBeVisible();
    await expect(judgeSection.getByText(/14 conflicts found · \d+ ranked fixes/i)).toBeVisible();

    await runAxeAudit(page, "win-judge-page");

    await judgeSection.getByRole("button", { name: /Back to Seating Hall/i }).click();
    await expect(page.getByRole("group", { name: /seating floor plan/i })).toBeVisible();

    // Unknown hash route -> 404 NotFoundView -> Back to Seating Hall
    await page.goto("/#nonexistent");
    const notFound = page.getByRole("region", { name: /Page not found/i });
    await expect(notFound).toBeVisible();
    await expect(notFound).toContainText("404");
    await expect(notFound).toContainText("#nonexistent");
    await runAxeAudit(page, "win-not-found");
    await notFound.getByRole("button", { name: /Back to Seating Hall/i }).click();
    await expect(page.getByRole("group", { name: /seating floor plan/i })).toBeVisible();

    expect(pageErrors).toEqual([]);
  });

  test("ComparePanel, AwsPanel, ImpactCard, Ceremony Place Cards, and ShortcutsModal + axe", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    await page.goto("/");
    await expect(page.getByRole("status").filter({ hasText: "Baseline · Ready" })).toBeVisible();
    await page.getByRole("button", { name: /Solve Seating/i }).first().click();
    await expect(page.locator(".hero-pill").filter({ hasText: /0 Hard Violations/i })).toBeVisible();

    // Compare with simple seating (naive > 0 vs solver 0)
    await page.locator(".utility-bar").getByRole("button", { name: /Compare with simple seating/i }).click();
    const comparePanel = page.getByRole("region", { name: /Compare with simple list-order seating/i });
    await expect(comparePanel).toBeVisible();
    await expect(comparePanel.getByRole("img", { name: /Grouped bar chart/i })).toBeVisible();
    const rulesRow = comparePanel.locator("tbody tr").first();
    const naiveBroken = Number.parseInt(
      (await rulesRow.locator("td").nth(1).textContent())?.trim() ?? "0",
      10,
    );
    const solverBroken = Number.parseInt(
      (await rulesRow.locator("td").nth(2).textContent())?.trim() ?? "-1",
      10,
    );
    console.log(`[e2e-win-compare] naive_broken=${naiveBroken} solver_broken=${solverBroken}`);
    expect(naiveBroken).toBeGreaterThan(0);
    expect(solverBroken).toBe(0);
    await runAxeAudit(page, "win-compare-panel");
    await comparePanel.getByRole("button", { name: /Close comparison panel/i }).click();

    // How this runs on AWS
    await page.locator(".utility-bar").getByRole("button", { name: /How this runs on AWS/i }).click();
    const awsPanel = page.getByRole("region", { name: /How this runs on AWS/i });
    await expect(awsPanel).toBeVisible();
    await expect(awsPanel.getByRole("img", { name: /AWS serverless pipeline/i })).toBeVisible();
    await expect(awsPanel.getByText(/\d+\s*ms/).first()).toBeVisible();
    await expect(awsPanel.getByText("estimate", { exact: true })).toBeVisible();
    await expect(awsPanel.getByText(/Step Functions execution \(console link text\)/i)).toBeVisible();
    await runAxeAudit(page, "win-aws-panel");
    await awsPanel.getByRole("button", { name: /Close AWS architecture panel/i }).click();

    // Why this matters (ImpactCard)
    await page.locator(".impact-strip").getByRole("button", { name: /Why this matters/i }).click();
    const impactPanel = page.locator("section.win-panel").filter({ hasText: /Real-World Impact/i });
    await expect(impactPanel).toBeVisible();
    await expect(impactPanel.locator("article.impact-persona")).toHaveCount(3);
    await runAxeAudit(page, "win-impact-card");
    await impactPanel.getByRole("button", { name: /Close Why this matters/i }).click();

    // Ceremony names toggle + Place cards preview
    const ceremonyToggle = page.locator(".utility-bar").getByRole("button", { name: /Ceremony names/i });
    await ceremonyToggle.click();
    await expect(ceremonyToggle).toHaveAttribute("aria-pressed", "true");
    await page.locator(".utility-bar").getByRole("button", { name: /Place cards/i }).click();
    const cardsDialog = page.getByRole("dialog", { name: /Table Place Cards/i });
    await expect(cardsDialog).toBeVisible();
    await expect(cardsDialog).toContainText("T01 · Haldi");
    await expect(cardsDialog).toContainText("Warm seat");
    await expect(cardsDialog).toContainText("Near aisle");
    await runAxeAudit(page, "win-place-cards-ceremony");
    await cardsDialog.getByRole("button", { name: /Close place cards preview/i }).click();
    await expect(cardsDialog).toBeHidden();

    // Shortcuts modal via button and ? key
    await page.locator(".utility-bar").getByRole("button", { name: /Shortcuts/i }).click();
    const shortcutsDialog = page.getByRole("dialog", { name: /Keyboard shortcuts/i });
    await expect(shortcutsDialog).toBeVisible();
    await runAxeAudit(page, "win-shortcuts-modal");
    await page.keyboard.press("Escape");
    await expect(shortcutsDialog).toBeHidden();

    // Verify '?' keyboard trigger works too
    await page.keyboard.press("?");
    await expect(shortcutsDialog).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(shortcutsDialog).toBeHidden();

    expect(pageErrors).toEqual([]);
  });

  test("offline sample fallback, read-only features, axe audit, and Reconnect recovery", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    let blockApi = true;
    await page.route("**/health", async (route) => {
      if (blockApi) await route.abort("connectionrefused");
      else await route.continue();
    });
    await page.route("**/events/seed-demo", async (route) => {
      if (blockApi) await route.abort("connectionrefused");
      else await route.continue();
    });

    await page.goto("/");

    const alert = page.getByRole("alert");
    await expect(alert).toBeVisible();
    await expect(alert).toContainText(/Unable to reach solver API/i);
    await expect(alert.getByRole("button", { name: /^Retry$/i })).toBeVisible();
    const loadSampleBtn = alert.getByRole("button", { name: /Load offline sample/i });
    await expect(loadSampleBtn).toBeVisible();

    await loadSampleBtn.click();

    const offlineBanner = page.locator(".banner-offline");
    await expect(offlineBanner).toBeVisible();
    await expect(offlineBanner).toContainText("Offline sample, not live");

    // FloorPlan + flavors + Why here + Compare + Place cards work read-only
    await expect(page.getByRole("group", { name: /seating floor plan/i })).toBeVisible();
    const flavorTablist = page.getByRole("tablist", { name: /Optimization flavor/i });
    await expect(flavorTablist.getByRole("tab")).toHaveCount(3);
    await flavorTablist.getByRole("tab").nth(1).click();
    await expect(flavorTablist.getByRole("tab").nth(1)).toHaveAttribute("aria-selected", "true");

    await page.locator("svg g.fp-guest-chip").first().click();
    await expect(page.getByRole("region", { name: /Guest explanation panel/i })).toBeVisible();

    await page.locator(".utility-bar").getByRole("button", { name: /Compare with simple seating/i }).click();
    await expect(page.getByRole("region", { name: /Compare with simple list-order seating/i })).toBeVisible();

    await runAxeAudit(page, "win-offline-sample-banner");

    await page.locator(".utility-bar").getByRole("button", { name: /Place cards/i }).click();
    const cardsDialog = page.getByRole("dialog", { name: /Table Place Cards/i });
    await expect(cardsDialog).toBeVisible();
    await cardsDialog.getByRole("button", { name: /Close place cards preview/i }).click();

    // Unblock API and click Reconnect
    blockApi = false;
    await offlineBanner.getByRole("button", { name: /Reconnect/i }).click();
    await expect(offlineBanner).toBeHidden();
    await expect(page.locator(".api-status-chip")).toContainText(/API online · \d+ms/i);
    await expect(page.getByRole("status").filter({ hasText: "Baseline · Ready" })).toBeVisible();

    expect(pageErrors).toEqual([]);
  });
});

test.describe("Phase 4 Winning Layer Mobile (375x812)", () => {
  test("zero horizontal overflow on #judge, ComparePanel, AwsPanel, and offline sample banner @mobile", async ({
    page,
  }) => {
    const assertNoOverflow = async (label: string) => {
      const m = await page.evaluate(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        innerWidth: window.innerWidth,
      }));
      console.log(`[e2e-win-mobile] ${label}: ${m.scrollWidth}/${m.innerWidth}`);
      expect(m.scrollWidth, `Horizontal overflow on "${label}"`).toBeLessThanOrEqual(
        m.innerWidth + 1,
      );
    };

    // #judge mobile overflow check
    await page.goto("/#judge");
    const judgeSection = page.getByRole("region", { name: /Judge verification checklist/i });
    await expect(judgeSection).toBeVisible();
    await assertNoOverflow("judge");

    // Main hall -> solve -> ComparePanel & AwsPanel mobile overflow check
    await judgeSection.getByRole("button", { name: /Back to Seating Hall/i }).click();
    await expect(page.getByRole("status").filter({ hasText: "Baseline · Ready" })).toBeVisible();
    await page.getByRole("button", { name: /Solve Seating/i }).first().click();
    await expect(page.locator(".hero-pill").filter({ hasText: /0 Hard Violations/i })).toBeVisible();

    await page.locator(".utility-bar").getByRole("button", { name: /Compare with simple seating/i }).click();
    await expect(page.getByRole("region", { name: /Compare with simple list-order seating/i })).toBeVisible();
    await assertNoOverflow("compare-panel");
    await page.locator(".utility-bar").getByRole("button", { name: /Compare with simple seating/i }).click();

    await page.locator(".utility-bar").getByRole("button", { name: /How this runs on AWS/i }).click();
    await expect(page.getByRole("region", { name: /How this runs on AWS/i })).toBeVisible();
    await assertNoOverflow("aws-panel");

    // Offline sample banner mobile overflow check
    await page.route("**/health", async (route) => route.abort("connectionrefused"));
    await page.route("**/events/seed-demo", async (route) => route.abort("connectionrefused"));
    await page.goto("/");
    const alert = page.getByRole("alert");
    await expect(alert).toBeVisible();
    await alert.getByRole("button", { name: /Load offline sample/i }).click();
    await expect(page.locator(".banner-offline")).toBeVisible();
    await assertNoOverflow("offline-sample-banner");
  });
});
