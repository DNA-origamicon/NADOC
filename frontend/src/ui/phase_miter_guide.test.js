import { expect, it } from 'vitest'
import { phaseMiterGuide } from './phase_miter_guide.js'

const bundle = {
  lattice_type: 'SQUARE',
  helices: [0, 1].map(i => ({ id: String(i), axis_start: { x: 1, y: i * 2.25, z: 0 },
    axis_end: { x: 1, y: i * 2.25, z: 100 } })),
}
const cluster = { helix_ids: ['0', '1'] }
const params = { positionBp: 100, angleDeg: 90, directionDeg: 0 }
it('keeps the outside pivot fixed and intersects both arm axes at the bisector', () => {
  const before = structuredClone(bundle)
  const { cuts } = phaseMiterGuide(bundle, cluster, params)
  expect(cuts[0].incoming_nm[2]).toBeCloseTo(33.4)
  expect(cuts[1].incoming_nm[2]).toBeCloseTo(31.15)
  expect(cuts[1].outgoing_path_nm[1][2]).toBeCloseTo(31.15)
  expect(cuts[1].outgoing_path_nm[1][1]).toBeCloseTo(66.6)
  expect(bundle).toEqual(before)
  const reverse = phaseMiterGuide(bundle, cluster, { ...params, directionDeg: 180 })
  expect(reverse.cuts[1].incoming_nm[2]).toBeCloseTo(33.4)
})
it('declines unsupported cases instead of showing a stale or truncated guide', () => {
  for (const options of [{ angleDeg: 87 }, { positionBp: 1 }, { angleDeg: 155 }])
    expect(() => phaseMiterGuide(bundle, cluster, { ...params, ...options })).toThrow()
  expect(() => phaseMiterGuide({ ...bundle, lattice_type: 'OTHER' }, cluster, params)).toThrow(/square/)
  expect(() => phaseMiterGuide(bundle, { ...cluster, translation: [1, 0, 0] }, params)).toThrow()
})

it('uses the exact reference phase and omits the trim overlay on a phase mismatch', async () => {
  const { vi } = await import('vitest')
  const table = new Uint8Array(960 * 64).fill(4)
  const key = 64 * (32 * (90 / 5 - 1) + 7)
  table[key] = 2
  vi.stubGlobal('__PHASE_MITER_CUTS__', Buffer.from(table).toString('base64'))
  const axes = Array.from({ length: 64 }, (_, i) => {
    const r = i >> 3, c = i % 8, parity = (r + c) % 2
    return { id: String(i), grid_pos: [r, c], bp_start: 0, length_bp: 513,
      axis_start: { x: c * 2.25, y: r * 2.25, z: 0 }, axis_end: { x: c * 2.25, y: r * 2.25, z: 171.342 },
      direction: parity ? 'REVERSE' : 'FORWARD', twist_per_bp_rad: 3 * Math.PI / 16,
      phase_offset: parity ? 4.777838827334477 : 5.301437602932776 }
  })
  const guide = positionBp => phaseMiterGuide({ ...bundle, helices: axes },
    { helix_ids: axes.map(h => h.id) }, { ...params, positionBp })
  try {
    expect(guide(263).cuts[0].incoming_nm[2]).toBeCloseTo(261 * .334)
    expect(guide(264).cuts[0].incoming_nm[2]).toBeCloseTo(260 * .334)
    expect(guide(231).cuts[0].incoming_nm[2]).toBeCloseTo(229 * .334)
    const shifted = axes.filter(h => [0, 1, 16, 63].includes(+h.id)).map(h => {
      const [ri, ci] = h.grid_pos
      const r = ri - 3, c = ci + 11
      const point = z => ({ x: 2.25 * c, y: 2.25 * r, z })
      return { ...h, grid_pos: [r, c], axis_start: point(0), axis_end: point(171.342) }
    })
    const sparse = () => phaseMiterGuide({ ...bundle, helices: shifted },
      { helix_ids: shifted.map(h => h.id) }, { ...params, positionBp: 71 })
    expect(sparse().trim.map(t => t.fixed)).toEqual([2, 4, 4, 4])
    expect(sparse().cuts[0].incoming_nm[2]).toBeCloseTo(69 * .334)
    shifted[3].grid_pos[0]++
    expect(sparse().trim).toBeNull()
    axes[0].phase_offset += .05
    expect(guide(263).trim).toBeNull()
  } finally { vi.unstubAllGlobals() }
})

it('uses exact deep records and rejects an unverified neighbor in a two-helix control', async () => {
  const { vi } = await import('vitest')
  const depth = (await import('../../../backend/core/data/phase_miter_depth_v1.json')).default
  vi.stubGlobal('__PHASE_MITER_DEPTH__', depth)
  vi.stubGlobal('__PHASE_MITER_CUTS__', Buffer.from(new Uint8Array(960 * 64).fill(3)).toString('base64'))
  try {
    const run = (rows, bp, angle = 90) => {
      const axes = rows.map(r => ({ id: String(r), grid_pos: [r, 0], bp_start: 0, length_bp: 863,
        axis_start: { x: 0, y: r * 2.25, z: 0 }, axis_end: { x: 0, y: r * 2.25, z: 863 * .334 },
        direction: r % 2 ? 'REVERSE' : 'FORWARD', twist_per_bp_rad: 3 * Math.PI / 16,
        phase_offset: r % 2 ? 4.777838827334477 : 5.301437602932776 }))
      return phaseMiterGuide({ ...bundle, helices: axes }, { helix_ids: axes.map(h => h.id) },
        { ...params, positionBp: bp, angleDeg: angle })
    }
    expect(run([0, 15], 171).trim[1].fixed).toBe(depth['90/11/15/1'][0])
    expect(run([0, 7, 15], 171).trim).toBeNull()
    expect(run([0, 7, 15], 160).trim).toHaveLength(3)
    expect(run([0, 15], 431, 150).trim).toHaveLength(2)
    expect(run([0, 15], 430, 150).trim).toBeNull()
    expect(run([0, 16], 431, 150).trim).toBeNull()
  } finally { vi.unstubAllGlobals() }
})

it('uses absolute bp positions when an arm has loop or skip marks', () => {
  const source = structuredClone(bundle)
  source.helices[1].loop_skips = [{ bp_index: 20, delta: 2 }, { bp_index: 130, delta: -1 }]
  expect(phaseMiterGuide(source, cluster, params).cuts).toEqual(phaseMiterGuide(bundle, cluster, params).cuts)
})

it('reads production honeycomb trims beyond 255 bp, retaining the stagger on a sparse outer row', async () => {
  const { vi } = await import('vitest')
  const { phaseMiterReviewPlugin } = await import('../../phase_miter_review_server.js')
  const plugin = phaseMiterReviewPlugin(process.cwd())
  const { define } = plugin.config({}, { command: 'build' })
  vi.stubGlobal('__PHASE_MITER_HC_CUTS__', JSON.parse(define.__PHASE_MITER_HC_CUTS__))
  try {
    const axes = [[-3, 4], [4, 3]].map(([r, c], i) => {
      const point = z => ({ x: c * 1.125 * Math.sqrt(3), y: 3.375 * r + 1.125, z })
      return { id: String(i), grid_pos: [r, c], bp_start: 0, length_bp: 673,
        axis_start: point(0), axis_end: point(673 * .334), direction: 'REVERSE',
        twist_per_bp_rad: 4 * Math.PI / 21, phase_offset: 77.15 * Math.PI / 180 }
    })
    const run = positionBp => phaseMiterGuide({ lattice_type: 'HONEYCOMB', helices: axes },
      cluster, { ...params, angleDeg: 150, positionBp })
    const ref = run(326)
    expect(ref.span).toBe(8)
    expect(ref.anchor_nm).toEqual([axes[0].axis_start.x, -3 * 3.375, expect.closeTo(326 * .334, 10)])
    expect(ref.trim[1]).toMatchObject({ fixed: 287, moving: 288 })
    expect(ref.cuts[1].incoming_nm[2]).toBeCloseTo((326 - 287) * .334)
    expect(ref.cuts[0].incoming_path_nm[2][2]).toBeCloseTo(326 * .334 - 1.125 * Math.tan(75 * Math.PI / 180))
    expect(run(305).trim).toEqual(ref.trim)
    expect(() => run(263)).toThrow(/length/i)
    axes[0].phase_offset += .01
    expect(run(326).trim).toBeNull()
  } finally { vi.unstubAllGlobals() }
})

it('keeps eight native rows eligible across the full square diagonal', () => {
  const helices = Array.from({ length: 64 }, (_, i) => {
    const r = i >> 3, c = i % 8
    const point = z => ({ x: c * 2.25, y: r * 2.25, z })
    return { id: String(i), grid_pos: [r, c], axis_start: point(0), axis_end: point(673 * .334) }
  })
  const guide = phaseMiterGuide({ ...bundle, helices }, { helix_ids: helices.map(h => h.id) },
    { ...params, directionDeg: 45, positionBp: 336 })
  expect(guide.span).toBe(8)
  expect(guide.continuous).toBe(true)
  expect(guide.cuts[7].incoming_nm[2]).toBeCloseTo(336 * .334)
  expect(guide.cuts[56].incoming_nm[2]).toBeCloseTo(336 * .334 - 7 * 2.25 * Math.SQRT2)
})

it('projects guide setbacks at the exact fractional azimuth', () => {
  const directionDeg = 21.718294
  const guide = phaseMiterGuide(bundle, cluster, { ...params, directionDeg })
  expect(guide.cuts[1].incoming_nm[2]).toBeCloseTo(33.4 - 2.25 * Math.cos(directionDeg * Math.PI / 180), 10)
  for (const bad of [NaN, Infinity, -0.1, 360])
    expect(() => phaseMiterGuide(bundle, cluster, { ...params, directionDeg: bad })).toThrow(/direction/)
})

it('marks the outside hinge at the selected bp, independently of helix order and setback', () => {
  const helices = [3, 5, 4].map(c => ({ id: String(c), grid_pos: [0, c],
    axis_start: { x: c * 2.25, y: 0, z: 0 }, axis_end: { x: c * 2.25, y: 0, z: 100 } }))
  const run = directionDeg => phaseMiterGuide({ ...bundle, helices }, { helix_ids: ['3', '4', '5'] },
    { ...params, angleDeg: 87.25, positionBp: 81, directionDeg })
  expect(run(0).anchor_nm).toEqual([9, 0, 81 * .334])
  const directed = run(32.5)
  expect(directed.anchor_nm).toEqual([11.25, 0, 81 * .334])
  expect(directed.center_nm[2]).toBeLessThan(directed.anchor_nm[2])
  helices.reverse()
  expect(run(0).anchor_nm).toEqual([9, 0, 81 * .334])
  expect(run(212.5).anchor_nm).toEqual([6.75, 0, 81 * .334])
})

it('transports the plane and anchor with the fitted frame on a twisted bundle', () => {
  const source = { ...bundle, deformations: [{ type: 'twist' }] }
  const rest = phaseMiterGuide(bundle, cluster, params)
  const pose = { rotation: [[0, -1, 0], [1, 0, 0], [0, 0, 1]], offset: [5, -2, 3] }
  const actual = phaseMiterGuide(source, cluster, params, pose)
  const point = ([x, y, z]) => [5 - y, x - 2, z + 3]
  expect(actual.anchor_nm).toEqual(point(rest.anchor_nm))
  expect(actual.center_nm).toEqual(point(rest.center_nm))
  expect(actual.plane_normal).toEqual([-rest.plane_normal[1], rest.plane_normal[0], rest.plane_normal[2]])
  expect(actual.cuts[0].incoming_nm).toEqual(point(rest.cuts[0].incoming_nm))
})
