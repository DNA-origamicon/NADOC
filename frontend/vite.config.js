import { phaseMiterReviewPlugin } from './phase_miter_review_server.js'
import { resolve } from 'path'
import { fileURLToPath } from 'url'
import { frontendBuildInfo } from './build_info.js'
import { preparedSharePlugin as internetSharePlugin } from './prepared_share_server.js'
import { viewerTestPlugin } from './viewer_test_server.js'

const __dirname = fileURLToPath(new URL('.', import.meta.url))

// Backend the dev server proxies /api → FastAPI to. Defaults to :8000 for normal
// dev; the isolated e2e/smoke run sets VITE_API_PORT so its throwaway Vite (on a
// separate port) proxies to its own throwaway backend, never the user's :8000.
const API_PORT = process.env.VITE_API_PORT || '8000'

export default {
  // Trace mode is lazy-loaded; discovering this dependency after activation would
  // otherwise make Vite reload the editor and discard the in-progress view.
  // Serve the locally patched muxer directly; an older dependency prebundle
  // can otherwise retain upstream's missing WebM BlockDuration implementation.
  optimizeDeps: { include: ['three-gpu-pathtracer', './trace_webgpu/index.js'], exclude: ['three-mesh-bvh/src/workers/GenerateMeshBVHWorker.js', 'mediabunny'] },
  plugins: [phaseMiterReviewPlugin(__dirname), viewerTestPlugin(), internetSharePlugin({ autoStart: process.env.NADOC_SHARE_AUTOSTART !== '0' })],
  define: { __NADOC_BUILD_INFO__: JSON.stringify(frontendBuildInfo(__dirname)) },
  server: {
    // Prepare the editor's module graph when the dev server starts, instead of
    // charging its transform waterfall to the first file opened from welcome.
    warmup: { clientFiles: ['./src/main.js', './src/startup.js'] },
    port: 5173,
    // Tailscale Serve forwards the original MagicDNS Host header. Keep the
    // allowlist narrow so Vite's DNS-rebinding protection remains effective.
    allowedHosts: ['.ts.net'],
    proxy: {
      '/api': {
        target: `http://localhost:${API_PORT}`,
        changeOrigin: true,
      },
      '/ws': {
        target: `ws://localhost:${API_PORT}`,
        ws: true,
      },
    },
  },
  build: {
    outDir: 'dist',
    rollupOptions: {
      input: {
        main:            resolve(__dirname, 'index.html'),
        record:          resolve(__dirname, 'record.html'),
        viewer:          resolve(__dirname, 'viewer.html'),
        'cadnano-editor': resolve(__dirname, 'cadnano-editor.html'),
        'strand-anim':    resolve(__dirname, 'strand-anim.html'),
      },
    },
  },
}
