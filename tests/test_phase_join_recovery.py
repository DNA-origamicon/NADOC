"""Reproduce production trim, transfer and torsion recovery at fixed user inputs."""

from types import SimpleNamespace
import numpy as np
import pytest
from backend.api import headless_build as editor
from backend.api.doc_context import _skip_geometry
from backend.api.part_phase_join import recorded_choices, replay, _params
from backend.core.cluster_join import join_preview_token
from backend.core.models import LatticeType
from backend.core.phase_join import registration
from backend.core.phase_join_search import search
from backend.core.phase_join_contacts import seam_findings
from backend.core.phase_join_pairs import PairedLookup
from tests.test_phase_join import settings, make_inputs


@pytest.mark.parametrize(
    "error,valid", [(0.999e-9, True), (1e-9, False), (float("nan"), False)]
)
def test_transfer_rejects_only_the_bad_candidate(error, valid):
    def rewrite(*args):
        return error

    buf = np.zeros(1)
    engine = SimpleNamespace(
        period=32, master=buf, body=buf, idx=buf, bank=SimpleNamespace(torsions=buf)
    )
    lookup = SimpleNamespace(
        engine=engine,
        bank=np.array([[0, 0, 3, 3], [0, 0, 3, 3]], np.int64),
        joint={(3, 3): 0},
        pose=(90, 0),
        reg=buf,
        api=SimpleNamespace(rewrite=rewrite),
    )
    tails = [
        SimpleNamespace(ids=[i], q=np.zeros((1, 3, 6)), xyz=np.zeros((1, 3, 22, 3)))
        for i in (0, 1)
    ]
    fit = PairedLookup._transfer(lookup, 2, 2, tails, [0, 0, 3, 3])
    assert (fit is not None) == valid


@pytest.mark.slow
@pytest.mark.parametrize(
    "length,angle,depth,bp,face,end,roll",
    [
        (833, 5, 1, 393, "column+", "start", 1),  # shared donor rebase
        (833, 175, 4, 398, "row+", "start", 0),  # contacting paired lane
        (385, 15, 1, 166, "row+", "end", 2),  # residual insert
    ],
)
def test_registered_lane_recovers_without_changing_user_inputs(
    length, angle, depth, bp, face, end, roll
):
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.SQUARE):
            source = make_inputs(stem_origin=14, host_bp=length, stem_bp=length)
            before = source.model_dump_json()
            body = settings(
                source,
                corner_depth=depth,
                side_face=face,
                end_face=end,
                quarter_turns=roll,
                attachment_bp=bp,
                intersection_angle_deg=angle,
            )
            plan = registration(source, body)
            proof = join_preview_token(source, body)
            chosen, records, result, _ = search(source, body, proof[:14], plan)
            assert not seam_findings(result, chosen)[2]
            choices = recorded_choices(plan, chosen, records, result)
            assert replay(source, _params(body, proof, choices))[0] == result
            assert source.model_dump_json() == before
            assert chosen.roll == roll * 90 and chosen.beam.angle == angle
            if depth == 4:
                assert chosen.recut
    finally:
        _skip_geometry.reset(token)
