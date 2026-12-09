// Run via scripts/run_deformation_history_e2e.py inside validation_guard.sh.
// Each invocation owns a fresh backend, Vite cache, browser profile and display
// cache. Only the original input bytes are copied into the disposable workspace.
import { defineConfig, devices } from '@playwright/test'
import path from 'node:path'
import { copyFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const frontend = path.dirname(fileURLToPath(import.meta.url))
const root = process.env.NADOC_HISTORY_E2E_ROOT
const source = process.env.NADOC_PART_OPEN_SOURCE
if (process.env.NADOC_VALIDATION_SCOPE !== '1') throw Error('Run through scripts/validation_guard.sh')
if (!root || !path.isAbsolute(root) || !source || !path.isAbsolute(source))
  throw Error('Use the isolated launcher with NADOC_PART_OPEN_SOURCE set to the original part')
copyFileSync(source, path.join(root, 'workspace', path.basename(source)))
export default defineConfig({
  testDir: './e2e', testMatch: 'part_open_cold.spec.js', workers: 1, fullyParallel: false,
  retries: 0, timeout: 180000, globalTimeout: 240000,
  outputDir: path.join(root, 'playwright'), reporter: 'list',
  use: { baseURL: 'http://127.0.0.1:5177', headless: false, channel: 'chromium',
    viewport: { width: 1600, height: 1000 }, screenshot: 'off', trace: 'off', video: 'off' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    { command: 'uv run --no-sync uvicorn server_bootstrap:create_app --factory --host 127.0.0.1 --port 8004',
      cwd: path.resolve(frontend, '..'), url: 'http://127.0.0.1:8004/docs', reuseExistingServer: false, timeout: 60000,
      env: { NADOC_DISABLE_MD_SUPERVISOR: '1', NADOC_RUNPOD_AUTOCONNECT: '0',
        NADOC_DISPLAY_CACHE_DIR: path.join(root, 'cache', 'display') } },
    { command: 'node node_modules/vite/bin/vite.js --configLoader runner --config e2e/smoke_vite.js --host 127.0.0.1 --port 5177 --strictPort',
      cwd: frontend, url: 'http://127.0.0.1:5177', reuseExistingServer: false, timeout: 60000,
      env: { VITE_API_PORT: '8004', NADOC_SMOKE_E2E_ROOT: root, NADOC_SHARE_AUTOSTART: '0',
        NADOC_SHARE_CONTROL_FILE: path.join(root, 'share-control.json') } },
  ],
})
