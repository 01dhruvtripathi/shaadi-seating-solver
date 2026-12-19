/**
 * Automated demo capture for Shaadi Seating Solver (Phase 4 W6 + W7).
 *
 * Zero extra npm deps — uses Playwright already installed in frontend/node_modules
 * and resolves cached Chromium in %LOCALAPPDATA%\ms-playwright (no browser download).
 *
 * Usage (from repo root):
 *   node frontend/scripts/record_demo.mjs
 *
 * Optional env overrides (e.g. for recording against live AWS Amplify + API Gateway):
 *   BASE_URL=https://main.xxx.amplifyapp.com API_URL=https://xxx.execute-api.ap-south-1.amazonaws.com \
 *     node frontend/scripts/record_demo.mjs
 *
 * Notes:
 * - Does NOT generate or fake narration audio. Pair the 8 clips with VOICEOVER.md
 *   and assets/video/captions.srt.
 * - Re-encodes recorded 1920x1080 clips via VP9 CRF 38 when cached Playwright `ffmpeg`
 *   (or system `ffmpeg`) is present so total size stays well under 15 MB.
 * - Optional ffmpeg concatenation is skipped automatically to preserve 8 standalone clips.
 * - When API_URL is unset and BASE_URL is local default (http://127.0.0.1:4174),
 *   this script spawns temporary local_api.py (--port 8788) and vite preview (--port 4174)
 *   and proxies http://127.0.0.1:8787/** -> http://127.0.0.1:8788 via page/context routing
 *   to avoid colliding with E2E servers on ports 4173/8787.
 */

import { spawn, spawnSync } from "node:child_process";
import {
  existsSync,
  mkdirSync,
  mkdtempSync,
  readdirSync,
  readFileSync,
  rmSync,
  statSync,
  writeFileSync,
} from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const frontendDir = path.resolve(scriptDir, "..");
const repoRoot = path.resolve(frontendDir, "..");
const assetsDir = path.join(repoRoot, "assets");
const videoDir = path.join(assetsDir, "video");

const DEFAULT_BASE_URL = "http://127.0.0.1:4174";
const DEFAULT_LOCAL_API_PORT = 8788;
const DEFAULT_LOCAL_PREVIEW_PORT = 4174;
const BAKED_API_ORIGIN = "http://127.0.0.1:8787";

const BASE_URL = (process.env.BASE_URL || DEFAULT_BASE_URL).replace(/\/+$/, "");
const ENV_API_URL = process.env.API_URL ? process.env.API_URL.replace(/\/+$/, "") : "";
const USE_LOCAL_SERVERS = !ENV_API_URL && BASE_URL === DEFAULT_BASE_URL;
const PROXY_TARGET_API = ENV_API_URL || (USE_LOCAL_SERVERS ? `http://127.0.0.1:${DEFAULT_LOCAL_API_PORT}` : "");

function findCachedChromiumExecutable() {
  if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH) {
    return process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
  }

  const localAppData = process.env.LOCALAPPDATA;
  if (!localAppData) return undefined;

  const cacheRoot = path.join(localAppData, "ms-playwright");
  if (!existsSync(cacheRoot)) return undefined;

  const dirs = readdirSync(cacheRoot)
    .filter((name) => /^chromium-\d+$/.test(name))
    .sort((a, b) => Number(b.split("-")[1]) - Number(a.split("-")[1]));

  for (const dir of dirs) {
    const candidates = [
      path.join(cacheRoot, dir, "chrome-win64", "chrome.exe"),
      path.join(cacheRoot, dir, "chrome-win", "chrome.exe"),
    ];
    for (const candidate of candidates) {
      if (existsSync(candidate)) return candidate;
    }
  }
  return undefined;
}

function findCachedFfmpegExecutable() {
  if (process.env.FFMPEG_PATH && existsSync(process.env.FFMPEG_PATH)) {
    return process.env.FFMPEG_PATH;
  }
  const sysProbe = spawnSync("ffmpeg", ["-version"], { stdio: "ignore" });
  if (sysProbe.status === 0) return "ffmpeg";

  const localAppData = process.env.LOCALAPPDATA;
  if (!localAppData) return undefined;

  const cacheRoot = path.join(localAppData, "ms-playwright");
  if (!existsSync(cacheRoot)) return undefined;

  const dirs = readdirSync(cacheRoot)
    .filter((name) => /^ffmpeg-\d+$/.test(name))
    .sort((a, b) => Number(b.split("-")[1]) - Number(a.split("-")[1]));

  for (const dir of dirs) {
    for (const name of ["ffmpeg-win64.exe", "ffmpeg"]) {
      const candidate = path.join(cacheRoot, dir, name);
      if (existsSync(candidate)) return candidate;
    }
  }
  return undefined;
}

function findPythonExecutable() {
  const winVenv = path.join(repoRoot, ".venv-dev", "Scripts", "python.exe");
  if (existsSync(winVenv)) return winVenv;
  const unixVenv = path.join(repoRoot, ".venv-dev", "bin", "python");
  if (existsSync(unixVenv)) return unixVenv;
  return "python";
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function waitForHttp(url, timeoutMs = 30_000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const res = await fetch(url);
      if (res.ok) return;
    } catch {
      // Wait and retry until server is ready.
    }
    await sleep(250);
  }
  throw new Error(`Timed out waiting for ${url} after ${timeoutMs}ms`);
}

function spawnManaged(cmd, args, opts, label) {
  const child = spawn(cmd, args, {
    ...opts,
    stdio: ["ignore", "pipe", "pipe"],
  });
  let tail = "";
  const capture = (chunk) => {
    tail = (tail + chunk.toString("utf8")).slice(-2000);
  };
  child.stdout?.on("data", capture);
  child.stderr?.on("data", capture);
  child.on("exit", (code, signal) => {
    if (code !== 0 && code !== null && !child.killed) {
      console.error(`[${label}] exited unexpectedly (code=${code}, signal=${signal}):\n${tail}`);
    }
  });
  return child;
}

async function stopChild(child) {
  if (!child || child.exitCode !== null || child.killed) return;
  try {
    child.kill("SIGTERM");
  } catch {
    return;
  }
  const wait = sleep(2000);
  await Promise.race([
    new Promise((resolve) => child.once("exit", resolve)),
    wait,
  ]);
  if (child.exitCode === null) {
    try {
      child.kill("SIGKILL");
    } catch {
      // Ignore already exited process.
    }
  }
}

async function attachApiProxy(context, targetBase) {
  if (!targetBase) return;
  const targetOrigin = new URL(targetBase).origin;
  if (targetOrigin === BAKED_API_ORIGIN) return;

  await context.route(`${BAKED_API_ORIGIN}/**`, async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const dest = `${targetBase}${url.pathname}${url.search}`;

    const forwardHeaders = {};
    for (const [key, value] of Object.entries(req.headers())) {
      const lower = key.toLowerCase();
      if (lower === "host" || lower === "content-length" || lower === "connection") continue;
      forwardHeaders[key] = value;
    }

    const method = req.method();
    const postData = method === "GET" || method === "HEAD" || method === "OPTIONS" ? undefined : req.postDataBuffer() ?? undefined;

    try {
      const upstream = await fetch(dest, {
        method,
        headers: forwardHeaders,
        body: postData,
      });
      const body = Buffer.from(await upstream.arrayBuffer());
      const resHeaders = {};
      upstream.headers.forEach((value, key) => {
        const lower = key.toLowerCase();
        if (lower === "content-encoding" || lower === "transfer-encoding" || lower === "content-length") {
          return;
        }
        resHeaders[key] = value;
      });
      await route.fulfill({
        status: upstream.status,
        headers: resHeaders,
        body,
      });
    } catch (err) {
      await route.abort("connectionfailed");
      console.error(`[proxy] ${method} ${dest} failed:`, err);
    }
  });
}

function readPngDimensions(filePath) {
  const buf = readFileSync(filePath);
  if (buf.length < 24 || buf.readUInt32BE(0) !== 0x89504e47) {
    return null;
  }
  return {
    width: buf.readUInt32BE(16),
    height: buf.readUInt32BE(20),
  };
}

function toSrtTimestamp(mmss) {
  const [mStr, sStr] = mmss.trim().split(":");
  const totalSec = Number(mStr) * 60 + Number(sStr);
  const hh = String(Math.floor(totalSec / 3600)).padStart(2, "0");
  const mm = String(Math.floor((totalSec % 3600) / 60)).padStart(2, "0");
  const ss = String(Math.floor(totalSec % 60)).padStart(2, "0");
  return `${hh}:${mm}:${ss},000`;
}

function wrapCaptionLines(text, maxChars = 68) {
  const words = text.trim().split(/\s+/);
  const lines = [];
  let current = "";
  for (const word of words) {
    if (!current) {
      current = word;
    } else if (current.length + 1 + word.length <= maxChars) {
      current += ` ${word}`;
    } else {
      lines.push(current);
      current = word;
    }
  }
  if (current) lines.push(current);
  return lines.join("\n");
}

function buildCaptionsFromVoiceover() {
  const voPath = path.join(repoRoot, "VOICEOVER.md");
  const raw = readFileSync(voPath, "utf8");
  const sectionRe = /^###\s+Scene\s+(\d+)\s+[—-]\s+.+?\(`(\d+:\d+)[–-](\d+:\d+)`[^)]*\)\s*\r?\n\r?\n([^\r\n]+)/gm;
  const entries = [];
  let match;
  while ((match = sectionRe.exec(raw)) !== null) {
    const [, num, startMmSs, endMmSs, text] = match;
    entries.push(
      [
        num,
        `${toSrtTimestamp(startMmSs)} --> ${toSrtTimestamp(endMmSs)}`,
        wrapCaptionLines(text.replace(/`/g, "")),
      ].join("\n"),
    );
  }
  if (entries.length !== 8) {
    throw new Error(`Expected 8 scenes in VOICEOVER.md, parsed ${entries.length}`);
  }
  const srt = `${entries.join("\n\n")}\n`;
  const outPath = path.join(videoDir, "captions.srt");
  writeFileSync(outPath, srt, "utf8");
  return outPath;
}

async function waitForBaselineReady(page) {
  await page.goto(`${BASE_URL}/`, { waitUntil: "domcontentloaded" });
  await page.getByRole("status").filter({ hasText: /Baseline\s*·\s*Ready/i }).waitFor({ state: "visible", timeout: 25_000 });
  await page.getByRole("group", { name: /seating floor plan/i }).waitFor({ state: "visible", timeout: 25_000 });
  await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))));
}

async function solveDemoBaseline(page) {
  const ribbonBtn = page.locator(".welcome-ribbon").getByRole("button", { name: /Try the demo wedding/i });
  if (await ribbonBtn.isVisible().catch(() => false)) {
    await ribbonBtn.click();
  } else {
    await page.getByRole("button", { name: /Solve Seating/i }).first().click();
  }
  await page.locator(".hero-pill").filter({ hasText: /0 Hard Violations/i }).waitFor({ state: "visible", timeout: 30_000 });
  await page.getByRole("region", { name: /Seating plan summary/i }).waitFor({ state: "visible", timeout: 15_000 });
}

function escapeHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

async function captureScreenshots(browser) {
  const results = [];

  // 1. Desktop 1280x800 (solved baseline hall w/ heatmap, summary card, KPIs, flavors)
  {
    const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 });
    await attachApiProxy(context, PROXY_TARGET_API);
    const page = await context.newPage();
    await waitForBaselineReady(page);
    await solveDemoBaseline(page);
    await sleep(500);

    // Scroll cleanly so summary card, KPIs, flavors, and solved heatmap floor plan frame together at 1280x800
    const dismissToast = page.locator('[role="status"] button, .toast-close, button[aria-label*="Dismiss" i]').first();
    if (await dismissToast.isVisible().catch(() => false)) {
      await dismissToast.click().catch(() => undefined);
    }
    await page.evaluate(() => {
      const summary = document.querySelector('[aria-label*="Seating plan summary" i]');
      if (summary) {
        const y = Math.max(0, summary.getBoundingClientRect().top + window.scrollY - 12);
        window.scrollTo(0, y);
      } else {
        window.scrollTo(0, 0);
      }
    });
    await sleep(250);
    const desktopPath = path.join(assetsDir, "desktop.png");
    await page.screenshot({ path: desktopPath, fullPage: false });
    results.push(desktopPath);

    // Grab the live solved FloorPlan SVG + measured KPI text for cover-1280x720.png
    const coverData = await page.evaluate(() => {
      const svgEl = document.querySelector('svg[aria-label*="floor plan" i], svg.floor-plan-svg, [role="group"][aria-label*="floor plan" i] svg');
      const floorSvgHost = document.querySelector('[role="group"][aria-label*="floor plan" i]');
      const rawSvg = svgEl ? svgEl.outerHTML : (floorSvgHost && floorSvgHost.tagName.toLowerCase() === "svg" ? floorSvgHost.outerHTML : "");
      const summaryText = document.querySelector('[aria-label*="Seating plan summary" i]')?.textContent?.replace(/\s+/g, " ").trim() ?? "";
      const heroPill = document.querySelector(".hero-pill")?.textContent?.replace(/\s+/g, " ").trim() ?? "0 Hard Violations";
      const kpiCards = Array.from(document.querySelectorAll(".kpi-card")).map((el) => ({
        label: el.querySelector(".kpi-label")?.textContent?.trim() ?? "",
        value: el.querySelector(".kpi-value")?.textContent?.trim() ?? "",
      }));
      return { rawSvg, summaryText, heroPill, kpiCards };
    });

    await context.close();

    // 2. Cover 1280x720 combining maroon/marigold branding + exact live solved 400-guest SVG
    const coverContext = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
    const coverPage = await coverContext.newPage();

    const findKpi = (re, fallback) => coverData.kpiCards.find((k) => re.test(k.label))?.value || fallback;
    const totalGuests = findKpi(/guest/i, "400");
    const warmElders = findKpi(/elder|warm/i, "14/14");
    const solveTime = findKpi(/time|solve/i, "<1s");

    const coverHtml = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1280px;
    height: 720px;
    overflow: hidden;
    font-family: "Plus Jakarta Sans", "Segoe UI", system-ui, -apple-system, sans-serif;
    background:
      radial-gradient(760px 540px at 78% 52%, rgba(245, 184, 65, 0.24), transparent 64%),
      radial-gradient(560px 440px at 12% 16%, rgba(232, 155, 28, 0.16), transparent 60%),
      linear-gradient(135deg, #3e0f1b 0%, #5c1a2a 54%, #471220 100%);
    color: #fffdf9;
    position: relative;
  }
  .border-frame {
    position: absolute;
    inset: 18px;
    border: 1.5px solid rgba(245, 184, 65, 0.36);
    border-radius: 22px;
    pointer-events: none;
  }
  .layout {
    width: 100%;
    height: 100%;
    padding: 46px 50px;
    display: grid;
    grid-template-columns: 500px 1fr;
    gap: 34px;
    align-items: center;
  }
  .eyebrow {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 6px 14px;
    border-radius: 999px;
    background: rgba(245, 184, 65, 0.16);
    border: 1px solid rgba(245, 184, 65, 0.45);
    color: #f8ce6a;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    margin-bottom: 20px;
  }
  h1 {
    font-family: Georgia, "Times New Roman", serif;
    font-size: 56px;
    line-height: 1.05;
    letter-spacing: -0.02em;
    color: #fff8ee;
    margin-bottom: 18px;
  }
  h1 span { color: #f5b841; }
  .tagline {
    font-size: 20px;
    line-height: 1.45;
    color: rgba(255, 248, 238, 0.88);
    margin-bottom: 28px;
    max-width: 470px;
  }
  .metrics {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
    margin-bottom: 24px;
  }
  .metric {
    background: rgba(255, 253, 249, 0.09);
    border: 1px solid rgba(245, 184, 65, 0.30);
    border-radius: 14px;
    padding: 13px 14px;
  }
  .metric-val {
    font-family: Georgia, "Times New Roman", serif;
    font-size: 26px;
    font-weight: 700;
    color: #f8ce6a;
    line-height: 1.1;
  }
  .metric-lbl {
    font-size: 11.5px;
    color: rgba(255, 248, 238, 0.80);
    margin-top: 4px;
    font-weight: 600;
  }
  .aws-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 8px;
  }
  .chip {
    font-size: 12px;
    font-weight: 600;
    color: #fff8ee;
    padding: 5px 11px;
    border-radius: 999px;
    background: rgba(30, 82, 63, 0.72);
    border: 1px solid rgba(167, 207, 191, 0.55);
  }
  .chip-gold {
    background: rgba(232, 155, 28, 0.22);
    border-color: rgba(245, 184, 65, 0.55);
    color: #ffe39e;
  }
  .hall-card {
    background: #fffdf9;
    border-radius: 20px;
    padding: 16px 18px 14px;
    box-shadow: 0 24px 56px rgba(18, 4, 8, 0.48), 0 0 0 2px rgba(245, 184, 65, 0.35);
    display: flex;
    flex-direction: column;
    gap: 10px;
    overflow: hidden;
  }
  .hall-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 8px;
    border-bottom: 1px solid #e7d8c5;
  }
  .hall-title {
    font-family: Georgia, "Times New Roman", serif;
    font-size: 17px;
    font-weight: 700;
    color: #3e0f1b;
  }
  .hall-badge {
    font-size: 12px;
    font-weight: 700;
    color: #1e523f;
    background: #e7f2ed;
    border: 1px solid #a7cfbf;
    border-radius: 999px;
    padding: 4px 11px;
  }
  .hall-svg-wrap {
    width: 100%;
    height: 468px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #fbf6ee;
    border-radius: 12px;
    border: 1px solid #e1d1bc;
    padding: 6px;
    overflow: hidden;
  }
  .hall-svg-wrap svg {
    width: 100%;
    height: 100%;
    max-width: 100%;
    max-height: 100%;
    display: block;
  }
  .hall-foot {
    display: flex;
    justify-content: space-between;
    font-size: 11.5px;
    color: #5f474b;
    font-weight: 600;
  }
  .dot { display: inline-block; width: 9px; height: 9px; border-radius: 999px; margin-right: 4px; vertical-align: middle; }
</style>
</head>
<body>
  <div class="border-frame"></div>
  <div class="layout">
    <div>
      <div class="eyebrow">
        <svg width="16" height="16" viewBox="0 0 32 32" fill="none">
          <circle cx="16" cy="16" r="12" stroke="#F5B841" stroke-width="2" stroke-dasharray="3 3"/>
          <path d="M16 5C18.5 9.5 18.5 12.5 16 16C13.5 12.5 13.5 9.5 16 5Z" fill="#F5B841"/>
          <path d="M16 27C13.5 22.5 13.5 19.5 16 16C18.5 19.5 18.5 22.5 16 27Z" fill="#F5B841"/>
          <path d="M5 16C9.5 13.5 12.5 13.5 16 16C12.5 18.5 9.5 18.5 5 16Z" fill="#D95D39"/>
          <path d="M27 16C22.5 18.5 19.5 18.5 16 16C19.5 13.5 22.5 13.5 27 16Z" fill="#D95D39"/>
          <circle cx="16" cy="16" r="3" fill="#FFF8EE"/>
        </svg>
        AWS Winter Hacks · ap-south-1
      </div>
      <h1>Shaadi Seating <span>Solver</span></h1>
      <p class="tagline">Deterministic winter-wedding seating for 400 guests. Elders warm, wheelchairs on the aisle, rival uncles apart — with zero rules broken.</p>
      <div class="metrics">
        <div class="metric">
          <div class="metric-val">${escapeHtml(totalGuests)}</div>
          <div class="metric-lbl">Guests · 42 Tables</div>
        </div>
        <div class="metric">
          <div class="metric-val">${escapeHtml(warmElders)}</div>
          <div class="metric-lbl">Elders Warm</div>
        </div>
        <div class="metric">
          <div class="metric-val">${escapeHtml(solveTime)}</div>
          <div class="metric-lbl">Parallel Solve</div>
        </div>
      </div>
      <div class="aws-row">
        <span class="chip">✓ ${escapeHtml(coverData.heroPill)}</span>
        <span class="chip chip-gold">Step Functions · 5 Seeds</span>
        <span class="chip chip-gold">Lambda · DynamoDB · Amplify</span>
      </div>
    </div>
    <div class="hall-card">
      <div class="hall-head">
        <div class="hall-title">Live Solved Winter Pavilion · Warmth Heatmap</div>
        <div class="hall-badge">Comfort-first · 0 Broken</div>
      </div>
      <div class="hall-svg-wrap">
        ${coverData.rawSvg || "<div style='color:#5c1a2a;font-weight:700;'>42-Table Floor Plan</div>"}
      </div>
      <div class="hall-foot">
        <span><span class="dot" style="background:#c84b28;"></span>Warm heater zones</span>
        <span><span class="dot" style="background:#3c607a;"></span>Cold doors / draught</span>
        <span><span class="dot" style="background:#1e523f;"></span>Accessible aisle</span>
        <span>EN / हिंदी · Print-ready</span>
      </div>
    </div>
  </div>
</body>
</html>`;

    await coverPage.setContent(coverHtml, { waitUntil: "load" });
    await sleep(200);
    const coverPath = path.join(assetsDir, "cover-1280x720.png");
    await coverPage.screenshot({ path: coverPath, fullPage: false });
    results.push(coverPath);
    await coverContext.close();
  }

  // 3. Mobile 375x812 (solved baseline mobile view)
  {
    const context = await browser.newContext({
      viewport: { width: 375, height: 812 },
      isMobile: true,
      hasTouch: true,
      deviceScaleFactor: 1,
    });
    await attachApiProxy(context, PROXY_TARGET_API);
    const page = await context.newPage();
    await waitForBaselineReady(page);
    await solveDemoBaseline(page);
    await page.evaluate(() => window.scrollTo(0, 0));
    await sleep(400);
    const mobilePath = path.join(assetsDir, "mobile.png");
    await page.screenshot({ path: mobilePath, fullPage: false });
    results.push(mobilePath);
    await context.close();
  }

  return results;
}

async function recordClip(browser, filename, fn) {
  const tempDir = mkdtempSync(path.join(os.tmpdir(), "shaadi-rec-"));
  const targetPath = path.join(videoDir, filename);
  const context = await browser.newContext({
    viewport: { width: 1920, height: 1080 },
    recordVideo: { dir: tempDir, size: { width: 1920, height: 1080 } },
    deviceScaleFactor: 1,
  });
  await attachApiProxy(context, PROXY_TARGET_API);
  const page = await context.newPage();
  const video = page.video();
  try {
    await fn(page);
  } finally {
    await page.close();
    await context.close();
  }
  await video.saveAs(targetPath);
  rmSync(tempDir, { recursive: true, force: true });
  return targetPath;
}

async function recordAllClips(browser) {
  const clips = [];

  // Scene 1: Problem hook — welcome / initial winter hall
  clips.push(
    await recordClip(browser, "01_problem_hook.webm", async (page) => {
      await waitForBaselineReady(page);
      await sleep(1600);
      await page.mouse.move(760, 420, { steps: 18 });
      await sleep(900);
      await page.mouse.move(980, 520, { steps: 18 });
      await sleep(900);
      await page.mouse.move(1160, 620, { steps: 16 });
      await sleep(1200);
    }),
  );

  // Scene 2: Load & solve — Try demo wedding -> 400 guests, 0 rules broken, 3 flavors, HI toggle
  clips.push(
    await recordClip(browser, "02_load_and_solve.webm", async (page) => {
      await waitForBaselineReady(page);
      await sleep(700);
      await solveDemoBaseline(page);
      await sleep(1400);

      const tabs = page.getByRole("tablist", { name: /Optimization flavor/i }).getByRole("tab");
      await tabs.nth(1).click();
      await sleep(900);
      await tabs.nth(2).click();
      await sleep(900);
      await tabs.nth(0).click();
      await sleep(900);

      const langToggle = page.locator(".lang-toggle");
      if (await langToggle.isVisible().catch(() => false)) {
        await langToggle.click();
        await sleep(1100);
        await langToggle.click();
        await sleep(800);
      }
    }),
  );

  // Scene 3: Rules held & Why here? — Chacha feud arc + Nani warm elder reason
  clips.push(
    await recordClip(browser, "03_rules_held_why_here.webm", async (page) => {
      await waitForBaselineReady(page);
      await solveDemoBaseline(page);
      await sleep(400);

      const searchInput = page.locator("#guest-search-input");
      await searchInput.fill("Chacha");
      await sleep(450);
      await page.locator(".search-match-btn").first().click();
      await page.getByRole("region", { name: /Guest explanation panel/i }).waitFor({ state: "visible", timeout: 10_000 });
      await sleep(2200);

      // Show Nani (elder at warm table) as well
      await searchInput.fill("Nani");
      await sleep(450);
      const naniMatch = page.locator(".search-match-btn").first();
      if (await naniMatch.isVisible().catch(() => false)) {
        await naniMatch.click();
        await sleep(1800);
      }
      await page.getByRole("button", { name: /Clear guest search/i }).click();
      await sleep(600);
    }),
  );

  // Scene 4: Before / After Compare — naive list-order vs solver chart & table
  clips.push(
    await recordClip(browser, "04_compare_before_after.webm", async (page) => {
      await waitForBaselineReady(page);
      await solveDemoBaseline(page);
      await sleep(400);

      const compareBtn = page.getByRole("button", { name: /Compare with simple seating/i });
      await compareBtn.click();
      const comparePanel = page.getByRole("region", { name: /Compare with simple list-order seating/i });
      await comparePanel.waitFor({ state: "visible", timeout: 10_000 });
      await comparePanel.scrollIntoViewIfNeeded();
      await sleep(3200);
      await comparePanel.getByRole("button", { name: /Close comparison panel/i }).click();
      await sleep(500);
    }),
  );

  // Scene 5: Heater Off -> ConflictPanel exact numbers + Apply Fix
  clips.push(
    await recordClip(browser, "05_heater_off_conflict.webm", async (page) => {
      await waitForBaselineReady(page);
      await sleep(500);

      await page.getByRole("button", { name: /Heater Off · Infeasible/i }).click();
      await page.getByRole("status").filter({ hasText: /Heater Off\s*·\s*Ready/i }).waitFor({ state: "visible", timeout: 20_000 });
      await sleep(500);
      await page.getByRole("button", { name: /Solve Seating/i }).first().click();

      const conflictPanel = page.getByRole("region", { name: /Infeasible conflict diagnostics/i });
      await conflictPanel.waitFor({ state: "visible", timeout: 20_000 });
      await conflictPanel.scrollIntoViewIfNeeded();
      await sleep(2400);

      const applyFixBtn = conflictPanel.getByRole("button", { name: /Apply Fix: Turn Heaters On/i });
      await applyFixBtn.scrollIntoViewIfNeeded();
      await sleep(700);
      await applyFixBtn.click();
      await page.locator(".hero-pill").filter({ hasText: /0 Hard Violations/i }).waitFor({ state: "visible", timeout: 25_000 });
      await page.evaluate(() => window.scrollTo(0, 0));
      await sleep(1600);
    }),
  );

  // Scene 6: Late RSVP demo family of 5 -> Preview -> Ripple diff
  clips.push(
    await recordClip(browser, "06_late_rsvp_ripple.webm", async (page) => {
      await waitForBaselineReady(page);
      await solveDemoBaseline(page);
      await sleep(400);

      // Freeze one seated guest card first
      await page.locator("svg g.fp-guest-chip").first().click();
      const whyPanel = page.getByRole("region", { name: /Guest explanation panel/i });
      await whyPanel.waitFor({ state: "visible", timeout: 10_000 });
      const freezeBtn = whyPanel.getByRole("button", { name: /Freeze \/ Printed Card/i });
      if (await freezeBtn.isVisible().catch(() => false)) {
        await freezeBtn.click();
        await sleep(500);
      }

      await page.getByRole("button", { name: /\+ Late RSVP/i }).click();
      const dialog = page.getByRole("dialog", { name: /Add Late RSVP Family/i });
      await dialog.waitFor({ state: "visible", timeout: 10_000 });
      await sleep(700);

      await dialog.getByRole("button", { name: /Use Demo Family of 5/i }).click();
      await sleep(700);

      const previewBtn = dialog.getByRole("button", { name: /Preview who moves/i });
      if (await previewBtn.isVisible().catch(() => false)) {
        await previewBtn.click();
        await sleep(1400);
      }

      await dialog.getByRole("button", { name: /Seat 5 Guests & Repair/i }).click();
      const ripplePanel = page.getByRole("region", { name: /Late RSVP ripple diff summary/i });
      await ripplePanel.waitFor({ state: "visible", timeout: 25_000 });
      await ripplePanel.scrollIntoViewIfNeeded();
      await sleep(2600);
    }),
  );

  // Scene 7: How this runs on AWS diagram + timings + cost estimate + #judge
  clips.push(
    await recordClip(browser, "07_aws_panel.webm", async (page) => {
      await waitForBaselineReady(page);
      await solveDemoBaseline(page);
      await sleep(400);

      const awsBtn = page.getByRole("button", { name: /How this runs on AWS/i });
      await awsBtn.click();
      const awsPanel = page.getByRole("region", { name: /How this runs on AWS/i });
      await awsPanel.waitFor({ state: "visible", timeout: 10_000 });
      await awsPanel.scrollIntoViewIfNeeded();
      await sleep(2600);

      // Navigate to #judge and run all 6 proofs
      await page.evaluate(() => {
        window.location.hash = "#judge";
      });
      const judgeSection = page.getByRole("region", { name: /Judge verification checklist/i });
      await judgeSection.waitFor({ state: "visible", timeout: 10_000 });
      await sleep(600);
      await judgeSection.getByRole("button", { name: /Run all 6 proofs/i }).click();
      await judgeSection.getByText(/6\/6 passed/i).waitFor({ state: "visible", timeout: 45_000 });
      await sleep(2200);
    }),
  );

  // Scene 8: Place cards preview (with ceremony names) + clean solved hero close
  clips.push(
    await recordClip(browser, "08_close.webm", async (page) => {
      await waitForBaselineReady(page);
      await solveDemoBaseline(page);
      await sleep(400);

      const ceremonyBtn = page.getByRole("button", { name: /Ceremony names/i });
      if (await ceremonyBtn.isVisible().catch(() => false)) {
        await ceremonyBtn.click();
        await sleep(300);
      }
      await page.getByRole("button", { name: /Place cards/i }).first().click();
      const placeCardsDialog = page.getByRole("dialog");
      await placeCardsDialog.waitFor({ state: "visible", timeout: 10_000 });
      await sleep(2100);
      await page.keyboard.press("Escape");
      await sleep(400);

      await page.evaluate(() => window.scrollTo(0, 0));
      await sleep(1800);
    }),
  );

  return clips;
}

function compressWebmClips(webmPaths) {
  const ffmpegBin = findCachedFfmpegExecutable();
  if (!ffmpegBin) {
    console.log("[ffmpeg] Not installed — skipping VP9 CRF re-encode and optional WebM concatenation.");
    return false;
  }
  console.log(`[ffmpeg] Compressing ${webmPaths.length} WebM clips via VP9 CRF 38 (keeping 1920x1080): ${ffmpegBin}`);
  for (const clipPath of webmPaths) {
    const beforeSize = statSync(clipPath).size;
    const tmpOut = `${clipPath}.tmp.webm`;
    const res = spawnSync(
      ffmpegBin,
      [
        "-y",
        "-i", clipPath,
        "-c:v", "libvpx-vp9",
        "-crf", "38",
        "-b:v", "0",
        "-deadline", "good",
        "-cpu-used", "4",
        "-row-mt", "1",
        "-an",
        tmpOut,
      ],
      { stdio: "ignore" },
    );
    if (res.status === 0 && existsSync(tmpOut)) {
      const afterSize = statSync(tmpOut).size;
      if (afterSize > 0 && afterSize < beforeSize) {
        writeFileSync(clipPath, readFileSync(tmpOut));
        console.log(
          `[ffmpeg] ${path.basename(clipPath)}: ${(beforeSize / 1024).toFixed(0)} KB -> ${(afterSize / 1024).toFixed(0)} KB`,
        );
      }
      rmSync(tmpOut, { force: true });
    } else {
      rmSync(tmpOut, { force: true });
      console.warn(`[ffmpeg] Skipped re-encode for ${path.basename(clipPath)} (exit=${res.status})`);
    }
  }
  console.log("[ffmpeg] Preserving 8 standalone scene clips (auto-concat skipped).");
  return true;
}

async function main() {
  mkdirSync(videoDir, { recursive: true });

  let apiProc = null;
  let previewProc = null;
  let browser = null;

  try {
    if (USE_LOCAL_SERVERS) {
      const pythonBin = findPythonExecutable();
      const viteBin = path.join(frontendDir, "node_modules", "vite", "bin", "vite.js");
      if (!existsSync(path.join(frontendDir, "dist", "index.html"))) {
        throw new Error("frontend/dist/index.html is missing. Build frontend first with `npm --prefix frontend run build`.");
      }

      console.log(`[setup] Starting local_api.py on 127.0.0.1:${DEFAULT_LOCAL_API_PORT} (no collision with :8787)...`);
      apiProc = spawnManaged(
        pythonBin,
        ["-m", "backend.lambdas.local_api", "--host", "127.0.0.1", "--port", String(DEFAULT_LOCAL_API_PORT)],
        { cwd: repoRoot },
        "local_api",
      );

      console.log(`[setup] Starting vite preview on 127.0.0.1:${DEFAULT_LOCAL_PREVIEW_PORT} (no collision with :4173)...`);
      previewProc = spawnManaged(
        process.execPath,
        [viteBin, "preview", "--host", "127.0.0.1", "--port", String(DEFAULT_LOCAL_PREVIEW_PORT), "--strictPort"],
        { cwd: frontendDir },
        "vite_preview",
      );

      await Promise.all([
        waitForHttp(`http://127.0.0.1:${DEFAULT_LOCAL_API_PORT}/health`, 30_000),
        waitForHttp(`${BASE_URL}/`, 30_000),
      ]);
      console.log("[setup] Temporary servers ready.");
    } else {
      console.log(`[setup] Using external BASE_URL=${BASE_URL}${ENV_API_URL ? ` API_URL=${ENV_API_URL}` : ""}`);
    }

    // 1. Captions SRT from VOICEOVER.md verbatim
    const srtPath = buildCaptionsFromVoiceover();
    console.log(`[srt] Wrote ${path.relative(repoRoot, srtPath)} (${statSync(srtPath).size} bytes)`);

    // 2. Launch cached Chromium
    const executablePath = findCachedChromiumExecutable();
    console.log(`[browser] Launching Chromium${executablePath ? `: ${executablePath}` : " (Playwright default)"}`);
    browser = await chromium.launch({
      headless: true,
      ...(executablePath ? { executablePath } : {}),
    });

    // 3. Screenshots + Cover
    const pngPaths = await captureScreenshots(browser);
    console.log("[png] Captured:", pngPaths.map((p) => path.relative(repoRoot, p)).join(", "));

    // 4. 8 Scene WebM Clips (1920x1080)
    const webmPaths = await recordAllClips(browser);
    console.log("[video] Recorded:", webmPaths.map((p) => path.relative(repoRoot, p)).join(", "));

    compressWebmClips(webmPaths);

    // Summary report
    console.log("\n=== Output Summary ===");
    for (const p of pngPaths) {
      const dims = readPngDimensions(p);
      const size = statSync(p).size;
      console.log(`${path.relative(repoRoot, p)}: ${dims ? `${dims.width}x${dims.height}` : "unknown"} · ${size.toLocaleString()} bytes`);
    }
    let totalWebmBytes = 0;
    for (const p of webmPaths) {
      const size = statSync(p).size;
      totalWebmBytes += size;
      console.log(`${path.relative(repoRoot, p)}: ${size.toLocaleString()} bytes (${(size / (1024 * 1024)).toFixed(2)} MB)`);
    }
    console.log(`${path.relative(repoRoot, srtPath)}: ${statSync(srtPath).size.toLocaleString()} bytes`);
    console.log(`Total assets/video/*.webm: ${totalWebmBytes.toLocaleString()} bytes (${(totalWebmBytes / (1024 * 1024)).toFixed(2)} MB)`);
    if (totalWebmBytes > 15 * 1024 * 1024) {
      console.warn(`[WARN] Total WebM size exceeds 15 MB (${(totalWebmBytes / (1024 * 1024)).toFixed(2)} MB). Consider tightening scene hold durations.`);
    }
  } finally {
    if (browser) await browser.close();
    await stopChild(previewProc);
    await stopChild(apiProc);
  }
}

main().catch((err) => {
  console.error("[record_demo] FAILED:", err);
  process.exit(1);
});
