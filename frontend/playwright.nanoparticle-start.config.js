import base from './playwright.deformation-history.config.js'

process.env.NADOC_E2E_API_BASE='http://127.0.0.1:8004'
export default {...base,testMatch:['nanoparticle_algebraic_start.spec.js'],grep:undefined}
