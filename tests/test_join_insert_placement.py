"""Regression coverage for native bridges across independently posed parts."""

import numpy as np
import pytest

from backend.api import state
from backend.api.routes_cluster_join import apply, preview
from backend.api.routes_display_geometry import (
    _display_atomistic_model,
    _can_use_surface_cloud,
)
from backend.core.atomistic import build_atomistic_model
from backend.core.atomistic_validation import COVALENT_MAX_NM
from backend.core.join_insert_placement import posed_join_links
from backend.core.ring_piercing import model_piercings
from tests.test_join_bevel import beveled_pair as _beveled_pair
from tests.test_join_end_to_end import _body
from tests.test_phase_join import make_inputs, settings
from tests.test_phase_join_zero import square as _square

square = _square
beveled_pair = _beveled_pair


def place(body):
    report = preview(body)
    assert report["valid"], report["errors"]
    apply(body.model_copy(update=dict(preview_token=report["preview_token"])))
    return state.get_or_404()


def check_display(design):
    assert not _can_use_surface_cloud(design)
    original = design.model_dump_json()
    model = _display_atomistic_model(design)
    assert design.model_dump_json() == original
    expected = {
        (link.id, k)
        for link in posed_join_links(design)
        for k in range(len(link.extra_bases))
    }
    assert expected
    assert {
        (a.crossover_id, a.extra_base_k) for a in model.atoms if a.crossover_id
    } == expected
    xyz = np.array([(a.x, a.y, a.z) for a in model.atoms])
    spans = [
        np.linalg.norm(xyz[i] - xyz[j])
        for i, j in model.bonds
        if model.atoms[i].crossover_id or model.atoms[j].crossover_id
    ]
    assert max(spans) < COVALENT_MAX_NM
    return model


def phase28():
    # The reviewed station where final-frame fitting alone left a ring piercing.
    cells = [(0, 0), (0, 1)]
    return place(settings(make_inputs(cells, cells), corner_depth=0, attachment_bp=60))


def test_approved_zero_depth_atom_positions(square):
    design = phase28()
    model = check_display(design)
    assert not model_piercings(model)
    # Third inserted residue after the reverse host nucleotide at 57.
    # Match the reviewed coordinates by identity, independently of random link IDs.
    atoms = {
        a.name: (a.x, a.y, a.z)
        for a in model.atoms
        if a.helix_id == "h_XY_0_0" and a.bp_index == 57 and a.extra_base_k == 2
    }
    np.testing.assert_allclose(
        [atoms[k] for k in ["C3'", "C5'", "N1", "C6"]],
        [
            [-0.1071348, 1.2349967, 20.9005825],
            [-0.2524653, 1.1661929, 20.6985389],
            [-0.3794213, 1.2010562, 21.1361951],
            [-0.3892981, 1.0667971, 21.1491073],
        ],
        rtol=0,
        atol=1e-6,
    )


def test_join_links_respect_exclusions_and_overrides(square, monkeypatch):
    design = phase28()
    assert not posed_join_links(design, set(design.cluster_transforms[-1].helix_ids))

    def unexpected(*args, **kwargs):
        pytest.fail("Physical coordinates must bypass native insert fitting")

    monkeypatch.setattr(
        "backend.core.corner_seam_placement.place_corner_seams", unexpected
    )
    for options in [
        dict(nuc_pos_override={}),
        dict(xb_pos_override={}),
        dict(apply_design_geometry=False),
    ]:
        model = build_atomistic_model(design, **options)
        assert model.atoms


@pytest.mark.parametrize("beveled_pair", ["end"], indirect=True)
def test_approved_terminal_attachment(beveled_pair):
    design = place(
        _body(beveled_pair).model_copy(
            update=dict(method="corner", gap_nm=1.5, min_bridge_nt=0, max_bridge_nt=8)
        )
    )
    check_display(design)
