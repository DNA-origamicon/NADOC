import base from './playwright.join-t.config.js'
export default {
  ...base,
  testMatch: 'corner_status.spec.js',
  timeout: 180000,
  webServer: [
    { ...base.webServer[0], command: '../.venv/bin/python -m uvicorn tests.corner_status_app:app --app-dir .. --host 127.0.0.1 --port 8197 --lifespan off' },
    base.webServer[1],
  ],
}
