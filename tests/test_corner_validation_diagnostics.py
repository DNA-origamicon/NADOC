"""Failure explanations retain the existing screen and use visible identities."""
from types import SimpleNamespace as NS

from backend.api.corner_validation_diagnostics import bridge_angles, failure_detail


def test_straight_lattice_bridge_is_not_mislabeled_as_a_corner(monkeypatch):
    from backend.core import corner_scaffold_policy
    monkeypatch.setattr(corner_scaffold_policy, 'native_corner_links', lambda _: ())
    direction = NS(value='FORWARD')
    design = NS(helices=[NS(id='internal-a', label=17), NS(id='internal-b', label=42)],
                crossovers=[NS(half_a=NS(helix_id='internal-a', index=70, strand=direction),
                               half_b=NS(helix_id='internal-b', index=70, strand=direction))])
    atoms = [NS(serial=i, name=name, helix_id='internal-a' if i < 2 else 'internal-b',
                bp_index=70, direction='FORWARD', crossover_id=None, extra_base_k=None,
                x=i*.15, y=0., z=0.) for i, name in enumerate(["C3'", "O3'", 'P', "O5'", "C5'"])]
    model = NS(atoms=atoms, bonds=[(2, 1)])  # reversed storage order, same covalent edge
    result = bridge_angles(design, model)
    assert result['by_connection'] == {'lattice_crossover': 1}
    assert result['checked_by_connection'] == {'lattice_crossover': 1}
    example = result['examples'][0]
    assert example['helix_labels'] == [17, 42]
    assert example['angle'] == 'O3′–P–O5′'
    assert example['angle_deg'] == 180 and example['deviation_deg'] == 76.4
    assert all(a.x == i*.15 for i, a in enumerate(atoms))


def test_angle_only_failure_explains_native_crossovers_without_claiming_contacts():
    verdict = {'strict': {'passed': False, 'severe_contact_found': False, 'ring_piercing_found': False,
                         'backbone_bonds_pass': True, 'bridge_angles_pass': False,
                         'max_bridge_angle_deviation_deg': 76.4}}
    angles = {'by_connection': {'lattice_crossover': 20}, 'checked_by_connection': {'corner_join': 80},
              'examples': [{'connection': 'lattice_crossover', 'helix_labels': [5, 4], 'bp': [70, 70],
                            'angle': 'O3′–P–O5′', 'angle_deg': 180., 'target_deg': 103.6}]}
    detail = failure_detail(verdict, angles)
    assert '20 lattice crossover connections' in detail
    assert 'Corner/Join connection angles pass' in detail
    assert 'Helix 5 bp 70 → Helix 4 bp 70' in detail
    assert '180.0° versus 103.6°' in detail
    assert 'No severe atom contacts, ring piercings' in detail
    assert verdict['strict']['passed'] is False


def test_multiple_failures_are_not_hidden_by_angle_details():
    detail = failure_detail({'strict': {'severe_contact_found': True, 'ring_piercing_found': True,
        'backbone_bonds_pass': False, 'min_backbone_bond_nm': .09, 'max_backbone_bond_nm': .25}})
    assert 'Severe atom contacts remain' in detail and 'Bond–ring piercings remain' in detail
    assert '0.090–0.250 nm' in detail
    assert 'No severe' not in detail


def test_unknown_failure_does_not_claim_a_clear_geometry_screen():
    assert failure_detail({'strict': {'reason': 'nonfinite-atoms'}}) == 'nonfinite-atoms'
    assert failure_detail({'strict': {}}) == 'Local corner checks did not pass.'
