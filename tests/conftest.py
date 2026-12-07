"""
Shared pytest fixtures and hooks.
"""

import json
import os

import pytest

pytest_plugins = ["tools.native_placement_audit.pytest_plugin"]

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

# ── No live RunPod connection from a test (module import time, before any app) ───
# ``main.lifespan`` now auto-connects RunPod from the stored key, which would mean real
# network calls to rest.runpod.io — and, far worse, the orphan REAPER running against the
# real account from a test run. Any test that wants the path exercises
# ``routes_runpod.autoconnect`` directly with a mock transport.
os.environ.setdefault("NADOC_RUNPOD_AUTOCONNECT", "0")


# ── Workspace isolation (autouse) ────────────────────────────────────────────────
# The single source of truth for the on-disk design library is
# ``backend.api.assembly._WORKSPACE_DIR``.  Every server-side write path that can
# create loose ``.nadoc`` / ``.nass`` files reads it *dynamically*:
#   • ``_replace_instance_design`` — auto-saves an inline part as ``<name>_N.nadoc``
#     (the source of the ``Bundle_N.nadoc`` clutter: an inline part's design name
#     defaults to "Bundle", so the overhang-extrude / part-editor / loadout / seek
#     endpoints each drop a ``Bundle_N.nadoc`` into the real repo ``workspace/``).
#   • ``/assembly/save`` and ``/design/save-workspace`` (via the ``_asm`` alias).
# Application startup also retains an imported copy for its audit log, session
# cache, and background MD supervisor. Isolate both before any TestClient lifespan.
# Tests that need their own workspace
# (or the real one) just ``monkeypatch.setattr(assembly, "_WORKSPACE_DIR", ...)``
# again; a function-scoped monkeypatch runs after this autouse fixture and wins.
@pytest.fixture(scope="module", autouse=True)
def _isolate_module_workspace(tmp_path_factory):
    # Module-scoped TestClient lifespans run before function-scoped fixtures.
    from tests.workspace_isolation import isolated_startup_workspace

    with isolated_startup_workspace(tmp_path_factory.mktemp("module-workspace")) as ws:
        yield ws


@pytest.fixture(autouse=True)
def _isolate_workspace(tmp_path_factory, monkeypatch):
    from backend.api import assembly, main

    ws = tmp_path_factory.mktemp("workspace")
    monkeypatch.setattr(assembly, "_WORKSPACE_DIR", ws)
    monkeypatch.setattr(main, "_WORKSPACE_DIR", ws)
    monkeypatch.setenv("NADOC_DISPLAY_CACHE_DIR", str(ws / "display-cache"))
    yield
    from backend.api.corner_background import shutdown
    shutdown()


def make_minimal_design(
    *,
    n_helices: int = 1,
    helix_length_bp: int = 42,
    lattice: LatticeType = LatticeType.HONEYCOMB,
    with_scaffold: bool = True,
    with_staple: bool = True,
) -> Design:
    """Minimal fixture: 1–2 honeycomb/square helices, optional scaffold + staple
    spanning a single domain each. Used by tests that need a valid Design but
    don't care about the topology specifics. Larger or bespoke designs should
    be built inline.
    """
    if n_helices not in (1, 2):
        raise ValueError("n_helices must be 1 or 2")

    helices = [
        Helix(
            id=f"h{i}",
            axis_start=Vec3(x=i * 2.5, y=0.0, z=0.0),
            axis_end=Vec3(x=i * 2.5, y=0.0, z=helix_length_bp * BDNA_RISE_PER_BP),
            length_bp=helix_length_bp,
            bp_start=0,
        )
        for i in range(n_helices)
    ]

    strands = []
    if with_scaffold:
        strands.append(
            Strand(
                id="scaf",
                strand_type=StrandType.SCAFFOLD,
                domains=[
                    Domain(
                        helix_id="h0",
                        start_bp=0,
                        end_bp=helix_length_bp - 1,
                        direction=Direction.FORWARD,
                    )
                ],
            )
        )
    if with_staple:
        # Per backend/core/sequences.py:84-95 convention: REVERSE direction
        # requires start_bp > end_bp so domain_bp_range traverses high→low.
        # (Pass 8-C fix; previously start_bp=0 silently yielded empty range.)
        strands.append(
            Strand(
                id="stap",
                strand_type=StrandType.STAPLE,
                domains=[
                    Domain(
                        helix_id="h0",
                        start_bp=helix_length_bp - 1,
                        end_bp=0,
                        direction=Direction.REVERSE,
                    )
                ],
            )
        )

    return Design(helices=helices, strands=strands, lattice_type=lattice)


# ── Test-design builders ───────────────────────────────────────────────────────────
# These rebuild common bundle designs by replaying their `bundle-create` +
# `extrude-continuation` feature-log ops through the same core builders the app's
# /design/bundle and /design/bundle-continuation endpoints call.  The produced
# topology tracks how the app actually constructs designs, so tests can consume a
# built design instead of a committed `.nadoc` blob that can be silently corrupted.
#
# Cell layouts are taken VERBATIM from real designs' feature logs (cited per
# constant) — never hand-derived, per the "ask first about topology" rule.

# 4×4 SQUARE teeth bundle — tests/fixtures/teeth.nadoc.  First 8 cells are the
# columns extruded on every pass (long teeth); all 16 appear on the wide passes.
TEETH_CELLS = [
    (0, 0),
    (0, 1),
    (0, 2),
    (0, 3),
    (1, 3),
    (1, 2),
    (1, 1),
    (1, 0),
    (2, 0),
    (2, 1),
    (2, 2),
    (2, 3),
    (3, 3),
    (3, 2),
    (3, 1),
    (3, 0),
]
# Pass widths after the initial 16-cell create — alternating narrow/wide is the
# tooth profile (see teeth.nadoc feature_log).
TEETH_PASSES = [8, 16, 8, 16, 8]

# 6-helix honeycomb ring — common across many real designs (workspace/6hb_3dprint,
# u6hb, OH6hb_test, Belt_segment_v1 all share these cells).
SIX_HB_CELLS = [(0, 1), (1, 1), (1, 2), (1, 3), (0, 3), (0, 2)]

# 18-helix honeycomb bundle — tests/fixtures/18hb_fixture.nadoc.
EIGHTEEN_HB_CELLS = [
    (1, 3),
    (0, 3),
    (0, 2),
    (0, 1),
    (1, 1),
    (1, 2),
    (2, 2),
    (2, 1),
    (3, 1),
    (3, 2),
    (3, 3),
    (2, 3),
    (2, 4),
    (2, 5),
    (2, 6),
    (1, 6),
    (1, 5),
    (1, 4),
]

# mini_hinge base — workspace/mini_hinge.nadoc bundle-create: two 4×2 SQUARE
# blocks at rows 0–1 and 4–5 (the gap between them is the hinge).  This is only
# the initial extrusion; the file's later routing/flexible/overhang ops are NOT
# reproduced here.
MINI_HINGE_CELLS = [
    (0, 0),
    (0, 1),
    (0, 2),
    (0, 3),
    (1, 3),
    (1, 2),
    (1, 1),
    (1, 0),
    (4, 0),
    (4, 1),
    (4, 2),
    (4, 3),
    (5, 3),
    (5, 2),
    (5, 1),
    (5, 0),
]


def build_extruded_bundle(
    cells,
    length_bp: int,
    *,
    lattice: LatticeType,
    name: str = "Bundle",
    plane: str = "XY",
    strand_filter: str = "both",
    passes=(),
) -> Design:
    """Build a bundle (+ N extrude passes) through the headless construction API.

    Thin wrapper over ``backend.api.headless_build.build_bundle`` — i.e. the same
    route handlers the UI's bundle/extrude tools call, run mouse-free in an
    isolated throwaway document.  Designs therefore carry a real, replayable
    ``feature_log`` (one bundle-create + one extrude-continuation per pass), just
    like a design built by clicking.

    Parameters
    ----------
    cells, length_bp, lattice, name, plane, strand_filter:
        The initial bundle-create (see ``make_bundle_design``).
    passes:
        Extrude-continuation passes off the blunt ends.  Each entry is an ``int``
        n (extrude ``cells[:n]``) or an explicit cell list; pass *i* (1-based)
        extrudes at ``offset_nm = i × length_bp × rise`` (the teeth pattern).
        Empty for a single-create design (6hb / 18hb / mini_hinge base).
    """
    from backend.api.headless_build import build_bundle

    return build_bundle(
        cells,
        length_bp,
        lattice=lattice,
        name=name,
        plane=plane,
        strand_filter=strand_filter,
        passes=passes,
    )


def make_teeth_design() -> Design:
    """Rebuild tests/fixtures/teeth.nadoc (4×4 SQUARE, 42 bp, 5 alternating passes).

    Pinned against the committed file by ``test_teeth_builder_matches_fixture``:
    canonical topology equality + identical seamed/seamless routed output.
    """
    return build_extruded_bundle(
        TEETH_CELLS,
        42,
        lattice=LatticeType.SQUARE,
        name="teeth",
        passes=TEETH_PASSES,
    )


def make_6hb_design(length_bp: int = 42) -> Design:
    """6-helix honeycomb bundle (single create).  Default 42 bp."""
    return build_extruded_bundle(
        SIX_HB_CELLS,
        length_bp,
        lattice=LatticeType.HONEYCOMB,
        name="6hb",
    )


def make_deposition_chain_design() -> Design:
    """6hb bundle carrying ONE authored 3-stage oxDNA chain-sim project.

    Deterministic replacement for the old gitignored ``workspace/6hbx100_1xT.nadoc``
    (workspace/ isn't synced across the two computers, so a test bound to it failed on
    the machine that never authored the file — the source of the 6 chain-completion
    failures).  Builds the SAME authored lineage
    ``relax -> production[field+surface] -> production[field+surface+anchors]`` the
    file shipped, mouse-free, so ``test_chain_completion_e2e`` can drive it.

    The uniform field points anti-parallel INTO the surface normal — a legal deposition
    setup: the hard surface holds the field (see ``surface_opposes_field``), so the two
    production stages need no strand anchor to pass ``create_md_chain`` validation.
    Stage 2 additionally pins a real staple-strand anchor.

    The design is fully ROUTED (auto-scaffold-seamed → auto-crossover → auto-break) and
    SEQUENCED (M13 scaffold + Watson-Crick staples), so the real oxDNA-export path
    (``test_full_chain_runs_end_to_end_with_a_mock_binary``) sees no undefined bases.
    """
    from backend.api import headless_build as hb
    from backend.api import state as design_state
    from backend.core.models import ChainSimProject, ChainSimStage
    from backend.core.sequences import (
        assign_scaffold_sequence,
        assign_staple_sequences,
    )

    with hb.scratch_session(LatticeType.HONEYCOMB):
        hb.create_bundle(SIX_HB_CELLS, 42, lattice=LatticeType.HONEYCOMB, name="6hb")
        hb.auto_scaffold(seamless=False)
        hb.auto_crossover()
        hb.auto_break()
        d = design_state.get_or_404().model_copy(deep=True)
    for sid in [s.id for s in d.strands if s.strand_type == StrandType.SCAFFOLD]:
        d, _, _ = assign_scaffold_sequence(d, "M13mp18", strand_id=sid)
    d = assign_staple_sequences(d)
    d.metadata.name = "6hbx100_1xT"
    field = {"field_pN": 5.0, "dir": [0.0, 0.0, -1.0]}
    surface = {"dir": [0.0, 0.0, 1.0]}  # normal opposes the field → holds the structure
    anchor_strand = next(
        (s.id for s in d.strands if s.strand_type == StrandType.STAPLE),
        d.strands[0].id if d.strands else "s1",
    )
    stages = [
        ChainSimStage(engine="oxdna", protocol="relax", label="relax"),
        ChainSimStage(
            engine="oxdna",
            protocol="production",
            label="deposition",
            field=field,
            surface=surface,
        ),
        ChainSimStage(
            engine="oxdna",
            protocol="production",
            label="deposition+anchor",
            field=field,
            surface=surface,
            anchors=[{"kind": "domain", "strand_id": anchor_strand, "domain_index": 0}],
        ),
    ]
    d.chain_sim_projects = [ChainSimProject(name="Deposition", stages=stages)]
    return d


def make_6hb_curved_design(length_bp: int = 192) -> Design:
    """6-helix honeycomb bundle bent into a Dietz curve via loop/skip marks.

    Deterministic replacement for the old gitignored ``workspace/6hb_curved.nadoc``
    (workspace/ isn't synced across the two computers, so any test bound to it
    drifted).  Builds a plain 192-bp 6hb, then applies ``bend_loop_skips`` at
    R=40 nm over the interior span — which lands exactly 18 loops + 18 skips and a
    predicted radius of ~35 nm (the ~36 nm Dietz regime the curvature check pins).
    """
    from backend.core.loop_skip_calculator import apply_loop_skips, bend_loop_skips

    d = make_6hb_design(length_bp=length_bp)
    hel = d.helices
    bp0 = min(h.bp_start for h in hel)
    bpN = min(h.bp_start + h.length_bp for h in hel)
    mods = bend_loop_skips(hel, bp0 + 5, bpN - 5, 40.0, direction_deg=0.0, design=d)
    return apply_loop_skips(d, mods)


def make_18hb_design(length_bp: int = 388) -> Design:
    """18-helix honeycomb bundle — matches tests/fixtures/18hb_fixture.nadoc at 388 bp."""
    return build_extruded_bundle(
        EIGHTEEN_HB_CELLS,
        length_bp,
        lattice=LatticeType.HONEYCOMB,
        name="18hb",
    )


def make_18hb_routed_design(length_bp: int = 388) -> Design:
    """Fully-routed 18hb: bundle-create → auto-scaffold-seamed → auto-crossover → auto-break.

    The mouse-free equivalent of the old gitignored ``workspace/18hb.nadoc`` —
    a scaffold-routed, crossover'd, staple-broken precursor — built in an isolated
    scratch session via the headless auto-op wrappers.  Deterministic, so tests
    that assert routed specifics can pin against it.
    """
    from backend.api import headless_build as hb
    from backend.api import state as design_state

    with hb.scratch_session(LatticeType.HONEYCOMB):
        hb.create_bundle(
            EIGHTEEN_HB_CELLS,
            length_bp,
            lattice=LatticeType.HONEYCOMB,
            name="18hb",
        )
        hb.auto_scaffold(seamless=False)
        hb.auto_crossover()
        hb.auto_break()
        return design_state.get_or_404().model_copy(deep=True)


def make_mini_hinge_base_design(length_bp: int = 84) -> Design:
    """mini_hinge initial bundle: two 4×2 SQUARE blocks (rows 0–1, 4–5).

    Only the base geometry — the file's routing/flexible/overhang ops are not replayed.
    """
    return build_extruded_bundle(
        MINI_HINGE_CELLS,
        length_bp,
        lattice=LatticeType.SQUARE,
        name="mini_hinge",
    )


# ── Overhang placement (single validated source of truth) ────────────────────────
# Tests historically re-implemented "find a staple end + free neighbour" several
# times. These two
# helpers delegate to the validated oracle (overhang_candidate_error) so test
# overhangs land exactly where the app's overhang tool would offer them.


def valid_overhang_sites(design: Design) -> list[dict]:
    """Every placement the UI overhang tool would offer on *design*.

    Returns dicts ``{helix_id, bp_index, direction, is_five_prime, neighbor_row,
    neighbor_col}`` for each staple 5′/3′ end × surrounding cell that passes the
    validated gate (canonical crossover phase/direction + adjacency + vacant-at-Z). The
    oracle does the geometry, so we just enumerate candidate cells and let it filter.
    """
    from backend.core.lattice import overhang_candidate_error
    from backend.core.models import StrandType

    helix_by_id = {h.id: h for h in design.helices}
    sites: list[dict] = []
    seen: set[tuple] = set()
    for s in design.strands:
        if s.strand_type != StrandType.STAPLE or not s.domains:
            continue
        first, last = s.domains[0], s.domains[-1]
        for hid, bp, direc, is5 in (
            (first.helix_id, first.start_bp, first.direction, True),
            (last.helix_id, last.end_bp, last.direction, False),
        ):
            helix = helix_by_id.get(hid)
            if helix is None or helix.grid_pos is None:
                continue
            r, c = helix.grid_pos
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    key = (hid, bp, direc, is5, nr, nc)
                    if key in seen:
                        continue
                    seen.add(key)
                    if (
                        overhang_candidate_error(design, helix, bp, direc, nr, nc)
                        is None
                    ):
                        sites.append(
                            dict(
                                helix_id=hid,
                                bp_index=bp,
                                direction=direc,
                                is_five_prime=is5,
                                neighbor_row=nr,
                                neighbor_col=nc,
                            )
                        )
    return sites


def extrude_valid_overhang(design: Design, length_bp: int = 12) -> tuple[Design, str]:
    """Extrude an overhang at the first valid candidate; return (design, overhang_id).

    Raises AssertionError if *design* has no valid overhang site.
    """
    from backend.core.lattice import make_overhang_extrude

    for site in valid_overhang_sites(design):
        out = make_overhang_extrude(
            design,
            site["helix_id"],
            site["bp_index"],
            site["direction"],
            site["is_five_prime"],
            site["neighbor_row"],
            site["neighbor_col"],
            length_bp,
        )
        new_helix_ids = {h.id for h in out.helices} - {h.id for h in design.helices}
        new_helix_id = next(iter(new_helix_ids))
        new_ovhg = next(o for o in out.overhangs if o.helix_id == new_helix_id)
        return out, new_ovhg.id
    raise AssertionError("design has no valid overhang site")


# ---------------------------------------------------------------------------
# Slow-test registry (auto-applies the ``slow`` marker)
#
# A handful of tests drive REAL simulation binaries (oxDNA/oxpy, GROMACS, the
# protein fork) or parse on-disk MD trajectories with MDAnalysis. They cost
# seconds each and dominate suite wall time; everything else is sub-100ms.
#
# Rather than scatter ``@pytest.mark.slow`` across ~45 call sites (and silently
# rot as new heavy tests appear), the heavy tests are listed here in ONE place
# and marked at collection time. ``just test-fast`` runs ``-m "not slow"`` to
# skip them for the tight dev loop; ``just test`` runs everything.
#
# To refresh after adding/renaming heavy tests, run the suite with
# ``--durations=0`` and fold any new >=~2s "call" entries into the sets below.
# (Pre-existing inline ``@pytest.mark.slow`` decorators are still honored too.)
# ---------------------------------------------------------------------------

# Whole modules where every test is a heavy real-sim / trajectory test.
_SLOW_MODULES = {
    "test_oxdna_vmmc_periodic",  # Compiles the native periodic-image proposal predicate.
    "test_part_routing_large_history",  # 18HB lifecycle + fresh-process cold proofs (12–15 s each)
    "test_native_connectivity_proof",  # native pipeline/edit + two spawned cold proofs in each case (5.04 s)
    "test_native_join_proof",  # real two-cluster Join/edit + two independent spawned proofs (5.41 s)
    "test_generated_commands",  # shared real origami build + fixed-center attachment fitting
    "test_generated_fork_proof",  # two cold workers + real fork routing/curvature and edited suffix (5.85 s)
    # Every HMC check launches the real CUDA Chudoba oxDNA engine; the harmonic
    # distribution samples 5,000 trajectories (185,000 integration steps).
    "test_chudoba_hmc",
    "test_chudoba_math",  # shared C++ compilation fixture exceeded 5 s (6.18 s)
    # Every test launches the real Chudoba oxDNA CPU/CUDA engine. Snapshot
    # sampling and cutoff probes reached 5.58–10.61 s in the merge fast gate.
    "test_chudoba_engine",
    "test_md_trajectory",
    "test_md_display_ready_live",  # generated 18HB/7200-nt PSF + live display load
    # Setup-dominated: a ~16 s module/class-scoped fixture that EVERY test pays,
    # so per-test marking wouldn't help — the whole file is slow.
    "test_md_pipeline",
    "test_atomistic_round_trip",  # shared fixture runs native GROMACS EM (~11 s)
    # SNUPI native FEM shape predictor — numeric eigen/Newton/Langevin solves on real
    # designs. Each of these files totals 45–130 s of solve time, and `--dist loadfile`
    # pins a file to ONE worker, so any of them alone would blow the 60 s fast budget.
    # Relegated whole-file (area "cando"): the fast tests they still contain are a
    # small minority of the file's cost and marking them individually saves nothing.
    "test_snupi_element",  # ~127 s: assembles + solves the SNUPI stiffness matrix
    "test_snupi_dynamics",  # ~85 s: GJF Langevin sampling runs (kT K^-1 covariance)
    "test_snupi_corotational",  # ~47 s: nonlinear co-rotational Newton iterations
    # Golden CG→atomistic display-split parity: each parametrized builder does a routed
    # 6hb build (auto_scaffold/crossover/break) + multiple all-atom atomistic
    # reconstructions (~3.7–3.9 s standalone; the first case trips past the per-test
    # budget under cold imports + first-time atomistic-cache warming on a nice-10 busy
    # CPU). Same heavy-atomistic family as test_atomistic / test_oxdna_relaxation; the
    # whole file is atomistic reconstruction work, so relegate it whole (area "atomistic").
    "test_atomistic_display_split",
    # Production-v7 crossover placement oracle: each case builds two full atomistic
    # models and runs whole-model clash/bond/ring diagnostics against owner-authored
    # 2xT design fixtures. The fixtures are intentionally workspace-local and the
    # reconstruction is far beyond the fast-suite budget, so keep the entire contract
    # in the dedicated atomistic slow group.
    "test_two_base_default",
    # Setup-dominated API modules: the first surviving test starts the complete FastAPI
    # lifespan (workspace scan, cache restore, supervisors). Under the real xdist fast
    # suite that setup is consistently >5 s; marking one method only moves the same
    # module-scoped cost to its next sibling, so relegate the files as units.
    "test_routes_runpod",
    "test_engines_ws",
    # Real solvated PSF+DCD: parses a 32 MB topology, then runs the neighbour-grid
    # hydration-shell search per frame. Every test in the file needs that universe.
    "test_md_solvent_extraction",
}

# Whole test CLASSES that share an expensive class-scoped fixture (the build runs
# once in ``setup`` for the first surviving test, so marking individual tests
# wouldn't help — the cost just hops to a sibling). Match by bare class name.
#   • TestSyntheticRoundTrip / TestRoutedPrimitiveIntegration — test_mrdna_pipeline:
#     each does a full mrDNA round-trip build in a ~26–32 s class-scoped fixture.
#   • TestMinimize3ExtraBase — test_atomistic_minimisers: real 3-extra-base minimise
#     (marked by class because its methods have generic names like ``test_cache_path``
#     that would over-match same-named tests in other files if listed individually).
_SLOW_CLASSES = {
    "TestSyntheticRoundTrip",
    "TestRoutedPrimitiveIntegration",
    "TestMinimize3ExtraBase",
    # Nine smoke assertions each launch a real OpenMM CPU minimization + NVT run
    # (21-bp all-atom DNA, Amber14/GBNeck2), measured at 25.59--40.84 s apiece.
    # The class is intentionally integration coverage; keep it together in the MD
    # slow group rather than letting its setup/runtime hop between sibling methods.
    "TestOpenMMSmoke",
}

# Individual heavy tests (>=~2s call time) living in otherwise-fast modules.
_SLOW_TESTS = {
    # Composition/registration for D014 and exhaustive sequence search on five sources.
    "test_d014_false_positive_spans_are_classified_as_scaffold",
    "test_five_publication_sequence_searches",
    # Full 12-tether JJ_Hinge constrained solve: 12.62 s; small fixtures stay fast.
    "test_local_jj_hinge_numeric_regression_is_read_only",
    # Compiles and executes the native NAMD electrode harness.
    "test_compiled_electrode_forces_match_slab_confinement_and_springs",
    # November 14 FAST: two cold recipe replay workers plus edit/undo/redo
    # take 5.89s. Keep independent-process provenance coverage in slow+headless.
    "test_generated_branch_cold_replay_edit_and_undo",
    # November 14 FAST: real subprocess lifecycle with mock oxDNA binaries.
    # Detached launch/ownership plus intentional stage delays: 6.41s; multistage
    # relaxation/field/production and geometry recovery: 5.18–5.51s. Keep their
    # integration coverage in slow+oxdna; no physical simulation is involved.
    "test_detached_worker_advances_after_launcher_exit",
    "test_field_validation_oracle_passes_with_deflecting_mock",
    "test_relaxed_measurement_inter_helix_spacing_fires_on_wrong_target",
    "test_build_field_specimen_is_field_ready",
    "test_append_production_after_completion",
    # November 13 FAST: the shared receiver fixture compiles a real C++ binary
    # (6.30 s charged to its first test). Keep every receiver user together so
    # compilation does not simply move to another fast test; pure Python stays fast.
    "test_native_receives_exact_packets_and_rejects_partial_and_oversized",
    "test_pending_packet_is_not_overwritten_before_native_takes_it",
    "test_control_channel_preserves_text_bytes",
    "test_native_negotiates_transform_support_without_changing_packet_bytes",
    # November 9 FAST: compiles and executes a C++ recorder probe (5.12 s).
    "test_native_recorder_is_opt_in_and_exclusive",
    # November 1 FAST: nine HTTP mutations, history edit, and independent proofs
    # take 5.31–5.49 s. Keep lightweight connection refusal tests in FAST.
    "test_http_lifecycle_and_metadata_history_edit",
    # October 28 FULL: real native packing/upgrade and multiple independent
    # worker replays (26.76s/6.09s/5.59s); lightweight refusal tests stay fast.
    "test_explicit_coating_upgrade_rebuilds_old_pin_even_after_coating_removal",
    "test_public_coating_submission_uses_real_worker_then_one_commit_and_cold_replay",
    "test_spawned_mixed_batch_then_independent_cold_replay_survive_json_and_poisoned_recovery",
    # Existing native preview workers and real lease/commit cancellation paths
    # exceeded 5s in FULL. Classification retains all focused and FULL coverage.
    "test_feedback_only_evaluation_keeps_prefix_identity_and_no_geometry",
    "test_expiry_during_commit_cannot_outlive_lease_permit",
    "test_real_worker_sweep_creation_and_upstream_extrusion_edit",  # spawned native workers, 5.09 s
    "test_real_file_recover_edit_append_undo_redo_and_reload",  # four native workers + file cycle (5–6 s)
    "test_real_sealed_refresh_sequence",  # four real native workers + HTTP receipt/read sequence (5.14 s)

    # S02 timing report: real spawned geometry/edit/recovery cycles exceeded 5 s.
    "test_real_worker_bend_and_upstream_edit",  # 5.57 s
    "test_real_recover_edit_persist_close_recover_cycle",  # 5.11 s
    "test_real_worker_placement_and_upstream_edit",  # 5.06 s
    # Multiple spawned native numerical workers per family; deliberate current
    # and retired source-pin integration, not a fast manifest/schema unit test.
    "test_spawned_current_pins_reproduce_and_retired_schema_pins_refuse",
    # October 15: durable creation/flush/restart/edit plus four real spawned
    # batch/recovery/proof workers (5.56 s). Keep sibling storage/fault tests fast.
    "test_real_durable_create_batch_flush_restart_restore_and_edit",
    # October 17: four real geometry/recovery processes in one durable lifecycle
    # (5.31 s); retain the full chain as focused headless integration coverage.
    "test_real_create_append_edit_save_undo_redo_recover",
    # October 15: real pinned coating packing/repacking and spawned numerical
    # upgrade lifecycles. Small admission/fault tests stay in the fast suite.
    "test_real_native_lifecycle_defaults_sources_and_input_replay",  # 6.37 s, repeated one-site packing
    "test_real_spawned_creation_then_cold_repack_uses_only_pinned_sources",  # 5.90 s, three workers
    "test_spawned_explicit_duplex_engine_upgrade_preserves_old_revision_then_commits_and_cold_replays",  # 5.36 s, four workers
    "test_registered_lifecycle_cold_rebuilds_pinned_inputs_and_ignores_recovery",  # coating set/repack + three independent proofs
    # Two cold Python processes and detached-worker survival (5.36 s); no live Alpine.
    "test_transfer_keeps_running_after_api_process_is_killed",
    # Actual pinned CPD conversion/relaxation and independent spawned replay.
    "test_native_cpd_append_and_independent_cold_proof_ignore_recovery_and_physics",
    # Native routing + Join search / independent cold replay are intentional
    # integration checks (9.86 s and 16.33 s isolated); path/schema cases stay fast.
    "test_joined_routing_records_each_native_section_and_join",
    "test_generated_joined_route_cold_replay_and_upstream_path_edit",
    # Generated joined structure, edit, and two independent cold proofs: 5.32 s
    # in fast sweep; 6.04 s including setup in isolation (2026-11-18).
    "test_generated_joined_path_edit_regenerates_without_samples_or_recovery",
    # Six real input-package preparations for a 1,008-nt assembly: 5.90 s in
    # the October 16 sweep and 5.34 s alone. No simulation runs, but the shared
    # lifecycle integration belongs in the assembly/CanDo slow area; siblings stay fast.
    "test_assembly_prepares_shared_engine_jobs_and_unified_lifecycle",
    # Starts three real pytest processes to verify failure persistence, explicit
    # acknowledgment, and a green rerun (33.75 s in the October 13 fast sweep).
    # The other placement-review unit checks remain in the fast suite.
    "test_failure_report_survives_a_green_rerun",
    # October 9 sweep-edit validation: these compile native C++ adapters
    # (33.6 s module fixture / 8.6 s standalone) or build a complete electrode
    # qualification package (8.5 s). Keep lightweight sibling oracles fast.
    "test_unstable_profiles_remove_wandering_and_preserve_curve",
    "test_physical_smoothing_is_consistent_across_zoom",
    "test_native_headset_quarantine_latch_is_irreversible_within_one_session",
    "test_electrode_stage_writer_preserves_forces_and_disables_pressure",
    # October 9 fast-suite triage: real mesh generation (7.3 s), large fixture
    # geometry/seed/clash evaluation (6.4–6.7 s), and complete routing builds
    # (5.8–6.4 s). Smaller unit oracles remain in the fast suite.
    "test_clean_18hb_reports_no_clashes",
    "test_teeth_closing_zig",
    "test_voltron_protein_overhang_cylinder_matches_bead_orientation",
    "test_full_autostaple_splits_oversize_seam_bridge",
    "test_teeth_spec_matches_hand_calls",

    # Executes the real NAMD engine preflight (11.02 s), not a mock package check.
    "test_direct_thiol_complete_namd_package_passes_engine_preflight",
    # Full desktop representation export and native scene validation (8.6 s isolated).
    "test_desktop_meshes_previews_and_vdw_round_trip",
    # Executes the real upstream oxDNA engine (8.10 s), not the mock runner.
    "test_prepared_hybrid_job_runs_on_upstream",
    # CPD conversion performs a real 24-start nonlinear atomistic relaxation
    # plus quasi-Newton/constraint polishing (6.5–9.3 s per integration test).
    "test_conversion_preserves_complete_template_and_round_trips",
    "test_rejects_reuse_and_non_thymine",
    "test_api_conversion_and_unit_transform_are_atomic_and_undoable",
    "test_single_endpoint_api_move_expands_to_unit_and_rejects_separation",
    "test_conversion_relaxes_attachment_bonds_without_moving_neighbors",
    # Copies and assesses a real saved NAMD DCD/PSF package (5.36 s).
    "test_native_warmup_completion_does_not_require_final_energy_print",
    # Copies a 35 MB native package and assesses its resumed trajectory twice
    # (14.53 s); synthetic safety checks in the same module stay fast.
    "test_real_resumed_package_passes_without_rewriting_native_logs",
    # Parses real workspace logs through both implementations, including two
    # 11.8 MB NAMD logs (8.01 s). Keep synthetic parser/decision pins fast.
    "test_frame_parser_matches_namd_metrics_on_real_logs",
    # Real Chudoba CPU/CUDA runs, including MC/pivot/HMC sampling (5.24 s
    # for MC). Keep the pure continuity/derivative checks in the fast suite.
    "test_zero_tail_engine_pair",
    "test_zero_tail_sampled_energy",
    # Adjacent PEG engine checks also execute native CPU/CUDA simulations.
    "test_solution_online_shape",
    "test_engine_pair_forces",
    "test_dna_only_unchanged_by_opt_in_model",
    # Full workspace BigO polymer: load/flatten thousands of strands, export all
    # particles, or reconstruct every nucleotide and the FEM mesh (9.8/16.9 s
    # in the 2026-09-10 fast gate). Smaller flatten/periodic pins stay fast.
    "test_bigo_periodic_flatten_stitches_repeats_and_keeps_full_ssdna_ends",
    "test_bigo_periodic_flatten_has_one_fem_component_and_registered_seams",
    # Full six-helix topology-safe atomistic projection: 9.8–10.9 s each in the
    # 2026-09-04 fast gate. Retain the complete geometry assertions in slow/oxdna.
    "test_build_namd_seed_uses_snapshot_and_backbone_site",
    "test_build_namd_seed_recenters_far_from_origin_conf",
    "test_deposited_namd_seed_recenters_plane_with_structure",
    # N2 NAMD anchors: real psfgen topology build (stubbed solvate) + conf writing.
    "test_prepare_writes_anchor_restraints_end_to_end",
    # N2 NAMD anchors: 176-strand routed design build + real export_pdb (~30 s).
    "test_export_pdb_residue_order_is_natural_not_sorted_on_many_strands",
    # N1 NAMD E-field: real psfgen prepare (stubbed solvate) + conf writing.
    "test_prepare_writes_efield_end_to_end_and_psf_charge_is_minus_one",
    # N1 NAMD E-field: real psfgen prepare, asserts the unresolved-anchor guard raises.
    "test_field_with_unresolvable_anchors_raises_at_prep",
    # N1 NAMD E-field: real psfgen build, reads the force field's own residue charges.
    "test_real_psf_charges_pin_the_conversion_and_the_terminal_deficit",
    # N1 NAMD E-field: real psfgen + three real NAMD runs (differential field probe).
    "test_real_namd_run_holds_anchor_and_accelerates_free_strand_along_field",
    # M1 mrDNA anchors: real short ARBD coarse run (anchored beads hold vs free move).
    "test_real_arbd_anchored_beads_hold",
    # M2 mrDNA E-field: two real ARBD coarse runs (field-on vs off deflection probe).
    "test_real_arbd_field_deflects_along_field",
    # M7 mrDNA hard surface: two real ARBD coarse runs (field-into-surface deposition
    # vs unbounded free drift).
    "test_real_arbd_field_deposits_on_surface",
    # M5 mrDNA shape source: a real ARBD coarse run → trajectory RMSF + ready source.
    "test_real_mrdna_trajectory_rmsf_and_source_ready",
    # N4 NAMD shape source: real NAMD DCD → md_rmsf → ready gold-override source.
    "test_real_namd_trajectory_builds_ready_source",
    "test_oxdna_http_lifecycle",
    "test_runner_real_binary_status_lifecycle",
    "test_lammps_real_run_end_to_end",  # real lmp CG-DNA run
    "test_lammps_field_holds_anchor_and_deflects_free",  # real lmp field+anchor run
    "test_create_runs_to_completion_and_lists",  # real lmp CG-DNA run via REST
    "test_create_with_field_and_anchor_records_forces",  # real lmp steered run via REST
    # headless build+optimize (real router/oxdna passes)
    "test_build_and_optimize_oracle_fires_on_unreachable",
    "test_build_and_optimize_converges",
    "test_build_and_optimize_oracle_fires_on_vacuous",
    "test_build_and_check_reports_radius_of_gyration",
    "test_build_and_check_resolves_end_to_end_landmarks",
    "test_apply_loop_skips_spec_honors_marks_per_helix",
    # SNUPI: full linear shape-prediction job on a real design (~20-36 s solve).
    # Lives in an otherwise-fast file (the other 10 job tests are sub-second), so it
    # is marked per-test rather than relegating the whole module.
    "test_linear_snupi_job_completes_and_caches",
    # SNUPI ssDNA (SS-2): a scipy `minimize` nonlinear relaxation of the corotational
    # beam triads, repeated over a sweep of kink angles × chain lengths — ~5 s of pure
    # solve uncontended, ~11.5 s under `-n auto`.  Same numeric-solve class as the
    # whole-file-relegated test_snupi_{element,dynamics,corotational} (area "cando").
    # Marked per-test, not whole-module: the rest of test_snupi_ssdna.py is sub-second
    # element/topology pins worth keeping in the fast suite.
    "test_ssdna_chain_joint_stiffness_is_ei_over_the_bond_length",
    # Strand extensions → oxDNA: the full-scale (VoltronCoreScad, 206 strands / 15020
    # particles / 334 tails) twin of the "tails don't move the real bonds" invariant.  It
    # builds the whole design's geometry + seeded config TWICE (~9.6 s).  The invariant
    # itself stays in the fast suite, pinned on the 6hb fixture
    # (test_extensions_do_not_disturb_the_rest_of_the_design); this one only adds the
    # scale check, so it is per-test relegated (area "oxdna") rather than whole-module —
    # the rest of test_oxdna_extensions.py is the fast per-change FENE/arc oracle.
    "test_voltroncore_extensions_do_not_disturb_the_rest_of_the_design",
    # Same file / same real artifact: loads VoltronCoreScad (206 strands / ~15020
    # particles / 334 single-T tails) and runs a full _geometry_for_design +
    # native-seed write_configuration ONCE to assert every tail bond is FENE-safe.
    # That single full-scale seed build is ~5.4 s (half of the ~9.6 s twin above,
    # which builds the config twice) — inherently over the 5 s per-test budget, not
    # machine-load noise.  The scale-free FENE-window invariant itself stays fast on
    # the 6hb fixture (test_extension_seed_bonds_sit_inside_the_fene_window); this
    # only adds the 334-tail real-design check, so per-test relegated (area "oxdna").
    "test_voltroncore_334_tails_are_all_fene_safe",
    # Strand extensions → mrDNA: the exact twin of the oxDNA scale check above, on the
    # same full-scale real artifact (VoltronCoreScad, 16150 nt / 334 tails read from
    # workspace/).  It walks _build_nt_arrays over the whole design TWICE (with tails,
    # then with extensions stripped) because the pin IS the +334 delta — ~1.4 s
    # uncontended, 6.3 s under `-n auto`.  The tails-are-beads invariant itself stays
    # in the fast suite on the 6hb fixture; this one only adds the cross-engine scale
    # number, so it is per-test relegated (area "mrdna"), not whole-module — the other
    # 14 tests in test_mrdna_extensions.py are the fast sub-second bridge oracle.
    "test_voltroncore_model_grows_by_334_beads",
    # extra-base heavy reps
    "test_heavy_rep_extra_bases_follow_sim_positions",
    "test_md_chain_map_keys_extra_bases_uniquely",
    "test_md_rigid_reference_tolerates_extra_base_keys",
    # headless oxdna field campaigns / sweeps / relaxed measurements (real oxpy)
    "test_run_live_field_real_oxpy_steers",
    "test_field_campaign_distinguishes_designs",
    "test_field_campaign_is_reproducible",
    "test_field_campaign_oracle_fires_on_indistinguishable",
    "test_field_campaign_records_a_failed_design",
    "test_field_sweep_maps_response_surface",
    "test_field_sweep_oracle_fires_on_unbounded_window",
    "test_field_validation_deflection_scales_with_field",
    "test_iterate_oracle_fires_on_exhaustion",
    "test_iterate_converges_to_constraint",
    "test_read_flexibility_map_returns_mean_and_confidence",
    "test_relaxed_measurement_segment_angle_fires_on_wrong_target",
    "test_relaxed_measurement_fires_on_wrong_target",
    "test_relaxed_measurement_radius_of_gyration_fires_on_wrong_target",
    "test_assert_relaxed_measurement_radius_of_gyration",
    "test_assert_relaxed_measurement_end_to_end",
    "test_assert_relaxed_measurement_segment_angle",
    "test_check_relaxed_constraint_met_on_real_run",
    "test_multiple_field_children_from_one_parent",
    # protein fork run
    "test_prepared_hybrid_job_runs_on_upstream",  # real native oxDNA, renamed from fork
    # atomistic trajectory audits (MDAnalysis loads)
    "test_trajectory_audit_route",
    "test_audit_trajectory_frames_clean",
    "test_audit_trajectory_frames_catches_bad_frame",
    "test_audit_trajectory_frames_explicit_indices",
    # headless build (full routing / saturation passes)
    "test_make_18hb_routed_design_is_deterministic",
    "test_apply_deformations_geometry_honors_marks_per_helix",
    "test_fill_all_overhang_candidates_saturates_and_stays_valid",
    "test_auto_op_chain_routes_a_full_18hb",
    # CanDo-FEM autorefine density sweep (~20 FEM solves on a multi-helix square strut)
    "test_fem_autorefine_relieves_square_strut_twist_headless",
    "test_sweep_skip_period_finds_a_twist_relieving_minimum",
    "test_refine_plain_square_strut_tunes_density_where_greedy_kept_zero",
    "test_autorefine_job_applies_marks_logs_and_caches_all_displays",
    # --- CanDo-FEM / autorefine numeric solves added by the G1/G3/G4 shape-objective
    #     work (refreshed 2026-07-05; each is a real FEM eigensolve or refine loop). ---
    # test_cando_autorefine.py (honeycomb/square shape refine)
    "test_refine_honeycomb_shape_hits_bend_and_places_marks_off_forbidden",
    "test_refine_plain_square_strut_nulls_twist_where_greedy_kept_zero",
    "test_refine_emits_per_iteration_twist_bend_deviation_and_target",
    "test_refine_straight_control_makes_no_edits",
    "test_refine_square_lattice_is_skips_only",
    # test_cando_job.py (full autorefine/linear jobs)
    "test_linear_job_completes_and_caches",
    "test_progress_and_reconcile",
    "test_autorefine_job_no_improvement_leaves_design_but_still_caches",
    # test_cando_cylinders.py (axis nodes + RMSF heatmap)
    "test_axis_nodes_are_helix_centre_not_backbone_midpoint",
    "test_rmsf_heatmap_attached_per_node_with_p95_ramp",
    # test_fem_solver.py (NMA / nonlinear equilibrium eigensolves)
    "test_free_free_nma_rmsf_is_physical_and_flatter_than_pinned",
    "test_predict_shape_defaults_to_nonlinear_and_returns_positions_and_rmsf",
    "test_rmsf_is_finite_nonnegative_and_per_node",
    "test_nonlinear_prestress_shape_runs_and_deforms",
    # test_fem_curvature_validation.py (CanDo bend reproduction)
    "test_fem_reproduces_cando_bend_90_nonlinear",
    "test_realized_vs_unrealized_bend_is_the_only_difference",
    "test_fem_reproduces_cando_bend_180_hairpin_linear",
    "test_bend_deformation_without_loopskips_predicts_straight",
    # test_cando_deviation.py (deviation-field FEM)
    "test_unrealized_bend_deviates_far_more_than_realized",
    "test_deviation_payload_shape_and_stats",
    "test_straight_control_has_near_zero_deviation",
    "test_loop_copies_each_get_their_own_deviation_entry",
    # test_namd_topology.py (extra-base inline threading / junction backbone builds)
    "test_extra_bases_thread_inline_in_seq_num",
    "test_extra_base_junction_backbone_bonds_are_sane",
    # test_oxdna_relaxation.py (seed geometry + crossover-stretch on bent bundle)
    "test_seed_geometry_falls_back_for_bent_bundle",
    "test_max_crossover_stretch_detects_compaction_desync",
    # test_cando_field.py (C2 E-field: each is multiple nonlinear corotational solves on
    # a 6HB; the assemble_field_force UNIT tests stay fast — pure force-vector math)
    "test_anchored_field_deflects_free_region_along_field",
    "test_deflection_is_monotone_in_field_magnitude",
    "test_zero_field_produces_no_deflection",
    "test_predict_shape_field_threads_through_and_changes_shape",
    # test_cando_shape_source.py (C5 comparison source: the pure assembler tests stay
    # fast — this one runs a real in-process FEM predict_shape + NMA RMSF on a 6HB)
    "test_real_predict_shape_assembles_and_compares",
    # test_cando_extra_bases.py (C3 extra-base compliant connectors: the mesh/compliance
    # tests are fast pure-math; this one runs several real predict_shape + NMA RMSF solves)
    "test_extra_bases_raise_local_flexibility_rmsf",
    # Standalone full-app lifespan route tests. Each is fast after startup, but each
    # owns an isolated TestClient lifespan and consistently exceeds the 5 s xdist
    # budget; unlike the module-scoped cases above, their sibling pure shaper/model
    # tests remain useful in the fast suite.
    "test_route_returns_sampled_shape",
    "test_visibility_endpoint_persists_without_feature_log_entry",
    # ---------------------------------------------------------------------------
    # Refreshed 2026-07-10: heavy (>=~2 s) sim/FEM/routing/trajectory tests that had
    # slipped past the registry and were dominating the "fast" suite (`just test-fast`
    # was ~2 min; one 75 s FEM test alone pinned a worker). Grouped by file; the fast
    # pure-logic tests in each of these files stay in the fast suite. Non-sim slow-ish
    # tests (assembly/cluster/geometry/browse ~2–4 s) were deliberately LEFT fast to
    # keep those subsystems' quick feedback — they don't threaten the wall-clock floor.
    # ---------------------------------------------------------------------------
    # test_cando_anchors.py (real prestress / predict_shape FEM solves on a 6HB)
    "test_prestress_solve_holds_anchored_node_at_rest",
    "test_predict_shape_unresolved_anchor_is_a_noop",
    "test_predict_shape_anchor_changes_output_and_reports_keys",
    # test_cando_autorefine.py (the 75 s shape-iter refine loop + a real FEM measure)
    "test_shape_iter_events_carry_current_and_target_metrics",
    "test_fem_measure_returns_rmsd_and_field",
    # test_cando_cylinders.py (real 6HB axis-node/crossover-joint build)
    "test_real_6hb_yields_a_tube_per_helix_and_crossover_joints",
    # test_fem_curvature_validation.py (the linear-solve variant slipped past the batch)
    "test_fem_reproduces_cando_bend_90_linear",
    # test_fem_solver.py (register-overtwist + curved-axis deform + prestress twist solves)
    "test_square_lattice_register_overtwist_present_and_relieved_by_skips",
    "test_deform_backbones_wind_around_the_curved_axis",
    "test_deform_slabs_carry_the_wound_frame_not_the_straight_orientation",
    "test_prestress_produces_damped_bundle_twist",
    # Native corner replay and post-Autostaple geometry comparison (14.5 s).
    "test_native_corner_stays_fixed_after_autostaple_and_explicit_move",
    # test_headless_corner_build.py (real fold/oracle optimizer passes)
    "test_fold_optimizer_reduces_clashes_and_beats_reference",
    "test_corner_passes_the_full_oracle",
    # test_headless_hinge_build.py (real KxN hinge routing passes; all params slow)
    "test_build_kxn_hinge_routes_compliantly",
    "test_build_kxn_hinge_routes_seamless",
    "test_hinge_with_staple_only_helix_still_routes_to_one_strand",
    "test_scaffold_fls_filter_excludes_staple_only_endpoint_fl",
    "test_build_2x6_has_the_hinge_shape",
    # Mock field lifecycle builds/exports bundles, spawns stage subprocesses
    # and parses trajectories: 5.1 s finite-tau (Nov 18), 5.17 s short-run (Nov 4).
    "test_equilibration_timeline_extracts_finite_tau",
    "test_equilibration_timeline_inconclusive_on_short_run",
    # Builds/exports a routed bundle, runs mock stage subprocesses and parses
    # extension display geometry: 5.64 s in the Nov 17 fast sweep (3.41 s alone).
    "test_display_route_surfaces_extension_tails",
    # Routed-bundle export and mock subprocess lifecycle/display checks:
    # 5.51 s and 5.15 s in the Nov 18 resource-wizard fast sweep.
    "test_run_field_spawns_child_field_job",
    "test_display_route_surfaces_extra_bases",
    # test_headless_oxdna_build.py (real oxpy relax/field/iterate passes that slipped past)
    "test_autorefine_regional_runs_end_to_end_and_reports_pattern",
    "test_field_sweep_oracle_fires_on_gap",
    "test_relaxed_measurement_fires_on_low_confidence",
    "test_oxpy_live_field_matches_batch_and_steers",
    "test_relax_honors_benchmarked_backend",
    "test_iterate_grows_production_on_inconclusive",
    "test_archive_unarchive_round_trip_preserves_job_and_chaining",
    "test_bridge_oracle_fires_when_default_ignored",
    "test_assert_relaxed_measurement_inter_helix_spacing",
    "test_check_relaxed_constraint_inconclusive_on_low_frames",
    # test_mrdna_extra_bases.py / test_mrdna_linkers.py (real mrDNA model builds)
    "test_model_builds_with_ssdna_segments",
    # Same family, same file: _model_seg_stats() runs mrDNA's real coarse-grainer
    # (model_from_basepair_stack_3prime) TWICE per test — once for the base routed 6hb
    # and once for the extra-base variant — and both builds are the pin (the assertion
    # is the DELTA), so neither can be dropped or cached away.  ~1.2 s uncontended,
    # 6.6 s under `-n auto` at nice-10.  Registered by bare name, so both
    # all_crossovers params are relegated (area "mrdna").
    "test_model_nt_grows_by_exactly_the_insert_total",
    "test_overhangs_hybridize_into_duplex_in_the_model",
    "test_bridge_mechanical_class_ds_duplex_vs_ss_tether_in_the_model",
    "test_bridge_beads_scale_with_bridge_length",
    # test_atomistic.py (large-design PDB/NAMD-package writes)
    "test_namd_package_includes_identity_sidecars",
    "test_pdb_atom_records_fixed_width_large_design",
    # test_pdb_export.py: builds a full all-atom model (build_atomistic_model) on a
    # design carrying BOTH extra-base inserts and 5'/3' extension tails, then runs the
    # real export_pdb path (~6.4 s under a loaded box). Same heavy-atomistic
    # reconstruction family as test_atomistic; the other pdb-export tests in the file
    # are sub-second serial/CONECT string checks, so this one is per-test relegated
    # (area "atomistic").
    "test_pdb_includes_extra_base_and_extension_atoms",
    # test_remote_health_eval.py (MDAnalysis DCD load + WC-health eval)
    "test_health_eval_writes_wc_json_matching_run_health_check",
    # test_md_prep_wiring.py / test_md_analysis_runner.py (real solvation-progress + watched-subprocess timing)
    "test_progress_threads_through_solvation",
    "test_progress_feeds_tracker_monotonic",
    "test_run_watched_kills_hung_process",
    "test_subprocess_self_timeout_via_alarm",
    # test_exp28_hierarchical_tube_cg.py (window-expansion CG design + atomistic model build)
    "test_window_expansion_produces_unique_design_and_atomistic_model",
    # ---------------------------------------------------------------------------
    # Refreshed 2026-07-13: the three tests that blew the per-test budget (>5 s) in a
    # `-n auto` fast run.  Each is only ~0.5-4 s in isolation but 7-24 s under a fully
    # loaded 12-worker box — they are the classic "heavy" shapes (real detached
    # subprocess, real FEM solve, full routed-18hb build) and their cost scales with
    # machine load, so they belong in the heavy suite where they run uncontended.
    # ---------------------------------------------------------------------------
    # test_snupi_job.py: spawns a REAL detached worker process that runs a SNUPI FEM
    # solve to completion and polls it (23.6 s under load; the file's other 15 job
    # tests are sub-second, so this is marked per-test, like its sibling
    # `test_linear_snupi_job_completes_and_caches`).
    "test_start_job_spawns_detached_worker_and_completes",
    # test_snupi_visual_compare.py: a real in-process `predict_shape` FEM solve + NMA
    # RMSF (7.0 s under load).  The Kabsch/axis-extraction unit tests in the same file
    # stay fast.
    "test_predict_shape_carries_every_visual_field",
    # test_cluster_autodetect_core.py: builds a full routed 18hb
    # (`make_18hb_routed_design` = auto-scaffold + auto-crossover + auto-break on 18x388
    # bp) before autodetecting clusters — 9.7 s under load.  Same builder as the already
    # relegated `test_make_18hb_routed_design_is_deterministic`.  The file's three other
    # cluster tests (6hb / no-op paths) stay fast.
    "test_autodetect_produces_scaffold_and_geometry_clusters",
    # ---------------------------------------------------------------------------
    # 2026-07-31 — test_ring_piercing.py. This builds a real atomistic model at the
    # exact phases that USED to ship a threaded ring, so by construction they are
    # the cases where the extra-base repair ladder climbs the MOST rungs: an
    # ordered search re-solving L-BFGS-B for every insert at every rung, now also
    # counting ring piercings per rung.  Measured SERIALLY on an idle box with
    # OPENBLAS/OMP pinned to 1 thread (the fast recipes' own operating condition):
    # 6.83 s — i.e. over the 5 s budget with no contention at all. That is real
    # numeric-solve weight, not a first-test-pays-the-cache artifact (the file pays the
    # template load + L-BFGS-B warm-up in a module-scoped autouse fixture), and
    # the design is already the 2-helix / 28-bp minimum, so there is nothing to
    # shrink.  Area "atomistic".
    #
    # Coverage is not lost: the exhaustive `test_phase_sweep_gate_matches_detector`
    # sweep in the same file is already @pytest.mark.slow and covers both insert
    # counts across all 11 phases, so the historical phase coverage keeps running in a
    # broad session or a related focused development run. The fast suite keeps the cheap pins in that
    # file: the segment/ring intersection primitives, ring identification, the
    # fake-model detector, the two `_synthesise_bonds` scope regressions, the
    # re-derive-on-move regression, `assert_not_pierced` + override, and the
    # ring primitives and synthetic gate controls.
    #
    # The remaining positive-control parameter is over budget, so the whole test moves —
    # _SLOW_PARAMS would leave nothing fast behind. The name is unique in the
    # suite, so the bare-name match cannot over-reach into another file.
    "test_known_pierced_phases_are_refused",
    # Same file, same cost driver: a real inserted atomistic build plus the detector.
    "test_gate_reports_a_clean_seed",
    "test_gate_refuses_a_pierced_seed",
    # ---------------------------------------------------------------------------
    # 2026-08-24 full-suite budget triage. These six otherwise-correct tests exceed
    # the 5 s per-test fast-loop ceiling because they deliberately exercise large
    # reconstruction or dense numerical workloads. Keep their lighter module peers
    # fast and relegate only the measured offenders.
    # ---------------------------------------------------------------------------
    # test_oxdna_extra_bases.py: routed 6hb extra-base configuration followed by two
    # full CG→atomistic reconstructions (relaxed-display and NAMD-seed parity), 51.36 s.
    "test_namd_seed_extra_base_matches_relaxed_display_pose",
    # test_snupi_hydro_coarse.py: generalized RPY mobility construction plus dense
    # eigendecomposition/inversion or the dense GJF inverse oracle (6.65–8.61 s).
    "test_generalized_rpy_min_eigenvalue_is_stable_in_N",
    "test_coarse_xi_is_spd_and_apply_Z_matches_dense_inverse",
    "test_coarse_apply_b_inv_matches_the_dense_gjf_operator",
    # test_oxdna_relaxation.py: constructs and serializes an imported-scale 18×388 bp
    # skipped design (~14k nucleotides), 5.70 s.
    "test_large_structure_oxdna_files_self_consistent",
    # Same imported-scale 18x388-bp fixture as the consistency check above. It builds
    # measured geometry twice and scans >13k backbone bonds each time to prove skip
    # compaction stays inside oxDNA's FENE window (7.32 s).
    "test_large_structure_skip_compaction_no_fene_violation",
    # Real VoltronCoreArm artifact: full measured-position geometry reconstruction
    # followed by the OH7-vs-duplex bead/base placement audit (6.74 s).
    "test_rotated_oh7_keeps_the_same_measured_bead_to_base_geometry",
    # Real VoltronCoreArm artifact: protein move endpoint rebuilds compact nucleotide
    # geometry, then checks the moved cylinder against all constrained beads (5.11 s).
    "test_voltron_protein_move_returns_cylinder_aligned_with_moved_beads",
    # test_headless_corner_build.py: builds both uniform and length-optimized 12-helix
    # corners, then performs the full steric-clash scan, 5.02 s.
    "test_length_optimizer_does_not_worsen_steric_clashes",
}

# Individual heavy PARAMETRISATIONS of an otherwise-fast test.  Matched against the
# full item name (``test_name[param-id]``), so the cheap params of the same test stay
# in the fast suite and keep guarding the invariant.  Use this instead of _SLOW_TESTS
# whenever only one param of a parametrized test is heavy — relegating the whole test
# would throw away a fast gate that costs almost nothing.
_SLOW_PARAMS = {
    # Repeated seamless routing, extrusion edits, independent replay and undo/redo
    # of a six-helix bundle (5.08 s seamless; November 13 FAST: 5.04 s seamed).
    # Preserve both full replay/undo workloads in the focused headless suite.
    "test_resize_routed_six_helix_bundle[auto-scaffold-seamless]",
    "test_resize_routed_six_helix_bundle[auto-scaffold-seamed]",
    # Default atomistic linker minimization on the smallest existing two-helix
    # fixture (49.30s/10.75s). Keep every display variant in the fast suite.
    "test_crossover_endpoint_pose_preserves_every_unselected_atom[default-build-half_b-TT]",
    "test_crossover_endpoint_pose_preserves_every_unselected_atom[default-build-half_b-T]",
    # October 28 FULL: real prefix/geometry workers and background-drain
    # publication (5.03–6.03s); the untouched cheap parameters remain fast.
    "test_apply_waits_for_background_and_publishes_once[view-volumes-bend]",
    "test_apply_waits_for_background_and_publishes_once[activity-bend]",
    "test_apply_waits_for_background_and_publishes_once[activity-twist]",
    "test_apply_waits_for_background_and_publishes_once[dimensions-twist]",
    "test_real_apply_receipt_undo_redo_full_suffix_and_cleanup[twist]",
    "test_real_sealed_prepare_evaluate_cancel_matches_prefix_with_suffix[bend]",
    "test_inflight_work_cannot_return_late_packet[evaluate-revision]",
    "test_inflight_work_cannot_return_late_packet[evaluate-source]",
    "test_inflight_work_cannot_return_late_packet[evaluate-session]",
    "test_inflight_work_cannot_return_late_packet[evaluate-policy]",
    # Real native display worker: repeated broad-run 5.42s/5.17s; retain focused coverage.
    "test_combined_native_display_parity_and_one_worker[twist]",
    "test_combined_native_display_parity_and_one_worker[bend]",
    # Real preview/display workers and readiness-drain Apply: 5.21–5.23 s in FAST.
    "test_http_history_waits_for_passive_readiness[apply]",
    # Real geometry/proof workers plus HTTP lifecycle / background-drain publication (5.08–5.09 s).
    "test_native_http_lifecycle_receipt_and_exact_undo[twist]",
    "test_native_http_lifecycle_receipt_and_exact_undo[bend]",
    "test_apply_waits_for_background_and_publishes_once[view-volumes-twist]",
    # Native background-drain and geometry publication workers: 5.22–5.35 s in FAST.
    "test_apply_waits_for_background_and_publishes_once[readiness-twist]",
    "test_apply_waits_for_background_and_publishes_once[readiness-bend]",
    "test_apply_waits_for_background_and_publishes_once[dimensions-bend]",
    "test_surface_keeps_desktop_strand_ownership_and_motion[surface-detail-chimerax]",
    "test_the_mrdna_seed_is_the_geometric_layers_site[fixture2]",
    # Builds full representations plus a second detailed molecular surface and
    # invokes the native VR validator: 6.39 s in the isolated FAST run.
    "test_selective_export_matches_same_blocks_in_complete_snapshot[surface-detail]",
    # Real molecular surface extraction plus fixture setup exceeds 5 s isolated.
    "test_composite_trajectory_surface_shape[chimerax]",}


# ---------------------------------------------------------------------------
# Slow-test AREA tagging (for change-based selection — ``just test-smart``)
#
# Each slow test also gets an ``area`` marker derived from its filename, so the
# selector can run just the heavy group affected by a change:
#   -m "not slow or oxdna"   → all fast tests + the oxDNA slow group
# The fast suite (``not slow``) ALWAYS runs regardless, so a mis-tag can only
# skip a heavy sim test whose fast-suite cousins still ran — never a silent hole
# in basic coverage. scripts/select_tests.py owns the source->area routing.
#
# Keep AREA_MARKERS in sync with the markers registered in pyproject.toml.
# ---------------------------------------------------------------------------
AREA_MARKERS = ("oxdna", "cando", "namd", "mrdna", "atomistic", "md", "headless")


def _slow_area_for(module: str) -> str:
    if module in {"test_publication_staple_tracing", "test_publication_sequence_search"}:
        return "headless"
    """Map a slow test's module (bare filename, no .py) to one area marker.
    First match wins; order matters (oxdna before headless so the oxDNA
    headless-build file lands in oxdna, not headless)."""
    if module in {"test_flexible_network", "test_part_routing_large_history", "test_extrusion_auto_routing_history", "test_vr_frame_audit", "test_vr_view_transport"}:
        return "headless"
    if module in {"test_publication_staple_tracing", "test_publication_sequence_search"}:
        return "headless"
    if module in {"test_assembly_flatten", "test_assembly_simulation_parity"}:
        return "cando"
    if "oxdna" in module or "skip_twist" in module or "chudoba" in module:
        return "oxdna"
    # snupi = the native FEM shape predictor; it shares the CanDo/FEM solver stack,
    # so its heavy tests belong to the same "cando" heavy group.
    if "cando" in module or "fem" in module or "snupi" in module:
        return "cando"
    if "namd" in module or module in {
        "test_remote_cutoff_eval", "test_nanoparticles", "test_part_coating_evaluation", "test_native_streptavidin_proof",
    }:
        return "namd"
    if "mrdna" in module or module == "test_helical_site":
        return "mrdna"
    # Protein attachment geometry is selected by the protein leaf rule alongside the
    # oxDNA protein-fork integration coverage.
    if module in {"test_protein", "test_overhang_geometry"}:
        return "oxdna"
    # pdb_export builds a full atomistic model then writes the PDB — same heavy
    # reconstruction stack as the atomistic tests, so its slow tests belong there.
    if (
        "atomistic" in module
        or module == "test_scaffold_corner_preservation"
        or module == "test_nucleotide_selection_locality"
        or module == "test_native_placement_review_gate"
        or module == "test_cpd_design"
        or module == "test_native_cpd_proof"
        or module == "test_vr_representation_loading"
        or module == "test_vr_extra_representations"
        or "pdb_export" in module
        or "ring_piercing" in module
        or "two_base_default" in module
        or "measured_positioning" in module
    ):
        return "atomistic"
    if module.startswith("test_md") or "openmm" in module or "benchmark" in module or module == "test_alpine_worker":
        return "md"
    if "headless" in module or "spec_build" in module or module in {
        "test_generated_commands", "test_generated_fork_proof", "test_generated_joined_steps", "test_generated_joined_proof",
        "test_native_branch_proof", "test_native_join_proof", "test_native_connectivity_proof", "test_part_repair_evaluation", "test_part_immutable_creation",
        "test_connection_recipe_recording",
        "test_native_schema_compatibility", "test_part_immutable_geometry_append",
        "test_part_strict_deformation_preview_http", "test_part_immutable_preview_apply",
        "test_part_immutable_deformation", "test_part_immutable_geometry_recovery",
        "test_part_immutable_transform", "test_part_immutable_sweep", "test_part_immutable_display_reads", "test_part_view_volume_recovery",
    }:
        return "headless"
    # cluster autodetect's heavy test is heavy because it builds a fully ROUTED 18hb
    # through the headless build API — so a headless/routing change is what should
    # re-run it.
    if "cluster_autodetect" in module or module in {"test_clash", "test_seamless_router", "test_simple_router"}:
        return "headless"
    # Unclassified slow test: park in "md" (a broad sim area). It still always
    # runs under a FULL selection; this only affects narrow leaf selections.
    return "md"


def pytest_addoption(parser):
    parser.addoption(
        "--scientific", action="store_true", default=False,
        help="Run ONLY explicitly requested scientific validation campaigns",
    )


def pytest_ignore_collect(collection_path, config):
    # Deselecting items is too late: CPD imports may read external campaign evidence.
    from tests.scientific_validation import cpd_experiment

    if not config.getoption("--scientific") and cpd_experiment(collection_path):
        return True
    return None


def _require_explicit_experimental_selection(config):
    from tests.scientific_validation import cpd_experiment

    if not config.getoption("--scientific"):
        for target in config.args:
            if cpd_experiment(target):
                raise pytest.UsageError(
                    "CPD experiments require an explicitly requested CPD session; "
                    "use just test-scientific TARGET. No campaign evidence is required "
                    "for broader software validation."
                )


def pytest_collection_modifyitems(config, items):
    """Auto-apply the ``slow`` marker to the heavy real-sim/trajectory tests
    registered above, plus an ``area`` marker so ``just test-smart`` can run
    only the heavy group a change affects. ``-m 'not slow'`` skips them all."""
    import pytest

    from tests.scientific_validation import campaign_reason

    scientific = config.getoption("--scientific")
    selected, deselected = [], []
    for item in items:
        reason = campaign_reason(item.nodeid)
        if reason:
            item.add_marker(pytest.mark.scientific(reason=reason))
        is_scientific = item.get_closest_marker("scientific") is not None
        if is_scientific:
            item.add_marker(pytest.mark.slow)
        (selected if is_scientific == scientific else deselected).append(item)
    items[:] = selected
    if deselected:
        config.hook.pytest_deselected(items=deselected)

    for item in items:
        module = item.module.__name__.rsplit(".", 1)[-1] if item.module else ""
        # item.originalname is the bare function name without any param id.
        name = getattr(item, "originalname", None) or item.name.split("[")[0]
        cls = item.cls.__name__ if getattr(item, "cls", None) else None
        # item.name carries the param id (``test_foo[TT]``) — that is what _SLOW_PARAMS
        # matches, so a single heavy parametrisation can be relegated on its own.
        if (
            module in _SLOW_MODULES
            or name in _SLOW_TESTS
            or cls in _SLOW_CLASSES
            or item.name in _SLOW_PARAMS
        ):
            item.add_marker(pytest.mark.slow)
            item.add_marker(getattr(pytest.mark, _slow_area_for(module)))
            continue

        # A test can also be heavy by its OWN ``@pytest.mark.slow`` decorator (or a
        # module-level ``pytestmark``) without ever passing through the registry above.
        # Those used to get ``slow`` and NO area, which made them invisible to every
        # narrow selection: ``-m "not slow or atomistic"`` skipped them even for an
        # atomistic change, and only a FULL run ever executed them.  Backfill the area
        # from the same filename mapping so an area group means "every heavy test in
        # this area", however it was relegated.
        if item.get_closest_marker("slow") and not any(
            item.get_closest_marker(a) for a in AREA_MARKERS
        ):
            item.add_marker(getattr(pytest.mark, _slow_area_for(module)))


# ---------------------------------------------------------------------------
# Resource guard: skip heavy (``slow``) tests while a production NAMD / oxDNA /
# mrDNA job is already running on this machine.  Piling GPU/CPU-bound tests on
# top of a live sim just starves both and makes the tests time out (flaky).
#
# The check runs ONCE per worker at startup (pytest_configure) — before any test
# body has spawned its own oxDNA/oxpy subprocess — and is cached, so a slow test
# launching a sim can't make sibling slow tests skip themselves.  Detection is
# fail-open (a probe glitch never skips).  Override with NADOC_IGNORE_SIM_GUARD=1.
# ---------------------------------------------------------------------------
_SIM_GUARD: tuple[bool, str] | None = None


def _sim_guard() -> tuple[bool, str]:
    """(running, reason), computed once per process and cached."""
    global _SIM_GUARD
    if _SIM_GUARD is None:
        import os

        if os.environ.get("NADOC_IGNORE_SIM_GUARD"):
            _SIM_GUARD = (False, "")
        else:
            try:
                from backend.core.hardware import heavy_sim_running

                _SIM_GUARD = heavy_sim_running()
            except Exception:  # fail-open: never mask tests on a probe error
                _SIM_GUARD = (False, "")
    return _SIM_GUARD


def pytest_configure(config):
    _require_explicit_experimental_selection(config)
    # Prime the cache during the clean startup window (no test has run yet, so no
    # test-spawned sim can be mistaken for a production job).
    _sim_guard()


def pytest_runtest_setup(item):
    if item.get_closest_marker("slow") is None:
        return
    running, reason = _sim_guard()
    if running:
        import pytest

        pytest.skip(
            f"heavy sim job running ({reason}); skipping slow test to avoid resource "
            f"contention — set NADOC_IGNORE_SIM_GUARD=1 to override"
        )


# ---------------------------------------------------------------------------
# Fast-suite budget: per-test duration watchdog
# ---------------------------------------------------------------------------
# The per-change suite (`just test-smart` / `just test-fast`, i.e. `-m "not slow"`)
# has a hard wall-clock budget (60 s, enforced by scripts/test_guard.sh). It only
# stays under it if nothing heavy creeps in unmarked.
#
# This hook times every test and flags any UNMARKED (not `slow`) test whose total
# setup+call+teardown exceeds NADOC_PER_TEST_BUDGET_SEC (default 5 s). Violators are
# written to .nadoc-slow-candidates.json (gitignored) with the whole top-25 for
# context, and listed in the terminal summary. That file is the input to the triage
# subagent (.claude/skills/triage-slow-tests), which decides whether a violator gets
# relegated to the slow suite (`slow` + area marker in _SLOW_* above) or optimised.
#
# xdist note: the controller receives every worker's reports through this same hook,
# so the tallies aggregate there; workers are identified by `config.workerinput` and
# skip the write.
_PER_TEST_BUDGET_SEC = float(os.environ.get("NADOC_PER_TEST_BUDGET_SEC", "5"))
_SLOW_CANDIDATES_FILE = ".nadoc-slow-candidates.json"

# nodeid -> {"seconds": float, "slow": bool}
_DURATIONS: dict[str, dict] = {}


def pytest_runtest_logreport(report):
    entry = _DURATIONS.setdefault(report.nodeid, {"seconds": 0.0, "slow": False})
    entry["seconds"] += report.duration
    if "slow" in getattr(report, "keywords", {}):
        entry["slow"] = True


def pytest_sessionfinish(session, exitstatus):
    # Focused development runs are not fast-suite placement measurements. Keep
    # their timings in pytest --durations without replacing the broad-suite report.
    if os.environ.get("NADOC_TEST_SCOPE") == "focused":
        return
    if hasattr(session.config, "workerinput"):
        return  # xdist worker — the controller owns the aggregate report
    if not _DURATIONS:
        return

    ranked = sorted(_DURATIONS.items(), key=lambda kv: -kv[1]["seconds"])
    violators = [
        {"nodeid": nid, "seconds": round(d["seconds"], 2)}
        for nid, d in ranked
        if not d["slow"] and d["seconds"] > _PER_TEST_BUDGET_SEC
    ]
    # Per-FILE totals matter as much as per-test ones: `--dist loadfile` pins a file's
    # tests to one worker, so the slowest single file is a hard floor on the suite's
    # wall clock no matter how many cores we throw at it.
    by_file: dict[str, dict] = {}
    for nid, d in _DURATIONS.items():
        f = by_file.setdefault(
            nid.split("::", 1)[0], {"seconds": 0.0, "n": 0, "n_slow_marked": 0}
        )
        f["seconds"] += d["seconds"]
        f["n"] += 1
        f["n_slow_marked"] += int(d["slow"])

    # Was a production sim eating the machine while these timings were taken?  Read from
    # the cache primed in pytest_configure, i.e. the CLEAN startup window — a sim spawned
    # by a test body later can't flip this.  A NAMD job at +p16 on a 16-core box (load
    # average ~16) inflates every wall-clock number here, and pytest runs at `nice -n 10`
    # so it is the side that yields.  Under those conditions a 5-11 s "violator" is
    # indistinguishable from a healthy 2 s test, so the numbers are recorded but the
    # guard must NOT demand triage on them.  See scripts/test_guard.sh step 5.
    sim_running, sim_reason = _sim_guard()

    payload = {
        "per_test_budget_sec": _PER_TEST_BUDGET_SEC,
        "total_test_seconds": round(sum(d["seconds"] for d in _DURATIONS.values()), 1),
        "n_tests": len(_DURATIONS),
        "sim_running": sim_running,
        "sim_reason": sim_reason,
        "slowest_files_15": [
            {
                "file": f,
                "seconds": round(v["seconds"], 1),
                "n_tests": v["n"],
                "n_slow_marked": v["n_slow_marked"],
            }
            for f, v in sorted(by_file.items(), key=lambda kv: -kv[1]["seconds"])[:15]
        ],
        "violators": violators,
        "slowest_25": [
            {"nodeid": nid, "seconds": round(d["seconds"], 2), "slow_marked": d["slow"]}
            for nid, d in ranked[:25]
        ],
    }
    try:
        root = str(session.config.rootpath)
        with open(os.path.join(root, _SLOW_CANDIDATES_FILE), "w") as fh:
            json.dump(payload, fh, indent=2)
    except OSError:
        pass  # never fail a test run over a report file

    if violators:
        tr = session.config.pluginmanager.get_plugin("terminalreporter")
        if tr is not None:
            tr.write_sep("=", "SLOW-TEST BUDGET", yellow=True)
            if sim_running:
                tr.write_line(
                    f"{len(violators)} unmarked test(s) over the {_PER_TEST_BUDGET_SEC}s "
                    f"budget, but a heavy sim was running ({sim_reason}) — these timings "
                    f"are NOT trustworthy and no triage is owed. Re-measure on an idle "
                    f"machine before relegating anything."
                )
            else:
                tr.write_line(
                    f"{len(violators)} unmarked test(s) over the {_PER_TEST_BUDGET_SEC}s "
                    f"per-test budget — they belong in the slow suite:"
                )
            for v in violators[:10]:
                tr.write_line(f"  {v['seconds']:6.1f}s  {v['nodeid']}")
            tr.write_line(
                f"full report: {_SLOW_CANDIDATES_FILE}  "
                f"(triage: .claude/skills/triage-slow-tests)"
            )


@pytest.fixture(autouse=True)
def _isolated_replay_cache():
    """The incremental replay cache is process-global; isolate every test."""
    from backend.core import part_replay_cache
    part_replay_cache.clear()
    yield
    part_replay_cache.clear()
