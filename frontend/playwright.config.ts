import { existsSync, readdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "@playwright/test";

const frontendDir = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(frontendDir, "..");

function findCachedChromiumExecutable(): string | undefined {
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
      if (existsSync(candidate)) {
        return candidate;
      }
    }
  }
  return undefined;
}

function findPythonExecutable(): string {
  const winVenv = path.join(repoRoot, ".venv-dev", "Scripts", "python.exe");
  if (existsSync(winVenv)) {
    return `"${winVenv}"`;
  }
  const unixVenv = path.join(repoRoot, ".venv-dev", "bin", "python");
  if (existsSync(unixVenv)) {
    return `"${unixVenv}"`;
  }
  return "python";
}

const executablePath = findCachedChromiumExecutable();
const pythonCmd = findPythonExecutable();

export default defineConfig({
  testDir: "./e2e",
  testMatch: /(app|ux|win)\.spec\.ts/,
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  timeout: 60_000,
  expect: {
    timeout: 15_000,
  },
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: "http://127.0.0.1:4173",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    launchOptions: executablePath ? { executablePath } : undefined,
  },
  projects: [
    {
      name: "desktop",
      use: {
        viewport: { width: 1280, height: 800 },
      },
      grepInvert: /@mobile/,
    },
    {
      name: "mobile",
      use: {
        viewport: { width: 375, height: 812 },
        isMobile: true,
        hasTouch: true,
      },
      grep: /@mobile/,
    },
  ],
  webServer: [
    {
      command: `${pythonCmd} -m backend.lambdas.local_api --host 127.0.0.1 --port 8787`,
      cwd: repoRoot,
      url: "http://127.0.0.1:8787/plan/demo-baseline",
      reuseExistingServer: !process.env.CI,
      timeout: 30_000,
    },
    {
      command: "npx vite preview --host 127.0.0.1 --port 4173 --strictPort",
      cwd: frontendDir,
      url: "http://127.0.0.1:4173",
      reuseExistingServer: !process.env.CI,
      timeout: 30_000,
    },
  ],
});
