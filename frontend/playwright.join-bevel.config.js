import { defineConfig } from '@playwright/test'
import isolated from './playwright.join.config.js'

process.env.NADOC_WORKSPACE = process.env.SCRYWRITE_TEST_WORKSPACE
process.env.NADOC_E2E_FRONTEND_PORT = process.env.SCRYWRITE_FRONTEND_PORT || '5293'

export default defineConfig({
  ...isolated,
  testMatch: 'cluster_join_bevel.spec.js',
  globalTeardown: './e2e/global-teardown.js',
})
