"""Static playback tables; no geometry reconstruction or whole-solvent topology.

The cache contains derived display metadata only. File identities and the complete
active design key it; trajectories are reopened and counted on every request.
"""
from __future__ import annotations

from collections import OrderedDict
import fcntl
import hashlib
import os
from pathlib import Path
import pickle
import tempfile

import numpy as np

from backend.core.chain_ids import alphabetic_chain_id
from backend.core.md_package_mapping import (
    ResidueMappingError, package_chain_map as _package_chain_map, validate_residues,
)


_TABLES = OrderedDict()


def _identity(path):
    path = Path(path).resolve()
    stat = path.stat()
    return str(path), stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def playback_context(topology, paths, coordinate, design):
    from backend.core.md_trajectory import _DcdPrefixChain

    root = Path(os.environ.get('NADOC_MD_PLAYBACK_CACHE_DIR',
                str(Path(tempfile.gettempdir()) / f'nadoc-md-playback-{os.getuid()}')))
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
        raise ValueError('playback cache directory must be private')
    key = hashlib.sha256(repr((
        8, _identity(topology), _identity(coordinate),
        tuple(_identity(p) if p.exists() else (str(p.resolve()), None)
              for p in (Path(topology).parent / 'charge_audit.json',
                        Path(topology).parent / 'manifest.json',
                        Path(topology).parent / 'submodel.json')),
        design.model_dump(mode='json'),
    )).encode()).hexdigest()
    target = root / (key + '.pickle')
    ctx = _TABLES.get(key)
    if ctx is None:
        with (root / (key + '.lock')).open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                with target.open('rb') as fh:
                    ctx = pickle.load(fh)
            except (OSError, EOFError, pickle.UnpicklingError):
                ctx = _build_tables(topology, coordinate, design)
                fd, tmp = tempfile.mkstemp(dir=root)
                try:
                    with os.fdopen(fd, 'wb') as fh:
                        pickle.dump(ctx, fh, protocol=pickle.HIGHEST_PROTOCOL)
                    os.replace(tmp, target)
                finally:
                    Path(tmp).unlink(missing_ok=True)
                # Bounded, rebuildable metadata cache. Do not retain arbitrary job histories.
                entries = sorted(root.glob('*.pickle'), key=lambda p: p.stat().st_mtime, reverse=True)
                size = 0
                for entry in entries:
                    size += entry.stat().st_size
                    if size > 256 * 1024**2 and entry != target:
                        entry.unlink(missing_ok=True)
        _TABLES[key] = ctx
        while len(_TABLES) > 2:
            _TABLES.popitem(last=False)
    else:
        _TABLES.move_to_end(key)
    ctx = dict(ctx)  # only static tables are shared; readers/alignment state are private
    from backend.core.md_prefix_cache import cache_prefix_chain

    prefix = cache_prefix_chain(_DcdPrefixChain(paths, ctx.pop('prefix_atoms')))
    ctx.update(dcd_prefix=prefix, n_frames=int(prefix.ends[-1]), universe=None,
               R_prev=None, prev_frame_idx=-999, playback_only=True)
    return ctx


def _build_tables(topology, coordinate, design):
    from backend.core.atomistic_to_nadoc import (
        _GRO_DNA_RESNAMES, atom_design_ident, build_active_design_reference,
        build_namd_coarse_reference, load_segid_chain_map,
        md_rigid_reference_from_map, md_snap_mask, is_synthetic_pkey,
    )
    from backend.core.md_base_frames import ordered_ring_indices

    segmap = load_segid_chain_map(Path(topology).parent)
    if not segmap:
        raise ValueError('no package residue mapping')
    cm, _ = build_namd_coarse_reference(design, coordinate, segmap, mapping_only=True)
    cm = _package_chain_map(topology, cm, segmap)
    reference = build_active_design_reference(design)
    strand_by_chain = {
        alphabetic_chain_id(i): s.id
        for i, s in enumerate(design.strands)
    }
    residues = {}
    heavy, meta, heavy_res = [], [], []
    from backend.core.md_solvent import ION_ISH_RESNAMES, WATER_ISH_RESNAMES, ion_rows
    ion_indices, ion_names, ion_resnames, graphene_indices = [], [], [], []
    n_waters = 0
    with Path(topology).open() as fh:
        for line in fh:
            if '!NATOM' in line:
                natoms = int(line.split()[0])
                break
        else:
            raise ValueError('PSF has no atoms')
        for expected in range(natoms):
            fields = next(fh).split()
            if int(fields[0]) != expected + 1:
                raise ValueError('nonsequential PSF atom numbering')
            resname, atom_name = fields[3], fields[4]
            if resname in ION_ISH_RESNAMES or resname == 'MGH':
                ion_indices.append(expected)
                ion_names.append(atom_name)
                ion_resnames.append(resname)
            if resname in WATER_ISH_RESNAMES and atom_name.startswith('O'):
                n_waters += 1
            if resname == 'GRP':
                graphene_indices.append(expected)
            if fields[3] not in _GRO_DNA_RESNAMES:
                continue
            segid, resid, name = fields[1], int(fields[2]), fields[4]
            rk = (segid, resid)
            if rk not in residues:
                chain = segmap.get(segid)
                key = cm.get((chain, resid))
                if key is None or (tuple(key) not in reference and not is_synthetic_pkey(key)):
                    raise ResidueMappingError('incomplete lightweight residue mapping')
                residues[rk] = dict(row=len(residues), key=key, atoms={},
                                    ident=atom_design_ident(key, strand_by_chain[chain]), segid=segid, resid=resid)
            res = residues[rk]
            res['atoms'][name] = expected
            element = name.lstrip('0123456789')[0].upper()
            if element != 'H':
                heavy.append(expected)
                heavy_res.append(res['row'])
                meta.append(dict(serial=expected, element=element, name=name, **res['ident']))
        # Keep only DNA-heavy bonds while scanning; solvent bond storage is never allocated.
        heavy_set = set(heavy)
        pairs = []
        for line in fh:
            if '!NBOND' in line:
                remaining = int(line.split()[0]) * 2
                pending = None
                while remaining:
                    fields = next(fh).split()
                    if len(fields) > remaining:
                        raise ValueError('invalid PSF bond count')
                    for field in fields:
                        value = int(field) - 1
                        if value < 0 or value >= natoms:
                            raise ValueError('invalid PSF bond atom')
                        if pending is None:
                            pending = value
                        else:
                            if pending in heavy_set and value in heavy_set:
                                pairs.append((min(pending, value), max(pending, value)))
                            pending = None
                    remaining -= len(fields)
                break
    validate_residues(cm, segmap, residues)
    if not heavy:
        raise ResidueMappingError('DNA topology does not exactly cover the design residue map')
    heavy = np.asarray(heavy, dtype=np.int64)
    bonds = np.asarray(pairs, dtype=np.int32).reshape(-1, 2)
    rows = list(residues.values())
    prows = [r for r in rows if 'P' in r['atoms']]
    order = [r['key'] for r in prows]
    pidx = np.asarray([r['atoms']['P'] for r in prows], dtype=np.int64)
    c1 = np.asarray([r['atoms']["C1'"] for r in prows], dtype=np.int64)
    p_at = {tuple(k): i for i, k in enumerate(order)}
    terms, trows = [], []
    for (segid, resid), res in residues.items():
        a = res['atoms']
        neighbor = cm.get((segmap[segid], resid + 1))
        ni = p_at.get(tuple(neighbor)) if neighbor is not None else None
        if 'P' not in a and "O5'" in a and "C1'" in a and ni is not None:
            terms.append((res['key'], a["O5'"], a["C1'"], ni))
            trows.append(res)
    rings = [ordered_ring_indices(r['atoms']) for r in prows + trows]
    groups = []
    for size in sorted({len(r) for r in rings if len(r) >= 5}):
        indices = np.asarray([i for i, r in enumerate(rings) if len(r) == size])
        groups.append((indices, np.stack([rings[i] for i in indices])))
    anchors = np.asarray(list(pidx) + [s[1] for s in terms], dtype=np.int64)
    global_to_heavy = {int(v): i for i, v in enumerate(heavy)}
    res_anchor = [global_to_heavy[r['atoms'].get('P', next(i for i in r['atoms'].values() if i in global_to_heavy))] for r in rows]
    segids = [key[0] for key in residues]
    segments = {s: i for i, s in enumerate(dict.fromkeys(segids))}
    heavy_res = np.asarray(heavy_res, dtype=np.int64)
    heavy_segment = np.asarray([segments[s] for s in segids])[heavy_res]
    p_heavy = np.asarray([global_to_heavy[int(i)] for i in pidx])
    p_segment = heavy_segment[p_heavy]
    for i, m in enumerate(meta):
        m['segment_group'] = int(heavy_segment[i])
    layout = dict(heavy_res_group=heavy_res, residue_anchor_rows=np.asarray(res_anchor),
                  residue_segment_ids=np.asarray(segids, dtype=object),
                  heavy_segment_group=heavy_segment, p_heavy_rows=p_heavy,
                  p_segment_group=p_segment, n_segments=len(segments),
                  segment_p_rows=[np.flatnonzero(p_segment == s) for s in range(len(segments))],
                  segment_heavy_rows=[np.flatnonzero(heavy_segment == s) for s in range(len(segments))])
    eq, valid, rigid = md_rigid_reference_from_map(reference, order)
    if rigid.sum() < 3:
        raise ValueError('no rigid display reference')
    centroid = eq[rigid].mean(axis=0)
    centered = eq - centroid
    centered[~rigid] = 0
    selected_ions, species = ion_rows(ion_names, ion_resnames)
    ion_indices = np.asarray(ion_indices, dtype=np.int64)[selected_ions]
    solvent = dict(ion_rows=ion_indices, ion_species=species, n_ions=len(ion_indices),
                   n_waters_total=n_waters, graphene_rows=np.asarray(graphene_indices, dtype=np.int64),
                   water_o=np.zeros(0, dtype=np.int64), water_h1=np.zeros(0, dtype=np.int64),
                   water_h2=np.zeros(0, dtype=np.int64))
    adjacency = [(r['segid'], r['resid']) for r in prows + trows]
    return dict(backbone_residues=adjacency, solvent_ctx=solvent, p_order=order, dna_p_idx=pidx, c1p_idx=c1,
                p_strand_ids=p_segment.copy(),
                centroid_T=np.zeros(3), eq_positions=eq, eq_valid=valid,
                rigid_mask=rigid, snap_mask=md_snap_mask(order, valid, rigid),
                eq_centroid=centroid, eq_centered=centered,
                base_ring_idx=rings[:len(prows)], full_base_layout=(anchors, groups),
                term_specs=terms, heavy_idx=heavy, atom_meta=meta,
                direct_heavy_layout=layout, heavy_bonds=bonds,
                prefix_atoms=max(int(heavy.max()), int(anchors.max())) + 1,
                n_dna_p=len(order), p_order_source='psf-stream')
