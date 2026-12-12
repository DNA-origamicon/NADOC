import { defineConfig, devices } from '@playwright/test'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const frontend = path.dirname(fileURLToPath(import.meta.url))
const root = process.env.NADOC_HISTORY_E2E_ROOT
if (!root || !path.isAbsolute(root)) throw new Error('Use scripts/run_deformation_history_e2e.py')
export default defineConfig({
  testDir: './e2e', testMatch: process.env.NADOC_HISTORY_E2E_ASSETS === '1' ? ['asset_history.spec.js'] : process.env.NADOC_HISTORY_E2E_REPAIR === '1' ? ['core_repair.spec.js'] : process.env.NADOC_HISTORY_E2E_CONNECTIONS === '1' ? ['connection_history.spec.js', 'nanoparticle_history.spec.js'] : process.env.NADOC_HISTORY_E2E_TRANSFORMS === '1' ? ['transform_history.spec.js'] : process.env.NADOC_HISTORY_E2E_SEALED === '1' ? ['sealed_history.spec.js'] : ['nanoparticle_generated_binding.spec.js', 'linear_pattern_selections.spec.js', 'feature_seek_representation.spec.js', 'deformation_history.spec.js', 'bend_release.spec.js', 'overhang_locations_bend.spec.js', 'selection_dimensions.spec.js', 'sweep_history.spec.js', 'extrude_history.spec.js', 'routing_history.spec.js', 'bend_preview_latency.spec.js', 'unpair_move.spec.js', 'cluster_history.spec.js', 'scadnano_import.spec.js', 'nanoparticle_history.spec.js', 'dna_pdb_import.spec.js', 'protein_import_history.spec.js'],
  ...(process.env.NADOC_HISTORY_E2E_BIGO_CONTEXT === '1' ? { testMatch: ['bigo_context_benchmark.spec.js'] } : {}),
  ...(process.env.NADOC_HISTORY_E2E_CONTEXT === '1' ? { testMatch: ['assembly_edit_context.spec.js'] } : {}),
  ...(process.env.NADOC_HISTORY_E2E_EM === '1' ? { testMatch: ['em_analysis.spec.js'] } : {}),
  ...(process.env.NADOC_HISTORY_E2E_ASSEMBLY === '1' ? { testMatch: ['assembly_history_contract.spec.js', 'assembly_input_editors.spec.js', 'assembly_atom_colors.spec.js'] } : {}),
  ...(process.env.NADOC_HISTORY_E2E_ASSEMBLY_REFRESH === '1' ? { testMatch: ['assembly_refresh_metrics.spec.js'] } : {}),
  ...(process.env.NADOC_HISTORY_E2E_BEVEL === '1' ? { testMatch: ['bevel.spec.js'] } : {}),
  ...(process.env.NADOC_HISTORY_E2E_CORNER_FIT === '1' ? { testMatch: ['corner_fast_fit.spec.js'] } : {}),
  ...(process.env.NADOC_HISTORY_E2E_CORNER_SCAFFOLD === '1' ? { testMatch: ['corner_scaffold.spec.js'] } : {}),
  ...(process.env.NADOC_HISTORY_E2E_CORNER_SCORE === '1' ? { testMatch: ['corner_score.spec.js'] } : {}),
  ...(process.env.NADOC_HISTORY_E2E_CORNER_PROGRESS === '1' ? { testMatch: ['corner_progress.spec.js'] } : {}),
  ...(process.env.NADOC_HISTORY_E2E_SQUARE_UNITS === '1' ? { testMatch: ['square_corner_units.spec.js'] } : {}),
  ...(process.env.NADOC_HISTORY_E2E_DISPLAY_CACHE === '1' ? { testMatch: ['display_cache.spec.js'] } : {}),
  grep: process.env.NADOC_HISTORY_E2E_GREP ? new RegExp(process.env.NADOC_HISTORY_E2E_GREP) : undefined,
  workers: 1, fullyParallel: false, retries: 0, timeout: 60000,
  outputDir: path.join(root, 'playwright'), reporter: 'list',
  use: { baseURL: 'http://127.0.0.1:5177', headless: true, screenshot: 'off', trace: 'off', video: 'off' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    { command: 'uv run --no-sync uvicorn tests.deformation_history_app:create_app --factory --host 127.0.0.1 --port 8004',
      cwd: path.resolve(frontend, '..'), url: 'http://127.0.0.1:8004/docs', reuseExistingServer: false, timeout: 30000 },
    { command: 'node node_modules/vite/bin/vite.js --configLoader runner --config e2e/deformation_history_vite.js --host 127.0.0.1 --port 5177 --strictPort',
      cwd: frontend, env: { VITE_API_PORT: '8004', NADOC_SHARE_AUTOSTART: '0' },
      url: 'http://127.0.0.1:5177', reuseExistingServer: false, timeout: 30000 },
  ],
})
