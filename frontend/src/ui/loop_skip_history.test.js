import { describe, it, expect, vi } from 'vitest'
import { checkedLoopSkipFeature, showLoopSkipAlreadyChecked } from './loop_skip_history.js'

const check = () => ({ feature_type: 'snapshot', op_kind: 'apply-loop-skips' })
const minor = op_subtype => ({ feature_type: 'minor', op_subtype })
const routing = (...children) => ({ feature_type: 'routing-cluster', children })
const design = (...feature_log) => ({ feature_log })

describe('loop/skip history preflight', () => {
  it('requires a real check and reports the visible F number, not its label', () => {
    expect(checkedLoopSkipFeature(null)).toBeNull()
    expect(checkedLoopSkipFeature(design({ label: 'Add loops/skips' }))).toBeNull()
    expect(checkedLoopSkipFeature(design({}, check()))).toBe(2)
    expect(checkedLoopSkipFeature(design(check(), check()))).toBe(2)
  })

  it.each(['loop-skip-clear-all', 'loop-skip-insert', 'nick', 'crossover-place',
    'helix-extend', 'strands-reference', 'future-operation'])('invalidates after %s', kind => {
    expect(checkedLoopSkipFeature(design(check(), routing(minor(kind))))).toBeNull()
  })

  it.each([{ feature_type: 'deformation' }, { feature_type: 'cluster_op' },
    { feature_type: 'snapshot', op_kind: 'full-autostaple' },
    { feature_type: 'snapshot', op_kind: 'future-operation' }])('invalidates geometry or unknown feature %j', entry => {
    expect(checkedLoopSkipFeature(design(check(), entry))).toBeNull()
  })

  it('allows color, labels, notes and sequence assignment without decoding snapshots', () => {
    const entry = check()
    Object.defineProperty(entry, 'post_state_gz_b64', { get() { throw Error('Snapshot accessed') } })
    const d = design(entry, routing(minor('helix-label'), minor('strands-color-bulk'),
      { ...minor('strand-patch'), params: { strand_id: 's', notes: 'hello' } }),
    { feature_type: 'snapshot', op_kind: 'assign-staple-sequences' })
    Object.defineProperty(d, 'helices', { get() { throw Error('Geometry accessed') } })
    expect(checkedLoopSkipFeature(d)).toBe(1)
    d.feature_log[1].children.push({ ...minor('strand-patch'), params: { domains: [] } })
    expect(checkedLoopSkipFeature(d)).toBeNull()
  })

  it('honors undo, redo, suppressed rows and partially sought routing clusters', () => {
    const d = design(check(), routing(minor('helix-label'), minor('nick')), check())
    expect(checkedLoopSkipFeature(d)).toBe(3)
    d.feature_log_cursor = 1
    expect(checkedLoopSkipFeature(d)).toBeNull()
    d.feature_log_sub_cursor = 0
    expect(checkedLoopSkipFeature(d)).toBe(1)
    d.feature_log_sub_cursor = -1
    expect(checkedLoopSkipFeature(d)).toBeNull()
    d.feature_log[1].children[1].suppressed = true
    expect(checkedLoopSkipFeature(d)).toBe(1)
    d.feature_log[0].suppressed = true
    expect(checkedLoopSkipFeature(d)).toBeNull()
  })

  it('shows the exact popup synchronously only when no further check is needed', () => {
    const popup = vi.fn()
    expect(showLoopSkipAlreadyChecked(design(check()), popup)).toBe(true)
    expect(popup).toHaveBeenCalledWith(expect.objectContaining({
      message: 'no new geometry requires loops and skips. Feature log already has loops and skips checks at F[1]',
      choices: [{ label: 'OK', value: true }],
    }))
    expect(showLoopSkipAlreadyChecked(design(), popup)).toBe(false)
    expect(popup).toHaveBeenCalledTimes(1)
  })

  it('checks a 100,000-entry suffix in less than 100 ms without geometry work', () => {
    const d = design(check())
    for (let i = 0; i < 100_000; ++i) d.feature_log.push(routing(minor('helix-label')))
    const start = performance.now()
    expect(checkedLoopSkipFeature(d)).toBe(1)
    const elapsed = performance.now() - start
    console.info(`Loop/skip history: 100,001 entries in ${elapsed.toFixed(2)} ms`)
    expect(elapsed).toBeLessThan(100)
  })
})
