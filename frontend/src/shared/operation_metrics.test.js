import { describe, it, expect } from 'vitest'
import { operationMetrics, recordOperationMetric } from './operation_metrics.js'

describe('local operation metrics', () => {
  it('bounds retention and returns detached rows', () => {
    operationMetrics.clear()
    for (let i = 0; i < 140; i++) recordOperationMetric('test', performance.now(), { sources: i })
    const rows = operationMetrics.snapshot()
    expect(rows).toHaveLength(128)
    expect(rows[0].sources).toBe(12)
    rows[0].sources = -1
    expect(operationMetrics.snapshot()[0].sources).toBe(12)
    expect(rows[0].elapsed_ms).toBeGreaterThanOrEqual(0)
    operationMetrics.clear()
  })
})
