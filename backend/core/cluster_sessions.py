"""Resolve the authenticated session by saved cluster identity, never by UI state."""
def manager_for_cluster(name=None):
    if not name or name == 'alpine':
        from backend.core.cluster_ssh import get_manager
        return get_manager()
    if name == 'delta':
        from backend.core.delta_connection import manager
        return manager
    raise ValueError(f'Unsupported cluster session: {name}')


def manager_for_job(job):
    return manager_for_cluster(getattr(job, 'cluster_name', None) or (getattr(job, 'remote', None) or {}).get('settings', {}).get('cluster_name'))
