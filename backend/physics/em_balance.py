"""Condition the incident multipole system without changing sphere interactions."""
import numpy as np
from scipy.special import spherical_jn
from scipy.sparse.linalg import LinearOperator, bicgstab, gmres


def factors(cluster, degrees, scheme):
    """Stout regular-wave normalization. Outgoing factors cancel in U*T.

    For incident coefficients x, D=diag(psi_n(k R)), and outgoing factors H,
    (D U H^-1)(H T D^-1) = D (U T) D^-1. Use the outer optical radius.
    See Stout, Auger & Devilez, JOSA A 25 (2008), section 3.
    """
    t = cluster.mie_scat[:, :, degrees]
    if scheme == 'mie':
        d = np.sqrt(abs(t))
    elif scheme == 'stout':
        radius = np.asarray(cluster.radius) + getattr(cluster, 'optical_thickness', 0.)
        x = float(np.real(cluster.material_data.k_b)) * radius[:, None]
        orders = np.arange(1, cluster.lmax+1)
        psi = x * spherical_jn(orders, x)
        # Zeros of the regular wave cannot define an invertible basis.
        fallback = np.sqrt(abs(t))
        d = np.broadcast_to(psi[:, None, degrees], t.shape)
        d = np.where(abs(d) < np.finfo(float).eps * fallback, fallback, d)
    else:
        raise ValueError('Unknown multipole balancing scheme.')
    if not np.all(np.isfinite(d)) or np.any(d == 0):
        raise ValueError('Singular multipole normalization at this wavelength and order.')
    return d.reshape(-1)


def checked_solve(source, scale, blocks, method='gmres'):
    """blocks() yields (first row, balanced off-diagonal rows) afresh per pass."""
    b = scale * source
    norm = np.linalg.norm(b)
    if not np.isfinite(norm) or norm == 0:
        raise ValueError('Invalid incident field norm.')

    def apply(z, absolute=False):
        out = z.copy()
        for start, block in blocks():
            if absolute:
                block = np.abs(block)
            out[start:start+len(block)] += block @ z
        return out

    operator = LinearOperator((len(b), len(b)), matvec=apply, dtype=np.complex128)
    if method not in ('gmres', 'bicgstab'):
        raise ValueError('Unknown coupled iteration method.')
    # D is a two-sided diagonal preconditioner. Check both the normwise
    # balanced defect and the componentwise backward error (scale invariant).
    z = np.zeros_like(b)
    defect = b
    residual = backward = np.inf
    for attempt in range(3):
        if method == 'bicgstab' and not attempt:
            correction, status = bicgstab(operator, defect, rtol=1e-13, atol=0, maxiter=2000)
        else:
            correction, status = gmres(operator, defect, restart=50, maxiter=40, rtol=1e-13, atol=0)
        if not np.all(np.isfinite(correction)):
            continue
        z += correction
        defect = b - apply(z)
        residual = float(np.linalg.norm(defect) / norm)
        denom = abs(b) + apply(abs(z), absolute=True)
        backward = float(np.max(abs(defect) / np.maximum(denom, np.finfo(float).tiny)))
        if residual <= 1e-7 and backward <= 1e-7 and np.all(np.isfinite(z / scale)):
            return z / scale, dict(method=method if not attempt else 'gmres',
                                   residual=residual, backward_error=backward, refinements=attempt)
    raise ValueError(f'Balanced EM solve did not converge (residual {residual:.3g}, backward error {backward:.3g}, '
                     f'iterative status {status}). No result published.')


def finish(cluster, degrees, solution, diagnostics, scheme, storage):
    cluster.p_inc[...] = solution.reshape(cluster.p_inc.shape)
    cluster.p_scat[...] = cluster.p_inc * cluster.mie_scat[:, :, degrees]
    cluster.p_int[...] = cluster.p_inc * cluster.mie_int[:, ::-1, degrees]
    cluster.linear_solve = dict(**diagnostics, balancing=scheme, storage=storage)
    return diagnostics['residual']


def solve_dense(cluster, scheme='stout', method='gmres'):
    import miepy
    degrees = np.array([n - 1 for _, n, _ in miepy.mode_indices(cluster.lmax)])
    scale = factors(cluster, degrees, scheme)
    size = len(scale)
    matrix = miepy.interactions.sphere_aggregate_tmatrix(
        cluster.position, cluster.mie_scat, cluster.material_data.k_b).reshape(size, size)
    matrix *= scale[:, None]
    matrix /= scale[None, :]
    if not np.all(np.isfinite(matrix)):
        raise ValueError('Nonfinite multipole interaction coefficients.')
    def blocks():
        yield 0, matrix
    solution, diagnostics = checked_solve(cluster.p_src.reshape(-1), scale, blocks, method)
    return finish(cluster, degrees, solution, diagnostics, scheme, 'dense')
