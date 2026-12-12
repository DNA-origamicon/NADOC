// Isolated acceptance benchmark; never reuses the user's running backend.
import base from './playwright.deformation-history.config.js'
export default {
  ...base,
  testMatch: ['nanoparticle_attachment_latency.spec.js'],
  grep: undefined,
  timeout: 240000,
  globalTimeout: 300000,
  webServer: base.webServer.map(server => ({...server,
    command: server.command.replace('e2e/deformation_history_vite.js', 'e2e/attachment_latency_vite.js')})),
  use: { ...base.use, headless: false, channel: 'chromium', viewport: { width: 1500, height: 1000 },
    launchOptions: { args: ['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=gl'] } },
}
