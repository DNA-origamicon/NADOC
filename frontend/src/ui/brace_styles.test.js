import { expect, it } from 'vitest'
import { attachmentLocation, braceHosts } from './brace_styles.js'
import { createBraceControls } from './brace_controls.js'
import { isNativeJoinFeature } from './feature_log_panel.js'

it('filters mixed parts by style and keeps the second corner pick at the same apex', () => {
  const pairs = [
    ['a', 'b'],
    ['c', 'd'],
  ]
  const catalog = ['a', 'b', 'c', 'd', 'e', 'f'].map((cluster_id) => ({ cluster_id, eligible: true }))
  const ids = (...args) => braceHosts(catalog, pairs, ...args).map((c) => c.cluster_id)
  expect(ids(null)).toHaveLength(6)
  expect(ids('A')).toEqual(['a', 'b', 'c', 'd'])
  expect(ids('A', 'b')).toEqual(['a'])
  expect(ids('A', 'c')).toEqual(['d'])
  expect(ids('H')).toEqual(['e', 'f'])
  expect(ids('H', 'f')).toEqual(['e'])
  catalog[0].brace_eligible = false
  catalog[4].eligible = false
  expect(ids('A')).toEqual(['c', 'd'])
  expect(ids('H')).toEqual([])
})

it('maps offsets from each apex in either pick order and preserves absolute H locations', () => {
  const left = attachmentLocation({ min_bp: 0, max_bp: 140, apex_bp: 160, away_from_apex: -1 }, true)
  const right = attachmentLocation({ min_bp: 181, max_bp: 320, apex_bp: 160, away_from_apex: 1 }, true)
  expect([right.station(80), left.station(80)]).toEqual([240, 80])
  expect([left.display(78), right.display(242)]).toEqual([82, 82])
  expect([left.min, left.max, right.min, right.max]).toEqual([20, 160, 21, 160])
  const fixed = attachmentLocation({ min_bp: -10, max_bp: 190 }, false)
  expect([fixed.min, fixed.station(86), fixed.display(75)]).toEqual([-10, 86, 75])
})

it('restores an edited brace including manual and automatic turns, and hides geometry on a corner', () => {
  const root = document.createElement('fieldset')
  const controls = createBraceControls(root, () => {})
  const sites = [{ cluster_id: 'left' }, { cluster_id: 'right' }]
  const inputs = {
    length_bp: 172,
    sites: [
      { ...sites[0], angle_deg: 75, quarter_turns: 0 },
      { ...sites[1], angle_deg: 110, quarter_turns: null },
    ],
  }
  controls.reset(false, inputs)
  controls.show(true, false)
  expect(controls.parameters(sites)).toEqual(inputs)
  controls.reset(true)
  controls.show(true, false)
  expect(root.hidden).toBe(true)
  expect(controls.parameters(sites)).toEqual({ sites })
  const params = {
    ...inputs,
    method: 'brace',
    _proof_version: 1,
    bridge_identity_seed: 'seed',
    flexible_choices: {},
  }
  const entry = { op_kind: 'cluster-join', params }
  expect(isNativeJoinFeature(entry)).toBe(true)
  expect(isNativeJoinFeature({ ...entry, suppressed: true })).toBe(false)
  expect(isNativeJoinFeature({ ...entry, params: { ...params, _generator: {} } })).toBe(false)
})
