import { defineConfig } from "@playwright/test";
const port = Number(process.env.APP_PORT || 8000);
const baseURL = "http://127.0.0.1:" + port;
export default defineConfig({
  testDir: "./tests",
  timeout: 90000,
  expect: { timeout: 15000 },
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  use: {
    baseURL,
    viewport: { width: 1440, height: 990 },
    reducedMotion: "reduce",
    trace: "retain-on-failure",
  },
  webServer: {
    command:
      "uv run --locked uvicorn service:app --host 127.0.0.1 --port " + port,
    cwd: "..",
    url: baseURL + "/healthz",
    timeout: 120000,
    reuseExistingServer: false,
    env: {
      OMP_NUM_THREADS: "1",
      OPENBLAS_NUM_THREADS: "1",
      MKL_NUM_THREADS: "1",
    },
  },
});
