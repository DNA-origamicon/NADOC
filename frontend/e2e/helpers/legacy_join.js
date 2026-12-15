import { expect } from '@playwright/test'

// Old Join recipes still have a command path. Exercise it independently of the
// production picker, which must never offer these methods for a new Join.
export async function previewLegacyJoin(page, settings) {
  await expect(page.locator('#join-method option')).toHaveText(['Phase-Aware Join', 'Attachment-Site Join'])
  await page.locator('[data-join-cancel]').click()
  return page.evaluate(async settings => {
    const api = await import('/src/api/client.js')
    const { design_id, revision, clusters } = await api.getClusterJoinFaces()
    const id = suffix => clusters.find(c => c.name.toLowerCase().endsWith(suffix)).cluster_id
    const request = { ...settings, fixed_cluster_id:id('crossbar'), moving_cluster_id:id('stem'),
      expected_design_id:design_id, expected_revision:revision }
    if (settings.method === 'end_to_side') {
      const plans = await api.getClusterJoinArrangements(request)
      if (!plans?.arrangements?.length) throw Error(plans?.errors?.join(' · ') || 'No compatible arrangement')
      request.arrangement_id = plans.arrangements[0].id
    }
    const preview = await api.previewClusterJoin(request)
    if (!preview?.valid) throw Error(preview?.errors?.join(' · ') || JSON.stringify((await import('/src/state/store.js')).store.getState().lastError) || 'Legacy preview failed')
    return { preview, request:{...request,preview_token:preview.preview_token} }
  },settings)
}

export async function applyLegacyJoin(page, request) {
  await page.evaluate(async request => {
    const api = await import('/src/api/client.js')
    const result = await api.applyClusterJoin(request)
    if (!result) throw Error('Legacy Join application failed')
    await api._syncFromDesignResponse(result)
  }, request)
}
