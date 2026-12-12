"""Await and publish an admitted attachment through the existing atomic commit."""


def complete_attachment(identity, *, wait_ms):
    from backend.api.part_evaluation_jobs import commit, wait_attachment

    observed = wait_attachment(identity, wait_ms=wait_ms)
    if observed['status'] == 'committed':
        return commit(identity)  # Existing idempotent publication/session guard.
    if (observed['status'] != 'complete' or observed['stale'] or observed['source_busy']
            or (observed.get('result') or {}).get('status') != 'ready'):
        return observed
    # Re-check cancellation, revision, session and policy inside the ordinary
    # commit. A completion observation itself grants no publication authority.
    result = commit(identity)
    if append := observed['result'].get('append'):
        result['append'] = append
    return result
