import { describe, expect, it } from 'vitest'
import { oxdnaJobEditable, oxdnaRunControl, oxdnaSubmissionStatus, requirePreparedOxdnaJob } from './oxdna_job_workflow.js'

const prepared = { job_id: 'job', status: 'queued', execution_target: 'runpod', stages: [{ status: 'pending' }] }
const options = { verb: 'Run', isActive: j => j.status === 'running', isResumable: j => j.status === 'stopped' }
describe('oxDNA create then submit workflow', () => {
  it('distinguishes preparation, submission and a confirmed queue receipt', () => {
    const job = { ...prepared, execution_target: 'alpine', cluster_name: 'alpine' }
    expect(oxdnaSubmissionStatus(job)).toBe('Prepared — press Submit to Alpine.')
    expect(oxdnaSubmissionStatus({ ...job, error: 'rejected' })).toBe('Submission failed — retry Submit to Alpine.')
    expect(oxdnaSubmissionStatus({ ...job, status: 'preparing', remote_state: { submission_in_progress: true } })).toBe('Submitting to Alpine…')
    expect(oxdnaSubmissionStatus({ ...job, slurm_job_id: '37361462' })).toBe('Queued on Alpine · SLURM 37361462')
  })
  it.each([['runpod', null, 'RunPod'], ['alpine', 'alpine', 'Alpine'], ['alpine', 'delta', 'Delta']])(
    'offers explicit submission to %s/%s', (execution_target, cluster_name, label) => {
      expect(oxdnaRunControl({ ...prepared, execution_target, cluster_name }, options))
        .toMatchObject({ action: 'submit', label: `Submit to ${label}`, disabled: false })
    })
  it('preserves local Run and remote Stop while busy submission cannot repeat', () => {
    expect(oxdnaRunControl({ ...prepared, execution_target: 'local' }, options).action).toBe('run')
    expect(oxdnaRunControl({ ...prepared, status: 'running' }, options).action).toBe('stop')
    expect(oxdnaRunControl({ ...prepared, status: 'preparing' }, options).label).toBe('Preparing…')
    expect(oxdnaRunControl({ ...prepared, status: 'preparing', remote_state: { submission_in_progress: true } }, options)).toMatchObject({ disabled: true, label: 'Submitting to RunPod…' })
  })
  it('allows hardware correction after legacy capacity failure, never after execution', () => {
    const failed = { ...prepared, status: 'failed', error: 'RunPod execution failed: RunPod has no host available for the requested specifications' }
    expect(oxdnaJobEditable(failed)).toBe(true)
    expect(oxdnaJobEditable({ ...failed, remote_state: { allocation_received: true } })).toBe(false)
    expect(oxdnaJobEditable({ ...failed, stages: [{ status: 'pending', started_at: 1 }] })).toBe(false)
    expect(oxdnaJobEditable({ ...prepared, remote_state: { submission_uncertain: true } })).toBe(false)
  })
  it('rejects failed preparation even when the server returns a job id', () => {
    expect(() => requirePreparedOxdnaJob({ ...prepared, status: 'failed', error: 'Preparation failed: invalid input' })).toThrow('Preparation failed: invalid input')
    expect(() => requirePreparedOxdnaJob(null)).toThrow('not saved')
    expect(requirePreparedOxdnaJob(prepared)).toBe(prepared)
  })
})
