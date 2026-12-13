import { defineConfig, devices } from "@playwright/test";
import { randomBytes } from "node:crypto";
import path from "node:path";

/**
 * End-to-end tests run the real FastAPI backend against a dedicated database (E2E_DATABASE_URL),
 * which global-setup wipes and re-seeds. Never point it at data you want to keep.
 */
const backendDir = path.resolve(import.meta.dirname, "../backend");
const python =
  process.env.E2E_PYTHON ??
  path.join(backendDir, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
export const DEMO_PASSWORD = process.env.E2E_DEMO_PASSWORD ?? "e2e-demo-password";
const backendEnv = {
  DATABASE_URL: process.env.E2E_DATABASE_URL ?? "",
  DEMO_PASSWORD,
  DATA_DIR: path.join(backendDir, "data-e2e"),
  JWT_SECRET: randomBytes(32).toString("hex"), // fresh per test run
  CORS_ORIGINS: '["http://localhost:5173"]',
  AI_PROVIDER: "mock",
};

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  globalSetup: "./e2e/global-setup.ts",
  use: { baseURL: "http://localhost:5173", trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } }, grepInvert: /@mobile/ },
    { name: "mobile", use: { ...devices["Pixel 7"] }, grep: /@mobile/ },
  ],
  webServer: [
    {
      command: `"${python}" -m uvicorn app.main:app --port 8000`,
      cwd: backendDir,
      url: "http://localhost:8000/ready",
      env: backendEnv,
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: "npm run dev -- --strictPort",
      url: "http://localhost:5173",
      reuseExistingServer: false,
      timeout: 60_000,
    },
  ],
});

export { backendDir, backendEnv, python };
