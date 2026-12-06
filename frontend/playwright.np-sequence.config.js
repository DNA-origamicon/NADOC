import base from './playwright.deformation-history.config.js'
process.env.NADOC_E2E_API_BASE = 'http://127.0.0.1:8004'
export default { ...base, testMatch: ['nanoparticle_generated_binding.spec.js'] }
