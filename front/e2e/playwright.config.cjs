const { defineConfig } = require('@playwright/test');
const path = require('node:path');

const port = 8091;
const baseURL = `http://localhost:${port}`;

module.exports = defineConfig({
  testDir: './specs',
  outputDir: './test-results',
  timeout: 60_000,
  expect: { timeout: 15_000 },
  workers: 1,
  reporter: [
    ['list'],
    ['html', { outputFolder: 'playwright-report', open: 'never' }],
  ],
  use: {
    browserName: 'chromium',
    baseURL,
    trace: 'on',
  },
  webServer: {
    command: `node node_modules/expo/bin/cli start --offline --port ${port}`,
    cwd: path.resolve(__dirname, '..'),
    url: baseURL,
    timeout: 180_000,
    reuseExistingServer: false,
    env: {
      CI: '1',
      EXPO_OVERRIDE_METRO_CONFIG: path.join(__dirname, 'metro.config.cjs'),
    },
  },
});
