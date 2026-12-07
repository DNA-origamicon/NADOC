"""Explain existing Corner validation failures without changing their criteria."""


def bridge_angles(design, model):
    """Attribute the existing angle screen to native Join or lattice connections."""
    import numpy as np
    from backend.core.corner_seam_closure import _key
    from backend.core.atomistic_helpers import _CANON_C3O3P, _CANON_O3PO5, _CANON_PO5C5
    from backend.core.corner_scaffold_policy import native_corner_links

    labels = {h.id: h.label if h.label is not None else i for i, h in enumerate(design.helices)}
    corners = native_corner_links(design)
    corner_ids = {link.id for link in corners}
    def site(atom):
        return atom.helix_id, atom.bp_index, atom.direction
    direct = {frozenset((getattr(link, end+'_helix_id'), getattr(link, end+'_bp'),
                         getattr(link, end+'_direction').value) for end in ('three_prime', 'five_prime'))
              for link in corners if not link.extra_bases}
    crossovers = {frozenset((h.helix_id, h.index, h.strand.value) for h in (x.half_a, x.half_b))
                  for x in design.crossovers}
    residues = {}
    for a in model.atoms:
        residues.setdefault(_key(a), {})[a.name] = a.serial
    chains, owners = [], []
    for i, j in model.bonds:
        a, b = model.atoms[i], model.atoms[j]
        if a.name == 'P' and b.name == "O3'":
            a, b = b, a
        if a.name != "O3'" or b.name != 'P' or not (a.crossover_id or b.crossover_id or a.helix_id != b.helix_id):
            continue
        first, last = residues[_key(a)], residues[_key(b)]
        chains.append([first["C3'"], a.serial, b.serial, last["O5'"], last["C5'"]])
        edge = frozenset((site(a), site(b)))
        kind = ('corner_join' if {a.crossover_id, b.crossover_id} & corner_ids or edge in direct
                else 'lattice_crossover' if edge in crossovers else 'other_connection')
        owners.append((a, b, kind))
    if not chains:
        return {'count_over_20deg': 0, 'by_connection': {}, 'checked_by_connection': {}, 'examples': []}
    xyz = np.array([(a.x, a.y, a.z) for a in model.atoms])
    segments = np.diff(xyz[np.array(chains)], axis=1)
    lengths = np.linalg.norm(segments, axis=2)
    with np.errstate(divide='ignore', invalid='ignore'):
        cosine = -np.sum(segments[:, :-1]*segments[:, 1:], axis=2)/(lengths[:, :-1]*lengths[:, 1:])
    angles = np.rad2deg(np.arccos(np.clip(cosine, -1, 1)))
    targets = [_CANON_C3O3P, _CANON_O3PO5, _CANON_PO5C5]
    deviations = np.abs(angles-targets)
    examples, counts, checked = [], {}, {}
    for row, (a, b, kind) in enumerate(owners):
        checked[kind] = checked.get(kind, 0) + 1
        if np.isfinite(deviations[row]).all() and deviations[row].max() <= 20:
            continue
        counts[kind] = counts.get(kind, 0) + 1
        k = int(np.nanargmax(deviations[row])) if np.isfinite(deviations[row]).any() else 0
        examples.append({'connection': kind, 'helix_labels': [labels.get(a.helix_id), labels.get(b.helix_id)],
            'bp': [a.bp_index, b.bp_index], 'angle': ["C3′–O3′–P", "O3′–P–O5′", "P–O5′–C5′"][k],
            'angle_deg': float(angles[row, k]) if np.isfinite(angles[row, k]) else None,
            'target_deg': targets[k], 'deviation_deg': float(deviations[row, k]) if np.isfinite(deviations[row, k]) else None})
    examples.sort(key=lambda r: r['deviation_deg'] if r['deviation_deg'] is not None else float('inf'), reverse=True)
    return {'count_over_20deg': len(examples), 'by_connection': counts,
            'checked_by_connection': checked, 'examples': examples[:6]}


def failure_detail(verdict, angles=None):
    screen = verdict.get('strict', {})
    parts = []
    if screen.get('severe_contact_found'):
        parts.append('Severe atom contacts remain.')
    if screen.get('ring_piercing_found'):
        parts.append('Bond–ring piercings remain.')
    if screen.get('backbone_bonds_pass') is False:
        parts.append(f"Backbone bonds span {screen['min_backbone_bond_nm']:.3f}–{screen['max_backbone_bond_nm']:.3f} nm (required 0.100–0.200 nm).")
    if screen.get('bridge_angles_pass') is False:
        parts.append(f"Backbone bond angles deviate by up to {screen['max_bridge_angle_deviation_deg']:.1f}° (limit 20°).")
        if angles:
            count = angles['by_connection'].get('lattice_crossover', 0)
            if count:
                parts.append(f'{count} lattice crossover connections exceed the angle limit.')
            if angles.get('checked_by_connection', {}).get('corner_join') and not angles['by_connection'].get('corner_join'):
                parts.append('The Corner/Join connection angles pass.')
        if angles and angles['examples']:
            example = angles['examples'][0]
            if example['angle_deg'] is not None:
                kind = {'corner_join': 'Corner/Join connection', 'lattice_crossover': 'lattice crossover',
                        'other_connection': 'connection'}[example['connection']]
                a, b = example['helix_labels']; first, last = example['bp']
                parts.append(f"Example: {kind}, Helix {a} bp {first} → Helix {b} bp {last}, {example['angle']} "
                             f"{example['angle_deg']:.1f}° versus {example['target_deg']:.1f}°.")
        if screen.get('severe_contact_found') is False and screen.get('ring_piercing_found') is False and screen.get('backbone_bonds_pass'):
            parts.append('No severe atom contacts, ring piercings or out-of-range backbone bond lengths were found.')
    if not parts:
        parts.append(screen.get('reason') or 'Local corner checks did not pass.')
    return ' '.join(parts)
