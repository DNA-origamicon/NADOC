"""Disk-backed full coupled Mie operator; bounded matrix construction and matvecs.

Uses MiePy's exact interaction blocks, with no distance truncation. The iterative
residual is checked independently before the existing multipole probe check.
"""
import tempfile
from pathlib import Path
import shutil

import numpy as np
from backend.physics.em_balance import factors, checked_solve, finish


def solve_blocked(cluster, progress=lambda **kw: None, scheme='stout', method='gmres'):
    import miepy
    count = len(cluster.position)
    width = 2 * cluster.lmax * (cluster.lmax + 2)
    size = count * width
    # At most 16 particles per native construction, and 32 MiB per read.
    degrees = np.array([n - 1 for _, n, _ in miepy.mode_indices(cluster.lmax)])
    scale = factors(cluster, degrees, scheme)
    group = min(8, max(1, 4096 // width))
    groups = [np.arange(i, min(i + group, count)) for i in range(0, count, group)]
    with tempfile.TemporaryDirectory(prefix='nadoc-em-coupling-') as directory:
        required = 16 * size * size
        if shutil.disk_usage(directory).free < required + 256 * 1024**2:
            raise ValueError(f'Coupled EM matrix needs {required / 1024**3:.1f} GiB of free scratch storage.')
        path = Path(directory) / 'coupling.bin'
        # File-backed blocks avoid retaining a full matrix or relying on mmap RSS.
        with path.open('w+b') as stream:
            stream.truncate(required)
            total = len(groups) * (len(groups) + 1) // 2
            completed = 0
            for a, left in enumerate(groups):
                for b in range(a, len(groups)):
                    right = groups[b]
                    ids = left if a == b else np.r_[left, right]
                    matrix = miepy.interactions.sphere_aggregate_tmatrix(
                        cluster.position[ids], cluster.mie_scat[ids], cluster.material_data.k_b
                    ).reshape(len(ids) * width, len(ids) * width)
                    pairs = [(left, left, matrix)] if a == b else [
                        (left, right, matrix[:len(left)*width, len(left)*width:]),
                        (right, left, matrix[len(left)*width:, :len(left)*width])]
                    for rows, cols, block in pairs:
                        block *= scale[rows[0]*width:(rows[-1]+1)*width, None]
                        block /= scale[None, cols[0]*width:(cols[-1]+1)*width]
                        if not np.all(np.isfinite(block)):
                            raise ValueError('Nonfinite multipole interaction coefficients.')
                        for i, row in enumerate(block):
                            stream.seek(((rows[0]*width + i)*size + cols[0]*width)*16)
                            stream.write(row.tobytes())
                    completed += 1
                    progress(stage=f'Coupled interactions · order {cluster.lmax}', completed=completed, total=total)
                    del row, block, pairs, matrix
            stream.flush()
            batch = max(1, (32 * 1024**2) // (size * 16))
            def blocks():
                stream.seek(0)
                for start in range(0, size, batch):
                    rows = min(batch, size - start)
                    block = np.frombuffer(stream.read(rows * size * 16), dtype=np.complex128).reshape(rows, size)
                    yield start, block
            progress(stage=f'Solving coupled coefficients · order {cluster.lmax}')
            solution, diagnostics = checked_solve(cluster.p_src.reshape(-1), scale, blocks, method)
    return finish(cluster, degrees, solution, diagnostics, scheme, 'disk')
