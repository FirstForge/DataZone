import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./frontend/e2e",
  workers: 1,
  timeout: 90000,
  outputDir: ".runtime/playwright",
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:15173",
    viewport: { width: 1440, height: 940 },
    trace: "retain-on-failure",
  },
  webServer: {
    command: "npm run dev:web",
    url: "http://127.0.0.1:15173",
    reuseExistingServer: false,
    timeout: 30000,
  },
});
