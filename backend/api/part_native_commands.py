"""Native sequence, loop/skip and pattern adapters for independent recipe replay."""

from backend.core.models import LoopSkip

LOOP_COMMANDS = frozenset(
    {
        "strand-loop-set",
        "loop-skip-insert",
        "loop-skip-twist",
        "loop-skip-bend",
        "loop-skip-clear",
        "loop-skip-clear-all",
    }
)
SEQUENCE_COMMANDS = frozenset({"assign-scaffold-sequence", "assign-staple-sequences", "assign-unpaired-t"})
PATTERN_COMMANDS = frozenset({"circular-pattern", "linear-pattern"})


def build_loop(kind, design, params):
    if kind == "strand-loop-set":
        from backend.core.strand_loops import set_loop
        return set_loop(design, params)
    from backend.core.loop_skip_calculator import (
        apply_loop_skips,
        twist_loop_skips,
        bend_loop_skips,
    )

    if kind in {"loop-skip-clear", "loop-skip-clear-all"}:
        from backend.core.loop_skip_calculator import (
            clear_loop_skips,
            clear_all_loop_skips,
        )

        return (
            clear_all_loop_skips(design)
            if kind.endswith("-all")
            else clear_loop_skips(
                design, params["helix_ids"], params["plane_a_bp"], params["plane_b_bp"]
            )
        )
    if kind == "loop-skip-insert":
        helix = design.find_helix(params["helix_id"])
        if helix is None:
            raise ValueError("Loop/skip helix is missing")
        bp, delta = params["bp_index"], params["delta"]
        if type(delta) is not int or not -1 <= delta <= 512:
            raise ValueError("Invalid loop/skip delta")
        if delta == 0:
            updated = helix.model_copy(
                update={"loop_skips": [m for m in helix.loop_skips if m.bp_index != bp]}
            )
            return design.copy_with(
                helices=[updated if h.id == helix.id else h for h in design.helices]
            )
        if not helix.bp_start <= bp < helix.bp_start + helix.length_bp:
            raise ValueError("Loop/skip position outside helix")
        mods = {helix.id: [LoopSkip(bp_index=bp, delta=delta)]}
    else:
        helices = [design.find_helix(hid) for hid in params["helix_ids"]]
        if not helices or any(h is None for h in helices):
            raise ValueError("Loop/skip target helix is missing")
        a, b = int(params["plane_a_bp"]), int(params["plane_b_bp"])
        if kind == "loop-skip-twist":
            mods = twist_loop_skips(helices, a, b, float(params["target_twist_deg"]))
        else:
            mods = bend_loop_skips(
                helices,
                a,
                b,
                float(params["radius_nm"]),
                float(params.get("direction_deg", 0)),
            )
    return apply_loop_skips(design, mods)


def build_sequence(kind, design, params):
    from backend.core.sequences import assign_staple_sequences
    from backend.core.scaffold_sequence_scope import assign_scoped_sequence

    if kind == "assign-unpaired-t":
        from backend.core.unpaired_sequence import assign_unpaired_t
        return assign_unpaired_t(design)[0]
    if kind == "assign-staple-sequences":
        return assign_staple_sequences(design)
    return assign_scoped_sequence(design, params)[0]
