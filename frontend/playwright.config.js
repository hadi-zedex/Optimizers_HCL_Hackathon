import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  globalSetup: "./tests/start-servers.js",
  workers: 1,
  use: { channel: process.env.PLAYWRIGHT_CHANNEL || undefined },
});
