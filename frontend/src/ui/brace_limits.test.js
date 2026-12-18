import { expect, it } from 'vitest'
import { braceAngleLimit } from './brace_limits.js'
import { createBraceControls } from './brace_controls.js'
import { phaseAngleRange } from './join_angle.js'

const cells = Array.from({ length: 32 }, (_, i) => [Math.floor(i / 4), i % 4])
const host = { cluster_id: 'arm', lattice_type: 'SQUARE', min_bp: 0, max_bp: 128 }
const site = { cluster_id: 'arm', side_face: 'row+', attachment_bp: 28, quarter_turns: 0, angle_deg: 60 }
const check = { corner_depth: 1, stock_bp: 689 }

it('uses Join bounds for each station and marks only a host-limited angle', () => {
  const near = braceAngleLimit(host, site, cells, 0, null, check)
  const far = braceAngleLimit(host, { ...site, attachment_bp: 100 }, cells, 1, null, check)
  expect(near.range[0]).toBeGreaterThan(60)
  expect(near.range[0] + far.range[1]).toBeCloseTo(180)
  expect(near.locationError).toBe(true)
  expect(far.locationError).toBe(false)
  const short = braceAngleLimit(host, { ...site, attachment_bp: 64, angle_deg: 10 }, cells, 0, 38, check)
  expect(short.range[0]).toBeGreaterThan(10)
  expect(short.locationError).toBe(false)
  const rotated = braceAngleLimit(host, { ...site, quarter_turns: 1 }, cells, 0, null, check)
  expect(rotated.range[0]).toBeLessThan(near.range[0])
})

it('maps the return partners at the far end in painted cell order', () => {
  const arm = { ...host, max_bp: 700 }
  const bp = { ...site, attachment_bp: 350 }
  const frame = cells.map(([r, c], i) => ({
    helix_id: String(i),
    start: [2.25 * c, 2.25 * r, 0],
    last_returns: { end: {} },
  }))
  const last_returns = cells.map((_, i) => ({ [i ^ 1]: i >= 24 ? 48 : 76 }))
  frame.forEach((axis, i) => {
    axis.last_returns.end = last_returns[i]
  })
  const stem = {
    cluster_id: 'stem',
    min_bp: 0,
    max_bp: 80,
    display_frame: { axes: frame, axis: [0, 0, 1], row: [0, 1, 0] },
  }
  const expected = phaseAngleRange(
    [arm, stem],
    { cluster_id: 'stem', face_id: 'end' },
    { ...bp, corner_depth: 1 },
    bp
  )
  const far = braceAngleLimit(arm, bp, cells, 1, 81, { corner_depth: 1, stock_bp: 81, last_returns })
  expect(far.range).toEqual(expected)
  expect(far.range[0]).toBeGreaterThan(braceAngleLimit(arm, bp, cells, 1, 81, check).range[0])
})

it('updates both range controls independently and restores Auto after changing length', () => {
  const root = document.createElement('fieldset')
  const controls = createBraceControls(root, () => {})
  controls.reset(false)
  controls.show(true, false)
  const items = [site, { ...site, attachment_bp: 100 }]
  controls.limits([host, host], items, cells, [check, check])
  const fixed = root.querySelector('#brace-slider-0')
  const moving = root.querySelector('#brace-slider-1')
  expect(+fixed.min).toBeGreaterThan(+moving.min)
  expect(+fixed.max).toBeGreaterThan(+moving.max)
  expect(fixed.min).toBe(root.querySelector('#brace-angle-0').min)
  expect(fixed.title).toContain(fixed.min)
  const old = moving.max
  items[0] = { ...site, attachment_bp: 64 }
  controls.limits([host, host], items, cells)
  expect(moving.max).toBe(old)
  const bp = root.querySelector('#brace-length')
  bp.value = '40'
  controls.limits([host, host], items, cells, [{ ...check, stock_bp: 40 }, check])
  const short = +fixed.min
  bp.value = ''
  controls.limits([host, host], items, cells, [check, check])
  expect(+fixed.min).toBeLessThan(short)
})

it('projects honeycomb half layers on the selected host face', () => {
  const hc = {
    ...host,
    lattice_type: 'HONEYCOMB',
    faces: [{ id: 'hc-6', normal: [0, 1, 0] }],
    display_frame: {
      axes: cells.map(([r, c]) => ({ start: [c * Math.sqrt(3) * 1.125, (3 * r + ((r + c) % 2)) * 1.125, 0] })),
    },
  }
  const limit = (attachment_bp) =>
    braceAngleLimit(
      hc,
      { ...site, attachment_bp, side_face: 'hc-6', corner_depth: 1.5 },
      cells.slice(0, 16),
      0,
      129
    ).range
  expect(limit(25)[0]).toBeGreaterThan(limit(64)[0])
  expect(limit(25)[0] + limit(103)[1]).toBeCloseTo(180)
})

it('keeps signed azimuth independent at each end and restores it on edit', () => {
  const root = document.createElement('fieldset')
  const modes = []
  const controls = createBraceControls(root, mode => modes.push(mode))
  const sites = [site, { ...site, attachment_bp: 100 }]
  controls.reset(false)
  controls.show(true, false)
  const turns = () => controls.parameters(sites).sites.map(s => s.azimuth_deg)
  expect(turns()).toEqual([undefined, undefined])
  const a = root.querySelector('#brace-azimuth-0')
  const b = root.querySelector('#brace-azimuth-1-slider')
  a.value = '15.375'
  a.dispatchEvent(new Event('input'))
  b.value = '-10.5'
  b.dispatchEvent(new Event('input'))
  b.dispatchEvent(new Event('change'))
  expect(modes.slice(-2)).toEqual(['drag', 'release'])
  expect(turns()).toEqual([15.375, -10.5])
  const saved = controls.parameters(sites)
  a.value = '181'
  a.dispatchEvent(new Event('input'))
  expect(controls.valid()).toBe(false)
  controls.reset(false, saved)
  expect(controls.valid()).toBe(true)
  expect(a.value).toBe('15.375')
  expect(b.value).toBe('-10.5')
  expect(braceAngleLimit(host, {...site, azimuth_deg: 12}, cells, 0, null, check).range).toEqual([5,175])
  controls.reset(true)
  controls.show(true, false)
  expect(root.hidden).toBe(true)
  expect(turns()).toEqual([undefined, undefined])
})
