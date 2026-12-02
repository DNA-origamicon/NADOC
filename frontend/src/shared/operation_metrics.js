/** Bounded local diagnostics. Durations are wall time, never GPU/pixel timing. */
import { recordProcess } from '../perf/process_log.js'
const rows = []
let sequence = 0
export function recordOperationMetric(operation, started, details = {}) {
  const row = { operation, timestamp: new Date().toISOString(), elapsed_ms: performance.now() - started, ...details }
  rows.push(row)
  if (rows.length > 128) rows.shift()
  recordProcess(`assembly-metric:${++sequence}`, { label: operation, kind: 'Assembly performance',
    startedAt: started, durationMs: row.elapsed_ms,
    status: row.status === 'failed' ? 'Failed' : row.status === 'partial' ? 'Partial' : row.status === 'superseded' ? 'Cancelled' : 'Completed',
    detail: JSON.stringify(details) })
  return row
}
export const operationMetrics = {
  snapshot: () => rows.map(row => ({ ...row })),
  clear: () => { rows.length = 0 },
}
if (typeof window !== 'undefined') window.__NADOC_OPERATION_METRICS__ = operationMetrics
