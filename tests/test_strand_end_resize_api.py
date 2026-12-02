from backend.api import state as design_state
from backend.api.main import app
from backend.api.crud import (
    StrandEndResizeEntry,
    StrandEndResizeRequest,
    strand_end_resize,
)
from backend.core.constants import BDNA_RISE_PER_BP
from backend.core.models import (
    Design,
    Direction,
    Domain,
    Helix,
    LatticeType,
    Strand,
    StrandType,
    Vec3,
)


def setup_function():
    design_state.clear_history()


def teardown_function():
    design_state.clear_history()


def _single_helix_design() -> Design:
    helix = Helix(
        id="h0",
        axis_start=Vec3(x=0, y=0, z=0),
        axis_end=Vec3(x=0, y=0, z=50 * BDNA_RISE_PER_BP),
        length_bp=50,
        bp_start=0,
    )
    scaffold = Strand(
        id="scaf",
        strand_type=StrandType.SCAFFOLD,
        domains=[
            # Antiparallel to the staple: one base per (helix, bp, direction) slot.
            Domain(helix_id="h0", start_bp=41, end_bp=0, direction=Direction.REVERSE)
        ],
    )
    staple = Strand(
        id="stap",
        strand_type=StrandType.STAPLE,
        domains=[
            Domain(helix_id="h0", start_bp=5, end_bp=35, direction=Direction.FORWARD)
        ],
    )
    return Design(
        helices=[helix], strands=[scaffold, staple], lattice_type=LatticeType.HONEYCOMB
    )


def test_strand_end_resize_route_returns_geometry_and_axes():
    design_state.set_design(_single_helix_design())

    registered_methods = {
        method
        for route in app.routes
        if getattr(route, "path", None) == "/api/design/strand-end-resize"
        for method in getattr(route, "methods", set())
    }
    assert "POST" in registered_methods

    body = strand_end_resize(
        StrandEndResizeRequest(
            entries=[
                StrandEndResizeEntry(
                    strand_id="stap", helix_id="h0", end="3p", delta_bp=10
                ),
            ]
        )
    )
    assert body["design"]["strands"]
    assert body["nucleotides"]
    assert body["helix_axes"]
    staple = next(s for s in body["design"]["strands"] if s["id"] == "stap")
    assert staple["domains"][-1]["end_bp"] == 45


def test_strand_end_resize_returns_partial_geometry_for_changed_helix_only():
    """Resize must ship only the touched helix's geometry + axes (perf path),
    not recompute the whole design — a full recompute is several seconds on large
    designs. Regressing to the full path would drop these flags."""
    design_state.set_design(_single_helix_design())

    body = strand_end_resize(
        StrandEndResizeRequest(
            entries=[
                StrandEndResizeEntry(
                    strand_id="stap", helix_id="h0", end="3p", delta_bp=4
                ),
            ]
        )
    )

    # Partial-geometry contract.
    assert body["partial_geometry"] is True
    assert body["changed_helix_ids"] == ["h0"]
    # Every returned nucleotide is on the changed helix only.
    assert body["nucleotides"]
    assert {n["helix_id"] for n in body["nucleotides"]} == {"h0"}
    # Axes are shipped (resize grows/shrinks the axis) and only for the changed helix.
    assert [ax["helix_id"] for ax in body["helix_axes"]] == ["h0"]


def _two_helix_design() -> Design:
    """h0 is resized; h1 keeps a deliberately longer track (0–99) than its strand (0–41)."""
    design = _single_helix_design()
    h1 = Helix(id="h1", axis_start=Vec3(x=2.25, y=0, z=0), axis_end=Vec3(x=2.25, y=0, z=100 * BDNA_RISE_PER_BP),
               length_bp=100, bp_start=0)
    other = Strand(id="other", strand_type=StrandType.STAPLE,
                   domains=[Domain(helix_id="h1", start_bp=0, end_bp=41, direction=Direction.FORWARD)])
    return design.copy_with(helices=[*design.helices, h1], strands=[*design.strands, other])


def test_resize_refits_only_the_resized_helix_and_records_the_scope():
    from backend.api.crud import _build_strand_end_resize

    design_state.set_design(_two_helix_design())
    entry = StrandEndResizeEntry(strand_id="stap", helix_id="h0", end="3p", delta_bp=20)
    strand_end_resize(StrandEndResizeRequest(entries=[entry]))
    design = design_state.get_or_404()
    h0, h1 = design.find_helix("h0"), design.find_helix("h1")
    assert (h0.bp_start, h0.length_bp) == (0, 56)   # grown to cover the staple's new 3′ end (bp 55)
    assert (h1.bp_start, h1.length_bp) == (0, 100)  # untouched helix keeps its longer track
    from backend.core.part_history_proof import command_rows
    kind, params = [(k, p) for _, k, p in command_rows(design, 100)][-1]
    assert kind == "strand-end-resize" and params["refit"] == "touched"

    # Older recorded rows carry no scope and keep the legacy refit of every helix on replay.
    legacy = StrandEndResizeRequest.model_validate({"entries": [entry.model_dump()]})
    assert legacy.refit == "all"
    replayed = _build_strand_end_resize(_two_helix_design(), legacy)
    assert (replayed.find_helix("h1").bp_start, replayed.find_helix("h1").length_bp) == (0, 42)
