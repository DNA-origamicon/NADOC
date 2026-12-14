"""Rebuild a continuous miter from its recorded donor and local joint increments."""

from functools import lru_cache

import numpy as np

from backend.core import phase_miter as m


def _frame(site):
    return m._frame(m._unit(site[:, 7] - site[:, 8]), site[:, 5] - site[:, 8])


def replay(angle, pivot, honeycomb, specs):
    # Consolidate repeated columns and the paired half-helices.
    def key(spec):
        row, col = divmod(spec.lane, 8)
        parity = (row + col) % 2
        return row, parity, spec.transfer

    records = tuple(dict.fromkeys(map(key, specs.values())))
    chains, start, n = _chains(angle, pivot, honeycomb, records)
    by_key = {record: i for i, record in enumerate(records)}
    out = {}
    for hid, spec in specs.items():
        record = key(spec)
        i = by_key[record] * 2 + (record[1] ^ int(spec.moving))
        dx = (spec.lane % 8) * (m.HONEYCOMB_COL_PITCH if honeycomb else m.PITCH)
        out[hid] = (chains[i, : n[i]] + [dx, 0, 0], int(start[i]))
    return out


def transfer_chains(honeycomb, donor, parity, role, curr, increments):
    """Reconstruct 3′ tails in the supplied native port frames from recorded torsions."""
    bank = m.hc.table() if honeycomb else m.table()
    period = bank.master.shape[2]
    reverse = parity ^ role
    keys, slots = np.divmod(donor, 16)
    if np.any(keys >= len(bank.cuts)) or np.any(slots % 2 != parity):
        raise ValueError("Invalid miter donor for this lattice or track.")
    dr = slots // 2
    dc = (dr + parity) % 2
    old_bp = (315 if honeycomb else 256) + keys % period
    chain, old_start, n = m._paths(
        5 * (keys // period + 1),
        old_bp,
        "TT",
        16 * dr + 2 * dc + role,
        honeycomb=honeycomb,
        donor_keys=keys,
    )
    steps = np.zeros((len(n), int(max(n)), 6))
    for i, changes in enumerate(increments):
        if len(changes) != n[i]:
            raise ValueError("Miter donor and bridge counts disagree.")
        steps[i, : n[i]] = changes

    pitch = m.HONEYCOMB_ROW_PITCH if honeycomb else m.PITCH
    extra = parity * m.HONEYCOMB_LATTICE_RADIUS if honeycomb else 0
    old = bank.master[parity, reverse, old_start % period, 0]
    old[:, :, 0] += (dc * (m.HONEYCOMB_COL_PITCH if honeycomb else m.PITCH))[:, None]
    old[:, :, 1] += (dr * pitch + extra)[:, None]
    old[:, :, 2] += ((old_start - old_bp) * m.RISE)[:, None]
    rotation = _frame(old).swapaxes(-1, -2) @ _frame(curr)
    chain = (chain - old[:, None, 8, None]) @ rotation[:, None] + curr[:, None, 8, None]
    for j in range(chain.shape[1]):
        i = np.flatnonzero(n > j)
        previous = chain[i, j - 1] if j else curr[i]
        root = previous[:, 8]
        z = chain[i, j:].reshape(len(i), -1, 3)
        m._articulate(z, root, m._unit(previous[:, 7] - root), steps[i, j])
        chain[i, j:] = z.reshape(len(i), -1, 22, 3)

    return chain, n


@lru_cache(maxsize=32)
def _chains(angle, pivot, honeycomb, records):
    bank = m.hc.table() if honeycomb else m.table()
    period = bank.master.shape[2]
    row, parity, donor, left, right = np.repeat(
        np.array([[r, p, fit.donor, fit.fixed, fit.moving] for r, p, fit in records]),
        2,
        axis=0,
    ).T
    role = np.arange(len(row)) % 2
    reverse = parity ^ role
    start = np.where(reverse, pivot + right, pivot - left)
    end = np.where(reverse, pivot - left, pivot + right)
    pitch = m.HONEYCOMB_ROW_PITCH if honeycomb else m.PITCH
    extra = parity * m.HONEYCOMB_LATTICE_RADIUS if honeycomb else 0
    curr = bank.master[parity, reverse, start % period, 0]
    target = bank.master[parity, reverse, end % period, 0]
    height = row * pitch + extra
    direction = records[0][2].direction_deg
    if direction:
        from backend.core.phase_miter_frame import basis

        matrix = basis(direction)
        height = np.repeat([fit.depth_nm for _, _, fit in records], 2)
        curr = curr @ matrix
        target = target @ matrix
    curr[:, :, 1] += height[:, None]
    curr[:, :, 2] += ((start - pivot) * m.RISE)[:, None]
    increments = (seq for _, _, fit in records for seq in (fit.scaffold, fit.staple))
    chain, n = transfer_chains(honeycomb, donor, parity, role, curr, increments)

    # Validate the terminal O3′ and bond direction in each donor's rest frame.
    from backend.core.phase_miter_fit import virtual

    target[:, :, 1] += height[:, None]
    target[:, :, 2] += ((end - pivot) * m.RISE)[:, None]
    c, s = np.cos(np.deg2rad(angle)), np.sin(np.deg2rad(angle))
    turn = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    target[reverse == 0] = target[reverse == 0] @ turn
    target[reverse == 1] = target[reverse == 1] @ turn.T
    goal = virtual(target)
    last = chain[np.arange(len(n)), n - 1]
    cosine = (m._unit(last[:, 7] - last[:, 8]) * m._unit(target[:, 0] - goal)).sum(1)
    if not (
        np.all(np.linalg.norm(last[:, 8] - goal, axis=1) < 1e-8)
        and np.all(abs(cosine - bank.cosine) < 1e-8)
    ):
        raise ValueError("Continuous miter attachment check failed.")
    if direction:
        # Undo registration about each original helix axis. The editor applies
        # its grid translation and the moving arm's rigid pose exactly once.
        chain[..., 1] -= height[:, None, None]
        chain = chain @ matrix.T
        chain[..., 1] += (row * pitch + extra)[:, None, None]
    chain[..., 2] += pivot * m.RISE
    return chain, start, n
