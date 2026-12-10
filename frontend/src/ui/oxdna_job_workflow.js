import { RUN_ACTION, runControlState } from './job_run_control.js'

export function oxdnaTargetLabel(job) {
  if (job?.execution_target === 'runpod') return 'RunPod'
  if (job?.execution_target === 'alpine') return job.cluster_name === 'delta' ? 'Delta' : 'Alpine'
  return null
}

export function oxdnaSubmissionStatus(job) {
  const target = oxdnaTargetLabel(job)
  if (!target) return null
  if (job.status === 'preparing' && job.remote_state?.submission_in_progress) return `Submitting to ${target}…`
  if (job.status !== 'queued') return null
  if (job.slurm_job_id) return `Queued on ${target} · SLURM ${job.slurm_job_id}`
  if (job.runpod_pod_id) return `Allocated on ${target} · pod ${job.runpod_pod_id}`
  if (job.remote_state?.submission_uncertain) return 'Submission outcome uncertain — checking the remote allocation.'
  return job.error ? `Submission failed — retry Submit to ${target}.` : `Prepared — press Submit to ${target}.`
}

export function oxdnaJobEditable(job) {
  const allocationFailure = job?.execution_target === 'runpod' && job?.status === 'failed'
    && /no host available|insufficient capacity|no available resources/i.test(job.error || '')
  return (job?.status === 'queued' || allocationFailure)
    && !job.slurm_job_id && !job.runpod_pod_id && !job.remote_state?.submission_uncertain
    && !job.remote_state?.allocation_received
    && (job.stages || []).every(stage => stage.status === 'pending'
      && stage.started_at == null && !stage.completed_steps && !stage.resumed)
}

export function requirePreparedOxdnaJob(job) {
  if (!job?.job_id || job.status === 'failed' || job.error) {
    throw new Error(job?.error || 'The job was not saved. Review the settings and retry.')
  }
  return job
}

export function oxdnaRunControl(job, options) {
  const control = runControlState(job, options)
  const target = oxdnaTargetLabel(job)
  if (target && [RUN_ACTION.RUN, RUN_ACTION.RESUME].includes(control.action)) {
    return { ...control, action: RUN_ACTION.SUBMIT, label: `Submit to ${target}` }
  }
  if (target && !job.creating && job.remote_state?.submission_in_progress && control.action === RUN_ACTION.PREPARING) return { ...control, label: `Submitting to ${target}…` }
  return control
}
