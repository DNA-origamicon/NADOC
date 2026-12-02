import { describe, it, expect } from 'vitest'
import { requiresRevertJob } from './history_revert_job.js'

describe('numerical revert routing', () => {
  it('examines only retained commands, including partial clusters', () => {
    const fit = { params: { engine: { id: 'fit' } } }
    const design = { recipe_root: {}, feature_log: [{}, fit, {}] }
    expect(requiresRevertJob(design, 1)).toBe(false)
    expect(requiresRevertJob(design, 2)).toBe(true)
    const clustered = { recipe_root: {}, feature_log: [{ feature_type: 'routing-cluster', children: [{}, fit, {}] }] }
    expect(requiresRevertJob(clustered, 0, 1)).toBe(false)
    expect(requiresRevertJob(clustered, 0, 2)).toBe(true)
  })
  it('includes saved application pins but preserves rootless recovery', () => {
    const feature_log = [{ params: { placement_engine: {} } }, {}]
    expect(requiresRevertJob({ recipe_root: {}, feature_log }, 1)).toBe(true)
    expect(requiresRevertJob({ feature_log }, 1)).toBe(false)
  })
})
