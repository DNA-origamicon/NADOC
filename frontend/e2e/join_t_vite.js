import base from '../vite.config.js'
import path from 'node:path'
export default { ...base, cacheDir: path.join(process.env.NADOC_T_JOIN_E2E_ROOT, 'vite-cache') }
