import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./live-tests",
  workers: 1,
  timeout: 180_000,
  expect: { timeout: 60_000 },
  use: {
    baseURL: process.env.DEMO_URL || "http://127.0.0.1:8000",
    channel: process.env.PLAYWRIGHT_CHANNEL || undefined,
  },
});
