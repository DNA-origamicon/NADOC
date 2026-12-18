/**
 * Shared "design changed after a job was run" guard for the oxDNA + MD job panels.
 *
 * The backend tags each job `out_of_date` by comparing the current design's
 * topology/sequence/geometry fingerprint to the job's. A stale job's live/production
 * (oxDNA) or production (MD) would be inconsistent with the current structure (and,
 * for oxDNA, crash resolving current selections against the frozen topology). This
 * pops a roll-or-cancel dialog; on "Roll & run" it restores the job's EXACT saved
 * design snapshot (sequences + manual edits intact, unlike a feature-log seek) so the
 * design matches the job again by selecting an immutable simulation loadout.
 * The next design edit automatically resumes the last editable loadout.
 */

import { showConfirm } from './primitives/confirm.js'
import { showToast } from './toast.js'
import * as api from '../api/client.js'

/** Pure: did the design change since this job was run? (backend `out_of_date` flag). */
export function jobOutOfDate(job) {
  return !!job?.out_of_date
}

/** Restore from an explicit click on a job-row warning. Unlike ensureJobCurrent this
 * is not coupled to starting another run: local, Alpine, and RunPod jobs all own (or
 * inherit) the same frozen design snapshot, and restoring it never changes execution. */
export async function restoreSubmittedDesign({ job, rollFn, refetch }) {
  if (!jobOutOfDate(job)) return false
  const ok = await showConfirm({
    title: 'Restore to submitted design?',
    message: 'The current design differs from this job’s saved inputs. View the protected loadout used to prepare this job?\n\nThe job will not be stopped or modified. Your current editable loadout is preserved, and NADOC will return to it automatically when you make a design change.',
    confirmLabel: 'View loadout',
    cancelLabel: 'Cancel',
  })
  if (!ok) return false
  const r = await rollFn(job.job_id)
  if (!r) {
    showToast(api.lastErrorMessage?.() || 'Could not restore the submitted design (see console)', 'error')
    return false
  }
  if (r.matches_job === false) {
    showToast('The snapshot was restored, but it still does not match this job.', 'warn')
    return false
  }
  if (refetch) setTimeout(() => { Promise.resolve(refetch()).catch(() => {}) }, 0)
  showToast('Protected simulation loadout selected. Editing returns to your last design loadout.', 'info')
  return true
}

/**
 * Guard a run action on a possibly-stale job. Returns true to proceed, false to abort.
 * @param {object}   opts
 * @param {object}   opts.job          the selected job (carries `out_of_date`)
 * @param {Function} opts.rollFn       (jobId) => Promise<designResponse|null> — restores the job's snapshot
 * @param {Function} opts.refetch      () => Promise — refresh the job list (re-evaluates out_of_date)
 * @param {string}   opts.actionLabel  e.g. 'a production run' / 'a live session'
 */
export async function ensureJobCurrent({ job, rollFn, refetch, actionLabel = 'this run' }) {
  if (!jobOutOfDate(job)) return true
  const ok = await showConfirm({
    title: 'Design and job inputs differ',
    message: `The current design differs from the inputs saved with this job, so running ${actionLabel} using current selections would be `
      + 'inconsistent with the current structure.'
      + '\n\nSwitch to the protected simulation loadout and continue? Your editable loadout is preserved; '
      + 'the next design change returns to it automatically.',
    confirmLabel: 'Switch & run',
    cancelLabel: 'Cancel',
  })
  if (!ok) return false
  const r = await rollFn(job.job_id)
  if (!r) {
    showToast(api.lastErrorMessage?.() || 'Could not roll the design back (see console)', 'error')
    return false
  }
  if (r.matches_job === false) {
    showToast('Rolled, but the job is still out of date — run a new relaxation / MD prep.', 'warn')
    return false
  }
  // Badge/list reconciliation is not on the critical path. The roll response
  // already carries the authoritative fingerprint result; refresh historical
  // jobs after returning control so the next action is not held behind disk I/O.
  if (refetch) setTimeout(() => { Promise.resolve(refetch()).catch(() => {}) }, 0)
  showToast('Protected simulation loadout selected.', 'info')
  return true
}

/** Navigate to the frozen inputs without claiming an edited history is identical. */
export function jobStalenessTitle(job) {
  const base = 'Current design differs from this job’s saved inputs.'
  const origin = job?.input_design_origin
  if (!origin) return `${base} View the job’s simulation loadout to see the exact input design.`
  const feature = Number.isInteger(origin.feature_index) && origin.feature_index >= 0
    ? `F${origin.feature_index + 1}: ${origin.feature_label || 'Unnamed feature'}` : 'initial state'
  const absent = origin.feature_id && !origin.feature_in_current_history
    ? ' That entry is not in the current feature history.' : ''
  return `${base} Saved state: ${origin.loadout_name}, ${feature}.${absent} Click to view the exact saved loadout${origin.loadout_exists ? '' : ' (created when opened)'}.`
}
