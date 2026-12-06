import { showOpProgress, updateOpProgress, hideOpProgress } from './op_progress.js'

/** One preparation owns one popup entry, even as admission changes its status. */
export function beginMdPreparationProgress(isDraft) {
  const token = showOpProgress(isDraft ? 'Relax' : 'Create job',
    isDraft ? 'Sizing the solvated system…' : 'Saving job settings…', { indeterminate: true })
  return {
    update: label => updateOpProgress(token, { label }),
    close: () => { if (token != null) hideOpProgress(token) },
  }
}
