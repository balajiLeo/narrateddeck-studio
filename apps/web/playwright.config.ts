import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 60_000,
  use: { baseURL: "http://127.0.0.1:8471" },
  webServer: {
    command:
      "python -m uvicorn --factory narrateddeck.api.app:create_app --port 8471",
    url: "http://127.0.0.1:8471/api/system/health",
    reuseExistingServer: true,
    cwd: "../..",
    env: { PYTHONPATH: "src" },
  },
});
