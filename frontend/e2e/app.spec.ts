import AxeBuilder from "@axe-core/playwright";
import { readFileSync } from "node:fs";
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
    `[axe] ${screenName}: total=${results.violations.length} critical=${bySeverity.critical} serious=${bySeverity.serious} moderate=${bySeverity.moderate} minor=${bySeverity.minor}`,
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
    console.error(`[axe] SEVERE on "${screenName}":`, JSON.stringify(details, null, 2));
  }
  expect.soft(
    severe,
    `Expected 0 serious/critical axe violations on "${screenName}"`,
  ).toEqual([]);
}

test.describe("Shaadi Seating Solver Desktop (1280x800)", () => {
  test("baseline solve, Why Here + Freeze, flavors, search, Late RSVP repair, CSV, and axe audits", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    // 1. Initial baseline load
    await page.goto("/");
    await expect(page.getByRole("status").filter({ hasText: "Baseline · Ready" })).toBeVisible();
    const floorSvg = page.getByRole("group", { name: /seating floor plan/i });
    await expect(floorSvg).toBeVisible();
    expect(await floorSvg.getAttribute("aria-label")).toContain("42 tables");

    // (a) Axe audit: initial baseline screen
    await runAxeAudit(page, "initial-baseline");

    // 2. Solve Seating -> hv=0, 3 flavors
    await page.getByRole("button", { name: /Solve Seating/i }).first().click();
    await expect(page.locator(".hero-pill").filter({ hasText: /0 Hard Violations/i })).toBeVisible();

    const flavorTablist = page.getByRole("tablist", { name: /Optimization flavor/i });
    await expect(flavorTablist).toBeVisible();
    const tabs = flavorTablist.getByRole("tab");
    await expect(tabs).toHaveCount(3);
    await expect(tabs.nth(0)).toContainText("Comfort-first");
    await expect(tabs.nth(1)).toContainText("Family-together");
    await expect(tabs.nth(2)).toContainText("Fewest-changes");

    // 3. Click a guest chip to open Why here? panel
    const guestChip = page.locator("svg g.fp-guest-chip").first();
    await expect(guestChip).toBeVisible();
    await guestChip.click();

    const whyPanel = page.getByRole("region", { name: /Guest explanation panel/i });
    await expect(whyPanel).toBeVisible();
    await expect(whyPanel.getByRole("heading", { name: /Why here\?/i })).toBeVisible();

    // (b) Axe audit: solved baseline + Why Here panel open
    await runAxeAudit(page, "solved-baseline-why-here");

    // 4. Freeze toggle
    const freezeBtn = whyPanel.getByRole("button", { name: /Freeze \/ Printed Card/i });
    await expect(freezeBtn).toHaveAttribute("aria-pressed", "false");
    await freezeBtn.click();
    const unlockBtn = whyPanel.getByRole("button", { name: /Printed Card Frozen — Unlock Seat/i });
    await expect(unlockBtn).toHaveAttribute("aria-pressed", "true");
    const frozenKpiCard = page.locator(".kpi-card", { hasText: "Frozen Cards" });
    await expect(frozenKpiCard.locator(".kpi-value")).toHaveText("1");

    // 5. Switch flavor tabs
    await tabs.nth(1).click();
    await expect(tabs.nth(1)).toHaveAttribute("aria-selected", "true");
    await tabs.nth(2).click();
    await expect(tabs.nth(2)).toHaveAttribute("aria-selected", "true");
    await tabs.nth(0).click();
    await expect(tabs.nth(0)).toHaveAttribute("aria-selected", "true");

    // 6. Guest search & highlight
    const searchInput = page.locator("#guest-search-input");
    await searchInput.fill("Chacha");
    const searchStatus = page.locator(".search-summary");
    await expect(searchStatus).toContainText(/match/i);
    await expect(page.locator('svg g.fp-guest-chip[aria-label*="search match"]').first()).toBeVisible();
    await expect(page.locator('svg g.fp-guest-chip[opacity="0.22"]').first()).toBeVisible();
    await page.getByRole("button", { name: /Clear guest search/i }).click();
    await expect(searchInput).toHaveValue("");

    // 7. Late RSVP modal + Demo Family of 5
    await page.getByRole("button", { name: /\+ Late RSVP/i }).click();
    const dialog = page.getByRole("dialog", { name: /Add Late RSVP Family/i });
    await expect(dialog).toBeVisible();

    // (c) Axe audit: Late RSVP modal open
    await runAxeAudit(page, "late-rsvp-modal");

    await dialog.getByRole("button", { name: /Use Demo Family of 5/i }).click();
    await expect(dialog.getByRole("button", { name: /Loaded: Demo Family/i })).toBeVisible();
    await dialog.getByRole("button", { name: /Seat 5 Guests & Repair/i }).click();

    // 8. RippleDiffPanel assertions
    await expect(dialog).toBeHidden();
    const ripplePanel = page.getByRole("region", { name: /Late RSVP ripple diff summary/i });
    await expect(ripplePanel).toBeVisible();
    await expect(page.locator(".hero-pill").filter({ hasText: /0 Hard Violations/i })).toBeVisible();

    const readMetric = async (label: string): Promise<string> => {
      const tile = ripplePanel
        .locator("div")
        .filter({ has: page.locator("div", { hasText: new RegExp(`^${label}$`, "i") }) })
        .last();
      return (await tile.locator("div").first().textContent())?.trim() ?? "";
    };

    const addedText = await readMetric("Added");
    const movedText = await readMetric("Moved");
    const frozenMovedText = await readMetric("Frozen Moved");
    const movedCount = Number.parseInt(movedText.replace(/[^0-9]/g, ""), 10);
    const frozenMovedCount = Number.parseInt(frozenMovedText.replace(/[^0-9]/g, ""), 10);

    console.log(
      `[e2e-repair] added=${addedText} moved_count=${movedCount} frozen_moved_count=${frozenMovedCount}`,
    );

    expect(addedText).toContain("+5");
    expect(frozenMovedCount).toBe(0);
    expect(Number.isFinite(movedCount)).toBe(true);
    expect(movedCount).toBeLessThanOrEqual(12);

    // (d) Axe audit: RippleDiffPanel open
    await runAxeAudit(page, "ripple-diff-panel");

    // 9. CSV download verification
    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: /Export CSV/i }).click();
    const download = await downloadPromise;
    const filename = download.suggestedFilename();
    expect(filename).toMatch(/^shaadi-seating-baseline-.*\.csv$/);
    const downloadPath = await download.path();
    expect(downloadPath).toBeTruthy();
    const csvContent = readFileSync(downloadPath!, "utf-8");
    const lines = csvContent.split(/\r?\n/).filter((l) => l.length > 0);
    expect(lines[0]).toBe(
      "guest_id,name,family_id,table_id,table_zone,age,is_elder,wheelchair,side,diet,frozen,reasons",
    );
    expect(lines.length).toBeGreaterThanOrEqual(406); // header + 405 guests
    console.log(`[e2e-csv] filename=${filename} rows=${lines.length - 1}`);

    expect(pageErrors).toEqual([]);
  });

  test("heater off ConflictPanel, axe audit, and Apply Fix recovery", async ({ page }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    await page.goto("/");
    await expect(page.getByRole("status").filter({ hasText: "Baseline · Ready" })).toBeVisible();

    await page.getByRole("button", { name: /Heater Off · Infeasible/i }).click();
    await expect(page.getByRole("status").filter({ hasText: "Heater Off · Ready" })).toBeVisible();

    await page.getByRole("button", { name: /Solve Seating/i }).first().click();

    const conflictPanel = page.getByRole("region", { name: /Infeasible conflict diagnostics/i });
    await expect(conflictPanel).toBeVisible();
    await expect(conflictPanel.getByText("Infeasible Seating Plan")).toBeVisible();
    await expect(conflictPanel.getByRole("progressbar").first()).toBeVisible();
    const fixHeading = await conflictPanel
      .getByText(/Ranked Deterministic Fixes \(\d+\)/i)
      .textContent();
    const fixCountMatch = fixHeading?.match(/\((\d+)\)/);
    expect(Number(fixCountMatch?.[1] ?? 0)).toBeGreaterThanOrEqual(2);

    // (e) Axe audit: Heater Off ConflictPanel open
    await runAxeAudit(page, "heater-off-conflict-panel");

    // Apply Fix: Turn Heaters On recovery
    await conflictPanel.getByRole("button", { name: /Apply Fix: Turn Heaters On/i }).click();
    await expect(page.locator(".hero-pill").filter({ hasText: /0 Hard Violations/i })).toBeVisible();
    await expect(conflictPanel).toBeHidden();
    await expect(
      page.getByRole("button", { name: /Baseline · 2 Heaters/i }),
    ).toHaveAttribute("aria-pressed", "true");

    expect(pageErrors).toEqual([]);
  });

  test("shows error state and recovers via Retry when API is unreachable", async ({ page }) => {
    let blockApi = true;
    await page.route("**/events/seed-demo", async (route) => {
      if (blockApi) {
        await route.abort("connectionrefused");
      } else {
        await route.continue();
      }
    });

    await page.goto("/");

    const alert = page.getByRole("alert");
    await expect(alert).toBeVisible();
    await expect(alert).toContainText(/Unable to reach solver API/i);

    // Unblock API and click Retry
    blockApi = false;
    await alert.getByRole("button", { name: /^Retry$/i }).click();

    await expect(alert).toBeHidden();
    await expect(page.getByRole("status").filter({ hasText: "Baseline · Ready" })).toBeVisible();
    const floorSvg = page.getByRole("group", { name: /seating floor plan/i });
    await expect(floorSvg).toBeVisible();
    expect(await floorSvg.getAttribute("aria-label")).toContain("42 tables");
  });
});

test.describe("Shaadi Seating Solver Mobile (375x812)", () => {
  test("loads and solves with zero horizontal overflow @mobile", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("status").filter({ hasText: "Baseline · Ready" })).toBeVisible();

    const preOverflow = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
    }));
    console.log(
      `[e2e-mobile] pre-solve scrollWidth=${preOverflow.scrollWidth} innerWidth=${preOverflow.innerWidth}`,
    );
    expect(preOverflow.scrollWidth).toBeLessThanOrEqual(preOverflow.innerWidth + 1);

    await page.getByRole("button", { name: /Solve Seating/i }).first().click();
    await expect(page.locator(".hero-pill").filter({ hasText: /0 Hard Violations/i })).toBeVisible();

    const postOverflow = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
    }));
    console.log(
      `[e2e-mobile] post-solve scrollWidth=${postOverflow.scrollWidth} innerWidth=${postOverflow.innerWidth}`,
    );
    expect(postOverflow.scrollWidth).toBeLessThanOrEqual(postOverflow.innerWidth + 1);
  });
});
