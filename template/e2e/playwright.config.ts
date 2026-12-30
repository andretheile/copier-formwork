import { defineConfig, devices } from '@playwright/test'

// The finished program with its page, on a port that is free: 0 lets the system choose, and the line that the program
// prints says which one it was. With E2E_BASE_URL the tests use the one that runs there, as `just e2e-image` does.
const address = process.env.E2E_BASE_URL

export default defineConfig({
  testDir: '.',
  forbidOnly: !!process.env.CI,
  reporter: 'list',
  use: {
    ...devices['Desktop Chrome'],
    baseURL: address ?? `http://127.0.0.1:${process.env.SERVER_PORT}`,
    trace: 'retain-on-failure',
  },
  webServer: address
    ? undefined
    : {
        command: 'cargo run --quiet --package server',
        cwd: '..',
        env: { HOST: '127.0.0.1', PORT: '0', WEB_DIR: 'web/dist' },
        wait: { stdout: /listening on http:\/\/[\d.]+:(?<server_port>\d+)/ },
        gracefulShutdown: { signal: 'SIGTERM', timeout: 5_000 },
        // It builds the program first when that is not done yet.
        timeout: 300_000,
      },
})
