"""Portable, lossless NAMD playback dependencies, never authored molecular state.

Keep original raw/composite frame numbering. Only DNA-prefix coordinates at the
animation's selected resolution/range are stored, plus startup/reference frames.
The small JSON sidecar marks an NPZ playback archive, not a simulation DCD.
"""
from pathlib import Path
import hashlib
import json
import shutil
import tarfile
import tempfile

import numpy as np

VERSION = 1
MAX_FRAMES = 2048


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def metadata(path):
    sidecar = Path(str(path) + '.compact.json')
    if not sidecar.is_file():
        return None
    value = json.loads(sidecar.read_text())
    if value.get('version') != VERSION:
        raise ValueError('Unsupported compact trajectory version')
    return value


class CompactReader:
    def __init__(self, path, prefix_atoms):
        self.meta = metadata(path)
        self.n_frames = self.meta['n_frames']
        self.n_atoms = self.meta['prefix_atoms']
        self.prefix_atoms = int(prefix_atoms)
        if self.prefix_atoms > self.n_atoms:
            raise ValueError('Compact trajectory does not contain solvent coordinates')
        self.path = str(path)
        self.fd = None
        self.compact = True
        self.archive = np.load(path, allow_pickle=False)

    def frame(self, index):
        if str(index) not in self.archive:
            raise ValueError(f'Frame {index} was not included in the compact video package')
        xyz = self.archive[str(index)][:self.prefix_atoms]
        dims = self.archive[f'cell_{index}']
        return xyz, dims if dims.size else None

    def close(self):
        self.archive.close()


def inputs(job_id, workspace):
    from backend.core.md_job import MdJob
    from backend.api.routes_md import _md_segment_dcds
    # _md_segment_dcds uses its module workspace; resolve under the supplied root
    # via a path-only adapter, without changing application-global state.
    job = MdJob.load(job_id, workspace)
    package = job.package_dir(workspace)
    class LocatedJob:
        segments = job.segments
        def package_dir(self, _workspace):
            return package
    segments = _md_segment_dcds(LocatedJob())
    return job, package, segments


def plan(spec, workspace):
    from backend.core.md_trajectory import composite_raw_frame_map, _dcd_complete_frame_count
    from backend.video.job_snapshot import trajectory_jobs
    rows = []
    for engine, job_id in trajectory_jobs(spec.animation):
        if engine != 'namd':
            raise ValueError('Compact cloud trajectories currently support NAMD only')
        job, package, segments = inputs(job_id, workspace)
        if not segments:
            raise ValueError(f'Trajectory job {job_id} has no available coordinates')
        selected = {0}
        for kf in spec.animation['keyframes']:
            if kf.get('trajectory_job_id') != job_id:
                continue
            stride = kf.get('trajectory_stride')
            mapping = composite_raw_frame_map(segments, stride=stride if stride and stride >= 1 else None)
            if not mapping:
                raise ValueError('Trajectory contains no frames')
            first = min(max(0, kf.get('trajectory_frame_start') or 0), len(mapping)-1)
            last = min(max(0, kf.get('trajectory_frame_end') if kf.get('trajectory_frame_end') is not None else len(mapping)-1), len(mapping)-1)
            lo, hi = sorted((first, last))
            # Playback prepares the authored range, including coarse measured base
            # frames. Keep adjacent knots and initial topology/prefetch frames too.
            selected.update(mapping[max(0, lo-1):min(len(mapping), hi+3)])
            selected.update(mapping[:8])
        if len(selected) > MAX_FRAMES:
            raise ValueError(f'Compact export needs {len(selected)} source frames; narrow the animation range or increase its trajectory stride (limit {MAX_FRAMES})')
        counts = [_dcd_complete_frame_count(p) for _, _, p in segments]
        rows.append(dict(job_id=job_id, frames=sorted(selected), source_frames=sum(counts),
                         source_bytes=sum(p.stat().st_size for _, _, p in segments)))
    return rows


def build(spec, workspace, destination):
    """Freeze only allowlisted metadata and selected float32 DNA coordinates."""
    from backend.core.md_trajectory import _DcdPrefixFile, _dcd_complete_frame_count
    from backend.core.md_playback_context import _build_tables
    from backend.api.routes_md import _dcd_first_step
    from backend.core.models import Design
    rows = plan(spec, workspace)
    expanded_bytes = 0
    destination = Path(destination)
    with tempfile.TemporaryDirectory(prefix='compact-video-', dir=destination.parent) as tmp:
        root = Path(tmp)
        for row in rows:
            job, package, segments = inputs(row['job_id'], workspace)
            source = job.job_dir(workspace)
            target = root/'md_jobs'/job.job_id
            target_package = target/job.package_subdir
            target_package.mkdir(parents=True)
            # Frozen job design is an upstream read-only dependency, not an authored part.
            design_file = source/'design.json'
            if not design_file.is_file():
                raise ValueError('Compact export requires the simulation frozen design.json')
            design = Design.from_json(design_file.read_text())
            shutil.copy2(design_file, target/'design.json')
            receipt = json.loads((source/'job.json').read_text())
            receipt.update(archived=False, archive_path=None)
            (target/'job.json').write_text(json.dumps(receipt))
            for name in (f'{job.name_stem}.psf', f'{job.name_stem}.pdb', 'charge_audit.json', 'manifest.json', 'submodel.json'):
                if (package/name).is_file():
                    shutil.copy2(package/name, target_package/name)
            tables = _build_tables(package/f'{job.name_stem}.psf', package/f'{job.name_stem}.pdb', design)
            prefix = tables['prefix_atoms']
            expanded_bytes += prefix * 12 * len(row['frames']) + sum(p.stat().st_size for p in target.rglob('*') if p.is_file())
            if expanded_bytes > shutil.disk_usage(root).free * .8:
                raise ValueError('Insufficient local space for compact trajectory packaging')
            offset = 0
            for _, _, path in segments:
                count = _dcd_complete_frame_count(path)
                selected = [i-offset for i in row['frames'] if offset <= i < offset+count]
                out = target_package/path.relative_to(package)
                out.parent.mkdir(parents=True, exist_ok=True)
                reader = _DcdPrefixFile(path, prefix)
                try:
                    # Stream ZIP members, bounded to one coordinate frame in memory.
                    import zipfile
                    with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
                        for index in selected:
                            xyz, dims = reader.frame(index)
                            for key, value in ((str(index), xyz), (f'cell_{index}', np.asarray([]) if dims is None else dims)):
                                with archive.open(key+'.npy', 'w') as member:
                                    np.lib.format.write_array(member, value, allow_pickle=False)
                finally:
                    reader.close()
                Path(str(out)+'.compact.json').write_text(json.dumps(dict(version=VERSION,
                    n_frames=count, prefix_atoms=prefix, frames=selected, first_step=_dcd_first_step(path))))
                offset += count
            row['prefix_atoms'] = prefix
        (root/'compact-video.json').write_text(json.dumps(dict(version=VERSION, jobs=rows), indent=2))
        with tarfile.open(destination, 'w:gz') as tar:
            for path in sorted(root.rglob('*')):
                if path.is_file():
                    tar.add(path, arcname=path.relative_to(root))
    return dict(jobs=rows, bytes=destination.stat().st_size, expanded_bytes=expanded_bytes,
                sha256=digest(destination))


def unpack(archive, destination):
    with tarfile.open(archive) as tar:
        tar.extractall(destination, filter='data')
