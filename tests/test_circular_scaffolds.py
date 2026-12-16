"""Closed scaffolds are explicit, editable topology, independent of routing."""

import pytest
from fastapi import HTTPException

from backend.api import headless_build as editor, state
from backend.api.doc_context import _skip_geometry
from backend.api.part_proof_commands import dependencies, execute
from backend.api.routes_cluster_join import apply, preview
from backend.core.backbone_continuations import backbone_continuation_edges
from backend.core.design_geometry import _geometry_for_design
from backend.core.models import Design, LatticeType
from backend.core.oxdna_preparation_inputs import capture_archive
from backend.core.part_history_contract import assess_part_history
from backend.core.topology_integrity import junction_errors, occupancy_errors
from backend.physics.oxdna_interface import topology_rows
from tests.test_brace import request, source


@pytest.fixture
def braced(request):
    lattice = getattr(request, "param", LatticeType.SQUARE)
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(lattice):
            yield lattice
    finally:
        _skip_geometry.reset(token)


def make_brace(lattice):
    design = source("A", lattice=lattice)
    body = request(design, "A")
    proposal = preview(body)
    assert proposal["valid"], proposal["errors"]
    apply(body.model_copy(update={"preview_token": proposal["preview_token"]}))
    saved = state.get_or_404()
    assert len(proposal["nicks"]) == 8
    assert len(proposal["circular_scaffolds"]) == 8
    assert proposal["circular_scaffolds"] == [s.id for s in saved.strands if s.circular]
    assert all(s.is_scaffold for s in saved.strands if s.circular)
    return saved


def check_history(design):
    saved = Design.model_validate_json(design.model_dump_json())
    assert not junction_errors(saved) and not occupancy_errors(saved)
    assert saved.strands == design.strands
    proof = assess_part_history(saved, execute=execute, dependencies=dependencies)
    assert proof["status"] == "verified", proof


@pytest.mark.parametrize(
    "braced,manual",
    [(LatticeType.SQUARE, False), (LatticeType.HONEYCOMB, False), (LatticeType.HONEYCOMB, True)],
    indirect=["braced"],
)
def test_route_through_every_brace_ring(braced, manual):
    from backend.core.corner_scaffold_policy import CORNER_CROSSOVER_CLEARANCE_BP
    from backend.core.phase_miter_ports import port_intervals
    from backend.core.sequences import domain_bp_range

    d = make_brace(braced)
    before = backbone_continuation_edges(d)

    def occupied(strands):
        return {(dom.helix_id, bp, dom.direction) for s in strands
                for dom in s.domains for bp in domain_bp_range(dom)}

    original = occupied(d.scaffolds())
    if manual:
        # Reproduce the three reciprocal exchanges from the edited A Brace.
        for a, b, nick_a, nick_b in [(35, 39, 72, 71), (39, 38, 78, 79), (38, 42, 61, 60)]:
            h, k = d.helices[a], d.helices[b]
            for bp in sorted((nick_a, nick_b), reverse=True):
                d = editor.place_crossover(
                    (h.id, bp, h.direction), (k.id, bp, k.direction), nick_a, nick_b)
        assert sum(s.circular for s in d.scaffolds()) == 5
        assert occupied(d.scaffolds()) == original
        check_history(d)

    routed = editor.auto_scaffold()
    assert routed.feature_log[-1].params["connection_routing"] == 4
    assert backbone_continuation_edges(routed) == before
    strand, = routed.scaffolds()
    assert not strand.circular
    assert original <= occupied([strand])
    for xo in routed.crossovers:
        for half in [xo.half_a, xo.half_b]:
            for lo, hi in port_intervals(d.find_helix(half.helix_id)):
                assert max(lo - half.index, half.index - hi) > CORNER_CROSSOVER_CLEARANCE_BP
    stapled = editor.full_autostaple()
    assert [(s.id, s.domains, s.circular) for s in stapled.scaffolds()] == [
        (s.id, s.domains, s.circular) for s in routed.scaffolds()
    ]
    assert not any(s.circular for s in stapled.strands if not s.is_scaffold)
    check_history(stapled)


@pytest.mark.parametrize("braced", [LatticeType.HONEYCOMB], indirect=True)
def test_legacy_margin_replays_and_new_routing_reaches_the_remaining_rings(braced, monkeypatch):
    from backend.api import routes_scaffold_routing as routes

    make_brace(braced)
    params = routes._routing_params
    with monkeypatch.context() as old:
        # Author a v2 operation through the normal command with its original settings.
        old.setattr(routes, "_routing_params", lambda *a, **kw: {
            **params(*a, **kw), "connection_routing": 2})
        previous = editor.auto_scaffold()
    assert sum(s.circular for s in previous.scaffolds()) == 4
    check_history(previous)
    current = editor.auto_scaffold()
    assert len(current.scaffolds()) == 1 and not current.scaffolds()[0].circular
    check_history(current)


def test_explicit_topology_nick_and_reclose(braced):
    d = make_brace(braced)
    nick = d.feature_log[-1].params["solution"]["nicks"][0]
    ring = next(s for s in d.strands if s.circular)
    records = [r for r in _geometry_for_design(d) if r["strand_id"] == ring.id]
    assert records and not any(
        r["is_five_prime"] or r["is_three_prime"] for r in records
    )
    from backend.core.atomistic import build_atomistic_model

    model = build_atomistic_model(d, _emit_strand_ids={ring.id})
    first, last = ring.domains[0], ring.domains[-1]
    atoms = {
        (a.helix_id, a.bp_index, a.name): a.serial
        for a in model.atoms
        if a.strand_id == ring.id
    }
    assert (
        atoms[last.helix_id, last.end_bp, "O3'"],
        atoms[first.helix_id, first.start_bp, "P"],
    ) in model.bonds
    rows, _ = topology_rows(d)
    indices = [i for i, row in enumerate(rows) if row[0] == d.strands.index(ring) + 1]
    assert len(indices) == len(records)
    assert rows[indices[-1]][2] == indices[0] and rows[indices[0]][3] == indices[-1]
    sequence = ("ACGT" * len(indices))[: len(indices)]
    assigned = editor.assign_scaffold_sequence(
        custom_sequence=sequence, strand_id=ring.id
    )
    assert assigned.find_strand(ring.id).sequence == sequence
    dom = ring.domains[0]
    step = 1 if dom.start_bp < dom.end_bp else -1
    site = (dom.helix_id, dom.start_bp + 2 * step, dom.direction)
    opened = editor.nick(*site)
    assert len(opened.strands) == len(d.strands)
    strand = opened.find_strand(ring.id)
    assert not strand.circular and strand.domains[-1].end_bp == site[1]
    assert strand.domains[0].start_bp == site[1] + step
    assert strand.sequence == sequence[3:] + sequence[:3]
    closed = editor.ligate(*site)
    assert closed.find_strand(ring.id).circular
    assert closed.find_strand(ring.id).sequence == strand.sequence
    check_history(closed)
    original = ring.domains[-1]
    again = editor.nick(original.helix_id, original.end_bp, original.direction)
    assert not again.find_strand(ring.id).circular
    assert again.find_strand(ring.id).sequence == sequence
    with pytest.raises(HTTPException, match="itself"):
        editor.ligate(nick["helix_id"], nick["three_prime_bp"], nick["direction"])
    check_history(again)


def test_deleting_one_junction_opens_one_ring(braced):
    bundle = editor.create_bundle([[0, 0], [0, 1]], 64, lattice=braced)
    first, second = bundle.scaffolds()
    joined = editor.force_ligate(first.id, second.id)
    dom = first.domains[0]
    site = (dom.helix_id, 30, dom.direction)
    cut = editor.nick(*site)
    left, right = sorted(cut.scaffolds(), key=lambda s: len(s.domains))
    editor.force_ligate(right.id, left.id)
    design = editor.ligate(*site)
    ring, = design.scaffolds()
    assert ring.circular
    assert capture_archive(design).find_strand(ring.id).circular
    junction = joined.forced_ligations[0]
    opened = editor.delete_forced_ligation(junction.id)
    strand, = opened.scaffolds()
    assert strand.id == ring.id and not strand.circular
    assert strand.domains[0].start_bp == junction.five_prime_bp
    assert strand.domains[-1].end_bp == junction.three_prime_bp
    check_history(opened)


@pytest.mark.parametrize(
    "braced", [LatticeType.SQUARE, LatticeType.HONEYCOMB], indirect=True
)
def test_autostaple_before_scaffold_routing(braced):
    d = make_brace(braced)
    stapled = editor.full_autostaple()
    assert [s for s in stapled.scaffolds() if s.circular] == [
        s for s in d.scaffolds() if s.circular
    ]
    check_history(stapled)
