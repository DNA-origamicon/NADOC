import { defineConfig } from '@playwright/test'
import isolated from './playwright.scrywrite-browser.config.js'
// Scope the common part, project history and viewer cleanup to this isolated server.
process.env.NADOC_WORKSPACE = process.env.SCRYWRITE_TEST_WORKSPACE
process.env.NADOC_E2E_FRONTEND_PORT = process.env.SCRYWRITE_FRONTEND_PORT || '5293'
export default defineConfig({
  globalTeardown: './e2e/global-teardown.js',
  ...isolated,
  testDir: './e2e', testMatch: ['cluster_join*.spec.js', 't_junction_previews.spec.js'],
  outputDir: './test-results',
  reporter: [['list'], ['./e2e/artifact-cleanup-reporter.js']],
  use: { ...isolated.use, headless: true },
})
