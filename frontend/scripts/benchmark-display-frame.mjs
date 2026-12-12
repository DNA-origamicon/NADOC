/** Pure display projections; no authored parts or saved geometry. */
import { appendFileSync, readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { performance } from 'node:perf_hooks'
import * as THREE from 'three'
import { createDisplayGeometry } from '../src/scene/display_geometry.js'

const measure = (fn, count) => {
  const samples = []
  for (let i = 0; i < count; i++) { const t = performance.now(); fn(i); samples.push(performance.now() - t) }
  samples.sort((a, b) => a - b)
  return { samples: count, median_ms: samples[Math.floor(count / 2)], p95_ms: samples[Math.floor((count - 1) * .95)], maximum_ms: samples.at(-1) }
}
const measurements = [100, 10000, 100000].map(count => {
  const records = Array.from({ length: count }, (_, i) => ({ helix_id: String(Math.floor(i / 10)),
    bp_index: i % 10, direction: 'FORWARD', backbone_position: [i, 0, 0] }))
  const entries = records.map(nuc => ({ nuc, pos: new THREE.Vector3(...nuc.backbone_position) }))
  const frame = createDisplayGeometry()
  const full = () => { frame.beginGeneration(records); frame.bind(entries) }
  const initialize = measure(full, 3)
  const patch = records.slice(0, 10), bindings = entries.slice(0, 10)
  const local = measure(() => frame.replaceHelices(['0'], patch, bindings), 200)
  if (frame.position(records.at(-1)).x !== count - 1) throw new Error('Unchanged pose lost')
  frame.dispose()
  return { nucleotides: count, changed_nucleotides: 10, full_frame: initialize, indexed_patch: local }
})
const files = ['src/scene/display_geometry.js', 'src/scene/structural_entry_ownership.js', 'src/scene/design_renderer.js']
const report = { stage: '08-indexed-display-frame', timestamp: new Date().toISOString(), node: process.version,
  scope: 'Synthetic CPU display-frame updates; excludes mesh generation, transport, picking and GPU draw',
  source_sha256: Object.fromEntries(files.map(file => [file, createHash('sha256').update(readFileSync(file)).digest('hex')])), measurements }
appendFileSync(process.argv[2], JSON.stringify(report) + '\n')
console.log(JSON.stringify(report, null, 2))
