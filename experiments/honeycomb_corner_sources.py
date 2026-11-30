"""Native HC study authoring; preserve the actual platform's upstream history."""

from pathlib import Path
from unittest.mock import patch

SIX_HB_CELLS = [(0, 1), (1, 1), (1, 2), (1, 3), (0, 3), (0, 2)]
PLATFORM = Path("workspace/Shared Designs/Corner Studies/Honeycomb_platform.nadoc")


def source(
    angle, direction, *, position=84, platform=False, platform_source=None, rings=None, cells=None
):
    from backend.api import headless_build as hb, state
    from backend.api.routes_corner import CreateCornerRequest, create_corner
    from backend.core.models import Design, LatticeType

    # Only suppress display scheduling; all construction remains native.
    with patch(
        "backend.api.corner_background.ensure", return_value="hc-study-no-worker"
    ):
        with hb.scratch_session(LatticeType.HONEYCOMB):
            if platform:
                state.set_design(
                    platform_source.model_copy(deep=True)
                    if platform_source is not None
                    else Design.model_validate_json(PLATFORM.read_text())
                )
            else:
                cells = cells if cells is not None else (
                    SIX_HB_CELLS
                    if rings is None
                    else [(r, c) for r in (0, 1) for c in range(1, 2 * rings + 2)]
                )
                hb.create_bundle(
                    cells,
                    168,
                    lattice=LatticeType.HONEYCOMB,
                    name=f"HC {len(cells)}HB - Corner {angle}deg - direction {direction} - bp{position}",
                    separate_fresh_extrusions=False,
                )
                hb.add_cluster(
                    "HC lookup donor", [h.id for h in state.get_or_404().helices]
                )
            before, revision = state.copy_for_persist()
            cluster = next(
                c
                for c in before.cluster_transforms
                if set(c.helix_ids) == {h.id for h in before.helices}
            )
            create_corner(
                CreateCornerRequest(
                    cluster_id=cluster.id,
                    position_bp=position,
                    angle_deg=angle,
                    direction_deg=direction,
                    expected_design_id=before.id,
                    expected_revision=revision,
                )
            )
            return state.get_or_404().model_copy(deep=True)
