import { defineConfig } from '@playwright/test'
import path from 'node:path'
const root = process.env.NADOC_T_JOIN_E2E_ROOT
if (!root || !path.isAbsolute(root)) throw new Error('Set NADOC_T_JOIN_E2E_ROOT to an isolated temporary directory')
const workspace = path.join(root, 'workspace')
process.env.NADOC_WORKSPACE = workspace
process.env.NADOC_E2E_FRONTEND_PORT = '5297'
export default defineConfig({
  testDir: './e2e', testMatch: process.env.NADOC_T_JOIN_HONEYCOMB === '1' ? 'join_honeycomb.spec.js' : process.env.NADOC_T_JOIN_HOVER_ONLY === '1' ? 'join_hover.spec.js' : 'cluster_join_t.spec.js', workers: 1, retries: 0, timeout: 180000,
  expect: { timeout: 60000 }, outputDir: path.join(root, 'artifacts'), reporter: 'list',
  globalTeardown: './e2e/global-teardown.js',
  use: { baseURL: 'http://127.0.0.1:5297', headless: true, viewport: { width: 1600, height: 1100 }, trace: 'off' },
  webServer: [
    { command: '../.venv/bin/python -m uvicorn tests.cluster_join_t_app:app --app-dir .. --host 127.0.0.1 --port 8197 --lifespan off',
      url: 'http://127.0.0.1:8197/docs', reuseExistingServer: false, timeout: 60000,
      env: { NADOC_WORKSPACE: workspace, NADOC_DISABLE_SESSION_CACHE: '1', NADOC_MD_PLAYBACK_CACHE_DIR: path.join(root, 'md-cache') } },
    { command: 'node node_modules/vite/bin/vite.js --config e2e/join_t_vite.js --host 127.0.0.1 --port 5297 --strictPort',
      url: 'http://127.0.0.1:5297', reuseExistingServer: false, timeout: 30000,
      env: { NADOC_SHARE_AUTOSTART: '0', VITE_API_PORT: '8197' } },
  ],
})
