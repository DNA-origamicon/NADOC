"""Reconcile non-NAMD Slurm engines without requiring an open browser panel."""
import logging
import os

logger = logging.getLogger(__name__)


def poll_cluster_engines(workspace):
    if os.environ.get('NADOC_DISABLE_MD_SUPERVISOR') == '1':
        return
    from backend.core.cluster_sessions import manager_for_job
    from backend.core.oxdna_job import OxdnaJob
    from backend.core.oxdna_cluster_lifecycle import reconcile as reconcile_oxdna
    from backend.core import solver_cluster
    groups = [('oxdna', OxdnaJob), ('snupi', solver_cluster.job_class('snupi')),
              ('mrdna', solver_cluster.job_class('mrdna'))]
    for engine, cls in groups:
        for job in cls.list_jobs(workspace):
            if job.execution_target != 'alpine':
                continue
            state = (job.remote_state if engine == 'oxdna' else job.remote) or {}
            if state.get('results_collected'):
                continue
            try:
                if not manager_for_job(job).is_connected():
                    continue
                if engine == 'oxdna':
                    reconcile_oxdna(job, workspace)
                else:
                    solver_cluster.reconcile(job, workspace, engine)
            except Exception:
                logger.exception('%s cluster reconciliation failed for %s', engine, job.job_id)
