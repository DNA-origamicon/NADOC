"""Read-only discovery and comparison of frozen simulation input branches.

Catalog entries reference job snapshots; they are not authored part loadouts.
Selecting an entry uses the existing protected-loadout operation.
"""
from functools import lru_cache
from copy import deepcopy
import json
from pathlib import Path

from backend.core.models import Design
from backend.core.oxdna_staleness import oxdna_design_fingerprint

ENGINES = {'oxdna': 'oxdna_jobs', 'namd': 'md_jobs'}


@lru_cache(maxsize=1024)
def _metadata(path, mtime, size):
    return json.loads(Path(path).read_bytes())


def records(workspace, design):
    from backend.core.job_archive import read_index
    from backend.core.job_cleanup import _norm
    source = _norm(design.metadata.identity_last_known_path)
    rows = []
    for engine, folder in ENGINES.items():
        root = Path(workspace) / folder
        paths = {p.parent.name: p for p in root.glob('*/job.json')}
        archived = {identity: Path(directory) / 'job.json'
                    for identity, directory in read_index(Path(workspace), folder).items()}
        paths = {**archived, **paths}  # A restored local job takes precedence.

        def snapshot_for(identity, seen=None):
            seen = set() if seen is None else seen
            if identity in seen or identity not in paths or len(seen) >= 100:
                return None
            seen.add(identity)
            path = paths[identity]
            snapshot = path.parent / 'design.json'
            if snapshot.is_file():
                return snapshot
            stat = path.stat()
            parent = _metadata(str(path), stat.st_mtime_ns, stat.st_size).get('parent_job_id')
            return snapshot_for(parent, seen) if parent else None
        for identity, path in paths.items():
            try:
                stat = path.stat()
                data = _metadata(str(path), stat.st_mtime_ns, stat.st_size)
                if not (data.get('project_id') == design.id or
                        (not data.get('project_id') and source and _norm(data.get('design_source_path')) == source)):
                    continue
                snapshot = snapshot_for(identity)
                if snapshot is None:
                    continue
                rows.append((engine, identity, data, snapshot))
            except (OSError, ValueError, KeyError, TypeError):
                continue
    return rows


@lru_cache(maxsize=256)
def _fingerprint(path, mtime, size):
    return oxdna_design_fingerprint(Design.model_validate_json(Path(path).read_bytes()))


def fingerprint(path):
    stat = path.stat()
    return _fingerprint(str(path), stat.st_mtime_ns, stat.st_size)


def catalog(workspace, design, *, compare=False):
    from backend.core.physical_input_freshness import legacy_job_status
    rows = records(workspace, design)
    current = oxdna_design_fingerprint(design) if compare else None
    choices, freshness = [], {engine: {} for engine in ENGINES}
    for engine, identity, data, snapshot in rows:
        choices.append({'id': f'simulation:{engine}:{identity}',
                        'name': f"Simulation · {data.get('design_name') or identity} · {identity}",
                        'protected': True, 'simulation_engine': engine,
                        'simulation_job_id': identity})
        if compare:
            try:
                status = legacy_job_status(fingerprint(snapshot), current, engine=engine)
                if engine == 'namd':
                    from backend.core.md_job import MdJob
                    from backend.core.namd_input_provenance import job_status, design_digest
                    status = job_status(MdJob.from_metadata(deepcopy(data)), workspace, status,
                                        current=design_digest(design))
                freshness[engine][identity] = status
            except (OSError, ValueError, KeyError, TypeError):
                continue
    return {'simulation_loadouts': choices, 'simulation_freshness': freshness}
