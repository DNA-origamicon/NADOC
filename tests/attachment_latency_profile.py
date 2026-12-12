"""Opt-in observation in the isolated test app; no production imports this file."""
import cProfile
from functools import wraps
import os
from pathlib import Path
from time import time_ns
from unittest.mock import patch


def _serve(connection, source=None, search_connections=()):
    from backend.api.nanoparticle_attachment_warmup import _serve as serve
    from backend.api import part_evaluation_worker as worker
    from scripts.audit_nanoparticle_attachment import audit
    original = worker._evaluate_gold
    with patch.object(worker, '_evaluate_gold', lambda *args: audit(original, *args)):
        return serve(connection, source, search_connections)


def install():
    root = Path(os.environ['NADOC_NP_AUDIT_DIR'])
    if not root.is_absolute() or not root.is_dir():
        raise ValueError('Use an existing owned absolute audit directory')
    from backend.api import crud, nanoparticle_attachment_warmup as warmup
    warmup._serve = _serve
    original = crud._design_response_with_geometry

    @wraps(original)
    def geometry(*args, **kwargs):
        profile = cProfile.Profile()
        try:
            return profile.runcall(original, *args, **kwargs)
        finally:
            profile.dump_stats(str(root / f'geometry-{os.getpid()}-{time_ns()}.prof'))
    crud._design_response_with_geometry = geometry
