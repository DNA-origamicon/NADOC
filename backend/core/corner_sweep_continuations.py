"""Recover attached Sweep identity when Corner replaces its display path."""

from backend.core.part_history_proof import command_rows
from backend.core.corner_topology import corner_output_id


def attachment_sources(design):
    """Map retained incoming Sweep tracks to their explicitly authored sources.

    This is provenance recognition only: it creates no strands, junctions or
    geometry. Callers must still require an existing consecutive backbone edge.
    Equal cells or touching endpoints without both native commands are insufficient.
    """
    limit = sum(1 + len(getattr(e, 'children', [])) for e in design.feature_log)
    rows = list(command_rows(design, limit))
    incoming_frames = {
        corner_output_id(p['operation_id'], 'incoming-frame', p['cluster_id'])
        for _, kind, p in rows if kind == 'corner'
        and p.get('_proof_version') in (1, 2, 3, 4)
    }
    helices = {h.id: h for h in design.helices}
    sources = {}
    for _, kind, p in rows:
        if kind != 'sweep' or p.get('_proof_version') != 1 or p.get('detach_source'):
            continue
        ref = helices.get(p.get('source_helix_id'))
        if ref is None:
            continue
        plane, token = p.get('plane', 'XY'), p.get('sweep_id')
        for row, col in p.get('cells', []):
            hid = f'h_{plane}_{row}_{col}_{token}'
            new = helices.get(hid)
            if new is None or new.lattice_frame_id not in incoming_frames:
                continue
            parents = {h.id for h in design.helices
                       if h.lattice_frame_id == ref.lattice_frame_id
                       and h.grid_pos == new.grid_pos and h.id != new.id}
            sources[hid] = (parents, p.get('source_end', 'end'))
    return sources
