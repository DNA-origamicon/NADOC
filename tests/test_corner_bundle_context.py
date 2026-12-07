"""Read-only square visibility selection and fixed endpoint context checks."""
import pytest

from scripts.export_corner_bundle_context import select_pairs, extract_context


def test_square_window_uses_recorded_cells_and_keeps_viewer_labels():
    helices = [dict(id=str(i), label=100+i, grid_pos=[i//4, i%4]) for i in range(16)]
    seams = [dict(labels=[100+i, 200+i]) for i in range(16)]
    chosen = select_pairs(seams, helices, True)
    assert [s['labels'][0] for s in chosen] == [100, 101, 102, 104, 105, 106]
    with pytest.raises(ValueError, match='complete 2x3'):
        select_pairs(seams[:4], helices, True)


def test_context_must_meet_verified_terminal_base():
    helices = [dict(id='a', label=7), dict(id='b', label=12)]
    seam = dict(labels=[7, 12], source={'phase_keys': {'tip_bps': [10, 20]}},
                keys=[[0, 0, 'FORWARD', 0, 'DT', "C1'"]], xyz=[[1, 2, 3]])
    atoms = [dict(helix_id=h, name="C1'", bp_index=bp, direction=d, x=1, y=2, z=3)
             for h, bp in [('a', 10), ('b', 20)] for d in ['FORWARD', 'REVERSE']]
    assert len(extract_context([seam], helices, atoms)) == 4
    atoms[0]['x'] = 5
    with pytest.raises(ValueError, match='does not meet'):
        extract_context([seam], helices, atoms)
