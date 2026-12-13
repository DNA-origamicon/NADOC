import { existsSync, readFileSync } from 'node:fs'
import { readFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { resolve } from 'node:path'

/** Ship only the trim counts to the client. The comparison remains dev-only. */
export function phaseMiterReviewPlugin(root) {
  const path = resolve(root, '../.development-artifacts/sq8-equations-20261213/reach/offsets/sequence/release/review.html')
  return {
    name: 'nadoc-phase-miter-review',
    config(_, { command }) {
      const data = readFileSync(resolve(root, '../backend/core/data/phase_miter_v1.bin'))
      if (createHash('sha256').update(data).digest('hex') !== '6f4db082d1a6607226cd6a391ad420fbd47fc37ad3e45e90979479205ee19e4c')
        throw Error('Invalid Phase-Aware Miter v1 table')
      const start = 8 * (6 + 4 * 32 * 4 * 66 + 8 * 66 + 4)
      const counts = Buffer.alloc(960 * 64)
      for (let i = 0; i < counts.length; i++) counts[i] = data.readDoubleLE(start + 8 * i)
      const guide = counts.toString('base64')
      const honeycomb = readFileSync(resolve(root, '../backend/core/data/phase_miter_hc_v1.bin'))
      if (createHash('sha256').update(honeycomb).digest('hex') !== '3ccc5dcac72bd9bb5b6aba1b7c6ddab5da44c11e83b3e698d0cdc32377a00398')
        throw Error('Invalid honeycomb Phase-Aware Miter v1 table')
      // The first section after the magic contains unsigned 16-bit setbacks and lengths.
      const hcCuts = honeycomb.subarray(8, 8 + 630 * 64 * 2).toString('base64')
      const depthData = readFileSync(resolve(root, '../backend/core/data/phase_miter_depth_v1.json'))
      if (createHash('sha256').update(depthData).digest('hex') !== '22531b3b3c5d82c1ca105b20ead28993581ec355a452e7ea8e2daecd919cdf6f')
        throw Error('Invalid miter depth corrections')
      const depthCuts = Object.fromEntries(Object.entries(JSON.parse(depthData)).map(([key, entry]) => [key, entry.slice(0, 4)]))
      return { define: {
        __PHASE_MITER_REVIEW__: JSON.stringify(command === 'serve' && existsSync(path)),
        __PHASE_MITER_HC_CUTS__: JSON.stringify(hcCuts),
        __PHASE_MITER_CUTS__: JSON.stringify(guide),
        __PHASE_MITER_DEPTH__: JSON.stringify(depthCuts),
      } }
    },
    configureServer(server) {
      server.middlewares.use(async (req, res, next) => {
        if (req.url !== '/__phase-miter/') return next()
        if (req.method !== 'GET' || !['::1', '127.0.0.1', '::ffff:127.0.0.1'].includes(req.socket.remoteAddress)
            || !/^(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$/.test(req.headers.host ?? '')) {
          res.writeHead(403).end()
          return
        }
        try {
          const data = await readFile(path)
          if (createHash('sha256').update(data).digest('hex') !== '8f7839ea0f15cf927e4534dd6c15c8f928829a6f7c913aa59ee6ca210e2ff6b5') throw Error()
          res.setHeader('Cache-Control', 'no-store')
          res.setHeader('Content-Security-Policy', "sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'self'")
          res.setHeader('Content-Type', 'text/html; charset=UTF-8')
          res.end(data)
        } catch {
          res.writeHead(404, { 'Content-Type': 'text/plain; charset=UTF-8' })
          res.end('Verified 8×8 comparison unavailable.')
        }
      })
    },
  }
}
