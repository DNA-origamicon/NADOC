/** Keep structured worker failures actionable even when they have no prose. */
export function assetOperationIssue(result, sourceBusy = false) {
  let issue = result?.issues?.[0] ?? {}
  if (issue.code === 'evaluation_rejected' && typeof issue.detail === 'object' && issue.detail)
    issue = issue.detail
  let message = typeof issue.detail === 'string' ? issue.detail : null
  if (!message && issue.code === 'authoring_state_mismatch')
    message = `Saved history does not reproduce: ${(issue.fields ?? []).join(', ') || 'authored state'}. Open Repair to rebuild the recorded process.`
  if (!message && sourceBusy) message = 'The part is busy. Retry after the current operation finishes.'
  return { ...issue, detail: message ?? `Asset operation failed (${issue.code ?? result?.status ?? 'unknown error'}).` }
}
