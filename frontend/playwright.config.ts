import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  timeout: 30_000,
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:3000",
    trace: "retain-on-failure",
  },
  webServer: [
    {
      // Port 8000 is intermittently squatted by a Hyper-V/WSL dynamic
      // reservation on this machine, so the local test harness uses 8001.
      command: "cd ../backend && python -m uvicorn app.main:app --port 8001",
      url: "http://127.0.0.1:8001/api/v1/health",
      reuseExistingServer: true,
      timeout: 30_000,
      env: {
        DATABASE_URL: "sqlite:///./playwright_agentcanary.db",
        ADMIN_EMAIL: "admin@example.com",
        ADMIN_PASSWORD: "change-this-password",
        NETWORK_HASH_SECRET: "playwright-network-secret",
        REDIS_URL: "redis://localhost:1/0",
      },
    },
    {
      command: "npm run dev -- -p 3000",
      url: "http://127.0.0.1:3000",
      reuseExistingServer: true,
      timeout: 30_000,
      env: {
        BACKEND_INTERNAL_URL: "http://127.0.0.1:8001",
      },
    },
  ],
});
