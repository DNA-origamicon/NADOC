"""Disk-backed full coupled Mie operator; bounded matrix construction and matvecs.

Uses MiePy's exact interaction blocks, with no distance truncation. The iterative
residual is checked independently before the existing multipole probe check.
"""
import tempfile
from pathlib import Path
import shutil

import numpy as np
from scipy.sparse.linalg import LinearOperator, bicgstab, gmres


def solve_blocked(cluster, progress=lambda **kw: None):
    import miepy
    count = len(cluster.position)
    width = 2 * cluster.lmax * (cluster.lmax + 2)
    size = count * width
    # At most 16 particles per native construction, and 32 MiB per read.
    groups = [np.arange(i, min(i + 8, count)) for i in range(0, count, 8)]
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
                        for i, row in enumerate(block):
                            stream.seek(((rows[0]*width + i)*size + cols[0]*width)*16)
                            stream.write(row.tobytes())
                    completed += 1
                    progress(stage=f'Coupled interactions · order {cluster.lmax}', completed=completed, total=total)
            stream.flush()
            batch = max(1, (32 * 1024**2) // (size * 16))
            def multiply(vector):
                result = vector.copy()
                stream.seek(0)
                for start in range(0, size, batch):
                    rows = min(batch, size - start)
                    block = np.frombuffer(stream.read(rows * size * 16), dtype=np.complex128).reshape(rows, size)
                    result[start:start + rows] += block @ vector
                return result
            operator = LinearOperator((size, size), matvec=multiply, dtype=np.complex128)
            source = cluster.p_src.reshape(-1)
            progress(stage=f'Solving coupled coefficients · order {cluster.lmax}')
            solution, status = bicgstab(operator, source, rtol=1e-10, atol=0, maxiter=2000)
            defect = source - multiply(solution)
            residual = np.linalg.norm(defect) / max(np.linalg.norm(source), 1e-30)
            # Recompute the true residual: recursive BiCGSTAB residuals can drift
            # for high-order translation coefficients. Correct using independent
            # restarted GMRES before failing, never accept its status alone.
            if np.isfinite(residual) and residual > 1e-8:
                progress(stage=f'Checking coupled residual · order {cluster.lmax}')
                correction, _ = gmres(operator, defect, rtol=1e-3, atol=0, restart=20, maxiter=5)
                corrected = solution + correction
                checked = np.linalg.norm(source - multiply(corrected)) / max(np.linalg.norm(source), 1e-30)
                if checked < residual:
                    solution, residual = corrected, checked
            # Seven decimal places in the linear residual, independently of the
            # much looser 1% truncation/probe requirement. Values remain float64.
            if not np.isfinite(residual) or residual > 1e-7:
                raise ValueError(f'Coupled EM solve did not converge (residual {residual:.3g}, iterative status {status}). No field map was published.')
    cluster.p_inc[...] = solution.reshape(cluster.p_inc.shape)
    degrees = np.array([n - 1 for _, n, _ in miepy.mode_indices(cluster.lmax)])
    cluster.p_scat[...] = cluster.p_inc * cluster.mie_scat[:, :, degrees]
    cluster.p_int[...] = cluster.p_inc * cluster.mie_int[:, ::-1, degrees]
    return residual
