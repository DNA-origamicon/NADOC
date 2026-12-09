/** Real keyboard input through a completed browser frame, never a forced render. */
export async function measureFeatureDeletion(page) {
  await page.evaluate(() => {
    const commands = () => window.__nadocTest.store.getState().currentDesign.feature_log
      .reduce((sum, row) => sum + (row.children?.length || 1), 0)
    window.__featureDeleteMeasure = { started: null, done: null, stages: null }
    document.addEventListener('keydown', event => {
      if (event.key !== 'Delete') return
      const measure = window.__featureDeleteMeasure, count = commands()
      measure.started = performance.now()
      const poll = () => {
        if (commands() < count) requestAnimationFrame(() => { measure.done = performance.now() - measure.started })
        else requestAnimationFrame(poll)
      }
      requestAnimationFrame(poll)
    }, { once: true, capture: true })
    if (!window.__featureDeleteFetch) {
      window.__featureDeleteFetch = window.fetch
      window.fetch = async (...args) => {
        const response = await window.__featureDeleteFetch(...args)
        if (String(args[0]).includes('/features/delete-selected')) {
          const json = response.json.bind(response)
          response.json = async () => {
            const data = await json(), measure = window.__featureDeleteMeasure
            measure.stages = data.feature_edit_timing
            measure.kind = data.geometry_update_kind
            measure.helices = data.changed_helix_ids?.length ?? 0
            return data
          }
        }
        return response
      }
    }
  })
  const response = page.waitForResponse(r => r.url().includes('/features/delete-selected'), { timeout: 120000 })
  const start = performance.now()
  await page.keyboard.press('Delete')
  if (!(await response).ok()) throw new Error('Feature deletion HTTP failure')
  await page.waitForFunction(() => window.__featureDeleteMeasure.done !== null, null, { timeout: 60000 })
  return { wallMs: performance.now() - start, ...await page.evaluate(() => ({
    ...window.__featureDeleteMeasure, traces: window.__nadocOperationTimings?.slice(-1),
  })) }
}
