/** Batch scene mutations without repeatedly submitting intermediate GPU frames.
 * Frame callbacks and controls continue; the last completed canvas stays visible.
 * Each owner releases its own hold, including after failed asynchronous work.
 */
export function createDeferredDraws() {
  const holds = new Set()
  return {
    active: () => holds.size > 0,
    defer() {
      const token = Symbol('scene draw batch')
      holds.add(token)
      return () => holds.delete(token)
    },
  }
}
