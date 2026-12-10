"""Prepared inputs survive submission failures; execution receipts freeze editing."""


def unstarted(job):
    return (
        not job.slurm_job_id
        and not job.runpod_pod_id
        and not (job.remote_state or {}).get("submission_uncertain")
        and not (job.remote_state or {}).get("allocation_received")
        and all(s.status == "pending" and s.started_at is None
                and not s.completed_steps and not s.resumed for s in job.stages)
    )


def settings_editable(job):
    # Recognize existing capacity failures without rewriting saved user jobs.
    allocation_failure = job.execution_target == "runpod" and job.status == "failed" and any(
        text in (job.error or "").lower()
        for text in ("no host available", "insufficient capacity", "no available resources")
    )
    return (job.status == "queued" or allocation_failure) and unstarted(job)


def submission_failed(job, error):
    from backend.core.oxdna_job import OxdnaStatus
    retryable = unstarted(job)
    job.remote_state = {**(job.remote_state or {}), "submission_in_progress": False}
    job.status = OxdnaStatus.queued if retryable else OxdnaStatus.failed
    job.error = (f"Submission failed before execution: {error}. "
                 "Retry Submit or edit the job's hardware settings."
                 if retryable else f"Remote execution failed: {error}")

    if (job.remote_state or {}).get("submission_uncertain"):
        job.error = f"Submission outcome uncertain: {error}. Check the remote allocation before retrying."
