import {defineConfig} from '@playwright/test'
import base from './playwright.join-t.config.js'

export default defineConfig({
  ...base,
  testMatch:'join_direction_feedback.spec.js',
  timeout:120000,
  webServer:[{
    ...base.webServer[0],
    command:'../.venv/bin/python -m uvicorn tests.join_direction_feedback_app:app --app-dir .. --host 127.0.0.1 --port 8197 --lifespan off',
    env:{...base.webServer[0].env, NADOC_DISABLE_MD_SUPERVISOR:'1', NADOC_RUNPOD_AUTOCONNECT:'0'},
  },base.webServer[1]],
})
