"""Scoped, session-authorized expanded HC construction-table experiment.

Never imported by production. It exposes existing general Corner constructions
to the native Join command, without changing fitting or validation thresholds.
"""
from contextlib import contextmanager, ExitStack
from pathlib import Path
import sys
from unittest.mock import patch


@contextmanager
def expanded_angles(root):
    from pydantic import Field
    from backend.api import headless_join, routes_cluster_join  # bind before patching
    from backend.core import join_end_side
    from backend.library import join_angle_tables as square, join_honeycomb_tables as hc
    original = join_end_side.EndSideJoinRequest

    class DiagnosticRequest(original):
        intersection_angle_deg: float = Field(default=90., ge=30., le=150.)

    def angle_key(angle):
        key = str(round(angle))
        if abs(angle-round(angle)) > 1e-6 or key not in hc.manifest()[0]['shards']:
            raise ValueError('Diagnostic canonical construction angle unavailable')
        return key

    hc.manifest.cache_clear()
    hc.table.cache_clear()
    try:
        with ExitStack() as stack:
            stack.enter_context(patch.object(hc, 'ROOT', Path(root)))
            stack.enter_context(patch.object(square, 'angle_key', angle_key))
            for name, module in list(sys.modules.items()):
                if name.startswith('backend.') and getattr(module, 'EndSideJoinRequest', None) is original:
                    stack.enter_context(patch.object(module, 'EndSideJoinRequest', DiagnosticRequest))
            yield
    finally:
        hc.manifest.cache_clear()
        hc.table.cache_clear()
