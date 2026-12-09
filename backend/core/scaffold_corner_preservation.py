"""History-owned Corner/Join placement, stable across unrelated later commands.

Authored endpoint frames and unchanged link records identify the solution.
Sequence assignment retains its backbone and transports new base chemistry in
the solved sugar frame. Sources replay actual preceding commands; recovery
snapshots and physical references never supply donor coordinates.
"""
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import replace
from threading import RLock

import numpy as np

_pending = ContextVar('scaffold_corner_source', default=None)
_fitting_source = ContextVar('corner_fit_preservation_source', default=None)
_donors = OrderedDict()
_lock = RLock()
_LIMIT_BYTES = 16 * 1024**2
KINDS = {'auto-scaffold-seamed', 'auto-scaffold-seamless'}


def active_entries(design):
    entries = list(design.feature_log)
    cursor = design.feature_log_cursor
    if cursor == -2:
        return []
    if cursor >= 0:
        entries = entries[:cursor + 1]
        sub = design.feature_log_sub_cursor
        if entries and sub is not None and entries[-1].feature_type == 'routing-cluster':
            children = [] if sub == -2 else entries[-1].children[:sub + 1]
            entries[-1] = entries[-1].model_copy(update={'children': children})
    return entries


def prefix_before(design, feature_id):
    """The actual upstream rows, including a partial routing group if needed."""
    prefix = []
    for entry in active_entries(design):
        if entry.id == feature_id:
            break
        if entry.feature_type == 'routing-cluster':
            children = []
            for child in entry.children:
                if child.id == feature_id:
                    if children:
                        prefix.append(entry.model_copy(update={'children': children}))
                    return design.copy_with(feature_log=prefix, feature_log_cursor=-1,
                                            feature_log_sub_cursor=None)
                children.append(child)
        prefix.append(entry)
    else:
        raise ValueError('Corner preservation source feature is missing')
    return design.copy_with(feature_log=prefix, feature_log_cursor=-1, feature_log_sub_cursor=None)


def _source(design):
    pending = _pending.get()
    if pending is not None and pending[0] is design:
        before = pending[1]
        return before.model_copy(update={'feature_log': active_entries(before),
            'feature_log_cursor': -1, 'feature_log_sub_cursor': None}), True
    from backend.core.part_history_proof import command_rows
    current = design.model_copy(update={'feature_log': active_entries(design)})
    rows = list(command_rows(current, 100000))
    # The command that solved the placement owns it. Later routing/sequence
    # commands must not become a new molecular fitting environment. Rebuild the
    # actual prefix immediately after the most recent upstream Corner/Join.
    # Excluding the final row avoids asking a solution to reconstruct itself.
    for index in range(len(rows) - 2, -1, -1):
        _, kind, params = rows[index]
        if kind == 'corner' or (kind == 'cluster-join' and
                params.get('method') in {'corner', 'corner_t', 'end_to_side'}):
            return prefix_before(current, rows[index + 1][0]), False
    return None, False


def source_key(design):
    from backend.core.part_history_proof import command_rows, digest
    source, _ = _source(design)
    if source is None:
        return None
    if source.recipe_root is None:
        raise ValueError('AGENT_PROCESS_REQUIRED: Corner preservation needs its upstream recipe')
    return digest({'version': 2, 'root': source.recipe_root.model_dump(mode='json'),
                   'inputs': source.model_dump(mode='json', include={'input_sources'})['input_sources'],
                   'commands': list(command_rows(source, 100000))})


def owner_key(design):
    """Identity of the last actual placement operation, excluding later edits."""
    from backend.core.part_history_proof import command_rows, digest
    rows = list(command_rows(design.model_copy(update={'feature_log': active_entries(design)}), 100000))
    for index in range(len(rows) - 1, -1, -1):
        _, kind, params = rows[index]
        if kind == 'corner' or (kind == 'cluster-join' and
                params.get('method') in {'corner', 'corner_t', 'end_to_side'}):
            if design.recipe_root is None:
                return None
            return digest({'version': 2, 'root': design.recipe_root.model_dump(mode='json'),
                'inputs': design.model_dump(mode='json', include={'input_sources'})['input_sources'],
                'commands': rows[:index + 1]})
    return None


@contextmanager
def pending_source(before, after):
    token = _pending.set((after, before))
    try:
        yield
    finally:
        _pending.reset(token)


def clear_cache():
    with _lock:
        _donors.clear()


@contextmanager
def fitting_source(design):
    token = _fitting_source.set(design)
    try:
        yield
    finally:
        _fitting_source.reset(token)


def identity(atom):
    return (atom.helix_id, atom.bp_index, str(atom.direction), atom.name,
            atom.crossover_id or '', atom.extra_base_k, atom.copy_k,
            atom.extension_id or '', atom.residue)


def membership(design, model):
    from backend.core.corner_seam_placement import corner_insert_links, _closure_components
    from backend.core.corner_seam_closure import ComponentClosure
    from backend.core.atomistic import AtomisticModel
    links = corner_insert_links(design)
    for link, (ids, bonds, _) in zip(links, _closure_components(model, links)):
        local = AtomisticModel(atoms=[replace(model.atoms[i], serial=j) for j, i in enumerate(ids)], bonds=bonds)
        yield link, set(ids), {ids[i] for i in ComponentClosure(local).movable}


def _landmarks(design):
    from backend.core.design_geometry import _geometry_for_design
    result = {}
    for row in _geometry_for_design(design.model_copy(update={'nucleotide_transforms': []}),
                                    _corner_seams=False, extension_slabs=False):
        p = np.asarray(row['backbone_position'])
        result[(row['helix_id'], row['bp_index'], row['direction'])] = np.asarray(
            [p, p + row['base_normal'], p + row['axis_tangent']])
    return result


def _donor(design, key):
    with _lock:
        if key in _donors:
            _donors.move_to_end(key)
            return _donors[key][0]
    from backend.core.corner_donor_store import load as load_donor, save as save_donor
    persisted = load_donor(key)
    if persisted is not None:
        _remember_donor(key, persisted)
        return persisted
    from backend.api.part_proof_commands import execute
    from backend.core.part_history_proof import command_rows, root_design
    from backend.core.atomistic import build_atomistic_model
    source, ready = _source(design)
    if source.atomistic_reference is not None:
        return {}
    if not ready:
        rebuilt = root_design(source.recipe_root, input_sources=source.input_sources)
        for fid, kind, params in command_rows(source, 100000):
            prefix = prefix_before(source, fid)
            rebuilt = rebuilt.copy_with(feature_log=prefix.feature_log, feature_log_cursor=-1,
                                        feature_log_sub_cursor=None)
            rebuilt = execute(kind, rebuilt, params)
        source = rebuilt.copy_with(feature_log=source.feature_log, feature_log_cursor=-1,
                                   feature_log_sub_cursor=None)
    # Direct construction avoids recursively taking the atomistic-cache build lock.
    # Individual residue moves are applied once, after preservation, using the
    # current authored transforms. They must not be baked into the donor too.
    source = source.model_copy(update={'nucleotide_transforms': []})
    model = build_atomistic_model(source, _corner_runtime_cache=False)
    rows = {}
    landmarks = _landmarks(source)
    for link, ids, movable in membership(source, model):
        points = {identity(model.atoms[i]): (model.atoms[i].x, model.atoms[i].y, model.atoms[i].z) for i in ids}
        if len(points) != len(ids):
            raise ValueError('Ambiguous Corner atom identity')
        from backend.core.corner_seam_placement import _endpoints
        rows[link.id] = (link, points, {identity(model.atoms[i]) for i in movable},
                        np.concatenate([landmarks[k] for k in _endpoints(link)]))
    _remember_donor(key, rows)
    save_donor(key, rows)
    return rows


def _remember_donor(key, rows):
    from backend.core.memory_sizes import retained_bytes
    charge = retained_bytes(rows)
    if charge <= _LIMIT_BYTES:
        with _lock:
            _donors[key] = rows, charge
            while len(_donors) > 8 or sum(row[1] for row in _donors.values()) > _LIMIT_BYTES:
                _donors.popitem(last=False)


_SUGAR = frozenset({"C1'", "C2'", "C3'", "C4'", "O4'", "C5'"})
_BACKBONE = _SUGAR | {"O3'", "O5'", 'P', 'OP1', 'OP2'}


def _rigid_map(source, target):
    """Proper rigid transform; never deform an old solution to fit new anchors."""
    source, target = np.asarray(source), np.asarray(target)
    if len(source) < 3 or np.linalg.matrix_rank(source - source.mean(0), tol=1e-9) < 2:
        return None
    if np.array_equal(source, target):
        return np.eye(3), np.zeros(3)
    a, b = source.mean(0), target.mean(0)
    u, _, vt = np.linalg.svd((source-a).T @ (target-b))
    correction = np.eye(3)
    correction[-1, -1] = np.linalg.det(u @ vt)
    rotation = u @ correction @ vt
    shift = b - a @ rotation
    if np.max(np.linalg.norm(source @ rotation + shift - target, axis=1)) > 1e-9:
        return None
    return rotation, shift


def _sugar_map(source, target):
    """Transport a substituted base by the solved sugar's orthonormal frame.

    Native chemistry-specific sugars need not have identical internal lengths;
    those differences must not be mistaken for an authored cluster movement.
    """
    def frame(points):
        if not {"C1'", "C3'", "C4'"} <= points.keys():
            return None
        origin = points["C1'"]
        x = points["C3'"] - origin
        z = np.cross(x, points["C4'"] - origin)
        if min(np.linalg.norm(x), np.linalg.norm(z)) < 1e-12:
            return None
        x, z = x / np.linalg.norm(x), z / np.linalg.norm(z)
        return origin, np.asarray([x, np.cross(z, x), z])
    a, b = frame(source), frame(target)
    if a is None or b is None:
        return None
    rotation = a[1].T @ b[1]
    return rotation, b[0] - a[0] @ rotation


def _copy_matching(design, model, donor, *, restored_links=None):
    saved = {}
    landmarks = None
    for link, ids, movable in membership(design, model):
        prior = donor.get(link.id)
        if prior is None:
            continue
        # Insert chemistry changes atom inventory, not the solved junction.
        # Connectivity and insert length still have to match exactly.
        old_link = prior[0]
        if old_link != link and (len(old_link.extra_bases or '') != len(link.extra_bases or '')
                or old_link.model_copy(update={'extra_bases': link.extra_bases}) != link):
            continue
        _, points, old_movable = prior[:3]
        # Residue chemistry may change on sequence assignment. Sugar identities
        # and the solved backbone remain the same; new base atoms follow the
        # old sugar frame instead of initiating another fit.
        old = {key[:-1]: np.asarray(value) for key, value in points.items()}
        current = {identity(model.atoms[i])[:-1]: i for i in ids}
        anchors = sorted(key for key in current if current[key] not in movable
                         and key[3] in _SUGAR and key in old)
        transform = _rigid_map([old[key] for key in anchors],
            [[model.atoms[current[key]].x, model.atoms[current[key]].y,
              model.atoms[current[key]].z] for key in anchors]) if anchors else None
        if len(prior) == 4:
            from backend.core.corner_seam_placement import _endpoints
            if landmarks is None:
                landmarks = _landmarks(design)
            transform = _rigid_map(prior[3], np.concatenate(
                [landmarks[k] for k in _endpoints(link)]))
        if transform is None:
            # Changed relative anchors are an explicit geometry edit, not an
            # opportunity to stretch the previous solution to fit.
            continue
        rotation, shift = transform
        updates = {}
        for i in ids:
            atom = model.atoms[i]
            key = identity(atom)[:-1]
            if key[3] in _BACKBONE and key in old:
                updates[i] = old[key] @ rotation + shift
                continue
            if identity(atom) in points:
                updates[i] = np.asarray(points[identity(atom)]) @ rotation + shift
                continue
            # A substituted base retains its own chemistry, stamped into the
            # donor sugar frame. Do not copy same-named purine/pyrimidine atoms.
            sugar = [k for k in current if k[:3] == key[:3] and k[4:] == key[4:]
                     and k[3] in _SUGAR and k in old]
            src = {k[3]: np.asarray([model.atoms[current[k]].x,
                   model.atoms[current[k]].y, model.atoms[current[k]].z]) for k in sugar}
            dst = {k[3]: old[k] @ rotation + shift for k in sugar}
            mapped = _sugar_map(src, dst)
            if mapped is None:
                raise ValueError('Solved Corner base frame could not be preserved')
            r, t = mapped
            updates[i] = np.asarray([atom.x, atom.y, atom.z]) @ r + t
        for i, xyz in updates.items():
            atom = model.atoms[i]
            saved[i] = atom.x, atom.y, atom.z
            atom.x, atom.y, atom.z = xyz
        if restored_links is not None:
            restored_links.add(link.id)
    return saved


def restore_before_fit(design, model, links):
    """Skip fitting when every requested seam has its unchanged authored frames.

    A mixed/changed request falls back atomically to the existing fitter. No
    partially restored environment is allowed to change a new solution.
    """
    key = source_key(design)
    if key is None or design.atomistic_reference is not None:
        return False
    restored = set()
    saved = _copy_matching(design, model, _donor(design, key), restored_links=restored)
    if {link.id for link in links} <= restored:
        return True
    for i, xyz in saved.items():
        model.atoms[i].x, model.atoms[i].y, model.atoms[i].z = xyz
    return False


def _safe(design, model, changed):
    from backend.core.atomistic_validation import CLASH_NM
    from backend.core.corner_seam_clashes import find_clashes
    from backend.core.ring_piercing import piercing_report
    xyz = np.array([[a.x, a.y, a.z] for a in model.atoms])
    if not np.isfinite(xyz).all():
        return False
    if any(np.linalg.norm(xyz[i] - xyz[j]) > .2 for i, j in model.bonds if i in changed or j in changed):
        return False
    if find_clashes(xyz, np.ones(len(xyz), dtype=bool), model.bonds, CLASH_NM, 1):
        return False
    return piercing_report(design, model=model)['n_pierced'] == 0


def preserve(design, model, *, partial=False, include_proteins=False, strand_loop_display=False):
    key = source_key(design)
    if key is None or design.atomistic_reference is not None:
        return
    if partial:
        # Validate in the complete environment, never just the requested slice.
        from backend.core.atomistic import build_atomistic_model
        full = build_atomistic_model(design.model_copy(update={'nucleotide_transforms': []}), include_proteins=include_proteins,
                                     strand_loop_display=strand_loop_display)
        points = {identity(a): (a.x, a.y, a.z) for a in full.atoms}
        owned = {identity(full.atoms[i]) for _, ids, _ in membership(design, full) for i in ids}
        for atom in model.atoms:
            if identity(atom) in owned and identity(atom) in points:
                atom.x, atom.y, atom.z = points[identity(atom)]
        return
    # A conflict in newly added geometry is not permission to move an existing
    # solution. Keep it fixed; validation reports the conflict to its author.
    _copy_matching(design, model, _donor(design, key))


from backend.core.memory_budget import register_reclaimer
register_reclaimer('scaffold_corner_donors', clear_cache)
