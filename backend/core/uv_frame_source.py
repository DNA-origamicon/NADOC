"""UV raw trajectory adapter: scan PSF metadata, read only the reactive prefix.

No atom coordinates are constructed. The full MDAnalysis reader remains an
independent reference and a fallback for non-PSF/non-DCD formats.
"""
from pathlib import Path


def psf_records(topology):
    from backend.core.uv_crosslinking import PYRIMIDINES
    from backend.core.atomistic_to_nadoc import load_segid_chain_map

    segmap = load_segid_chain_map(Path(topology).parent)
    if not segmap:
        raise ValueError('Package residue mapping is unavailable; cannot safely color this design')
    residues, carbons, formed = {}, {}, set()
    with Path(topology).open() as source:
        for line in source:
            if '!NATOM' in line:
                count = int(line.split()[0]); break
        else:
            raise ValueError('PSF has no atom table')
        for index in range(count):
            fields = next(source).split()
            if len(fields) < 5 or int(fields[0]) != index + 1:
                raise ValueError('UV analysis requires sequential PSF atom IDs')
            segid, resid, resname, name = fields[1:5]
            key = (segid, int(resid))
            if name in ('C5', 'C6'):
                carbons[index + 1] = key
            base = PYRIMIDINES.get(resname.upper())
            if base and segid in segmap:
                row = residues.setdefault(key, dict(segid=segid, resid=int(resid), base=base))
                if name in ('C5','C6'):
                    field = name.lower() + '_serial'
                    if field in row:
                        raise ValueError(f'Duplicate {name} at {segid}:{resid}')
                    row[field] = index
        for line in source:
            if '!NBOND' in line:
                count = int(line.split()[0]); break
        else:
            raise ValueError('PSF has no bond table; formed sites cannot be excluded')
        remaining, pending = count * 2, None
        while remaining:
            for token in next(source).split():
                atom = int(token)
                remaining -= 1
                if pending is None:
                    pending = atom
                else:
                    a, b = carbons.get(pending), carbons.get(atom)
                    if a is not None and b is not None and a != b:
                        formed.update((a, b))
                    pending = None
                if not remaining:
                    break
    records = []
    for key, row in residues.items():
        if 'c5_serial' not in row or 'c6_serial' not in row:
            raise ValueError(f'Missing C5/C6 atoms at {key[0]}:{key[1]}')
        if key not in formed:
            records.append(row)
    return records


class FullReader:
    def __init__(self, universe):
        self.universe = universe
        self.n_frames = len(universe.trajectory)

    def frame(self, index):
        ts = self.universe.trajectory[index]
        # MDAnalysis may reuse its buffers. Read-ahead must own its frame.
        return ts.positions.copy(), None if ts.dimensions is None else ts.dimensions.copy()

    def close(self):
        self.universe.trajectory.close()


def frame_source(topology, trajectories, design, *, mode='auto'):
    from backend.core.uv_crosslinking import pyrimidine_sites
    if mode != 'full' and Path(topology).is_file() and Path(topology).suffix.lower() == '.psf' and all(Path(p).suffix.lower() == '.dcd' for p in trajectories):
        from backend.core.md_trajectory import _DcdPrefixChain
        from backend.core.md_prefix_cache import cache_prefix_chain
        records = psf_records(topology)
        sites = pyrimidine_sites(None, design, Path(topology).parent, records=records)
        prefix = max((r[k] for r in sites for k in ('c5_serial', 'c6_serial')), default=-1) + 1
        reader = cache_prefix_chain(_DcdPrefixChain(trajectories, prefix))
        reader.n_frames = int(reader.ends[-1])
        return reader, sites
    import MDAnalysis as mda
    u = mda.Universe(str(topology), list(map(str, trajectories)))
    try:
        return FullReader(u), pyrimidine_sites(u, design, Path(topology).parent)
    except Exception:
        u.trajectory.close()
        raise
