import base from './playwright.join-t.config.js'
export default {
  ...base,
  testMatch: 'fine_routing_latency.spec.js',
  timeout: 600000,
  webServer: [
    { ...base.webServer[0], command: '../.venv/bin/python -m uvicorn tests.fine_routing_app:app --app-dir .. --host 127.0.0.1 --port 8197 --lifespan off' },
    base.webServer[1],
  ],
}
