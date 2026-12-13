import base from './playwright.deformation-history.config.js'

// The shared launcher owns workspace, browser profiles, logs and cleanup.
process.env.NADOC_E2E_API_BASE='http://127.0.0.1:8004'
export default {...base,testMatch:['nanoparticle_move_corona.spec.js'],grep:undefined}
