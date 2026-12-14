"""Native direction metadata and frontend/authoritative selected-pose parity."""
import json
from pathlib import Path
import subprocess

import pytest

from backend.core.join_t_matcher import corner_rails, direction_rules, scaffold_directions


def native_hc3_source():
    """The archived HC3 pre-Join dimensions/order, through recorded user commands."""
    from backend.api import headless_build as hb
    from backend.core.models import LatticeType
    from backend.api.doc_context import _skip_geometry
    token = _skip_geometry.set(True)
    try:
        host_cells = [(r,c) for r in range(4)
                      for c in (range(1,8) if r % 2 == 0 else range(7,0,-1))]
        stem_cells = ([(r,c) for r in range(4) for c in (11,12)]
                      + [(r,c) for r in range(4) for c in range(13,18)])
        d = hb.create_bundle(host_cells, 217, lattice=LatticeType.HONEYCOMB,
                             name='__e2e__join_direction_hc3')
        host = d.cluster_transforms[0].id
        hb.rename_cluster(host, 'Crossbar')
        d = hb.extrude_segment(stem_cells, 133, 0)
        stem = next(c.id for c in d.cluster_transforms if c.id != host)
        d = hb.rename_cluster(stem, 'Stem')
        return d.model_copy(deep=True), host, stem
    finally:
        _skip_geometry.reset(token)


def test_direction_table_is_the_native_seam_rule():
    rules = direction_rules()
    assert rules['version'] == 1
    assert len(rules['rails']) == 4
    for row in rules['rails']:
        assert [(c['host_direction'], c['stem_direction'], c['host_from'])
                for c in row['connections']] == list(corner_rails(row['side'], row['stem_high']))


def test_incomplete_and_conflicting_scaffold_coverage_is_not_guessed():
    from types import SimpleNamespace as NS
    from backend.core.models import Direction

    def domain(lo, hi, direction):
        return NS(helix_id='h', start_bp=lo, end_bp=hi, direction=direction)

    d = NS(strands=[NS(is_reference=False, is_scaffold=True,
                      domains=[domain(0, 2, Direction.FORWARD)])])
    assert scaffold_directions(d, {'h': (0, 3)}) == {}
    d.strands[0].domains.append(domain(2, 0, Direction.REVERSE))
    assert scaffold_directions(d, {'h': (0, 2)}) == {}


@pytest.mark.slow
@pytest.mark.parametrize('shape', ['rect', 'hex', 'hc3'])
def test_local_direction_and_alignment_agree_with_native_selected_pose(shape):
    from backend.api import headless_build as hb
    from backend.core.models import LatticeType
    from backend.core.join_end_side import EndSideJoinRequest, face_catalog, end_side_arrangements
    from tests.test_join_honeycomb import native_source

    cases = []
    with hb.scratch_session(LatticeType.HONEYCOMB):
        design, host, stem = native_hc3_source() if shape == 'hc3' else native_source(shape)
        before = design.model_dump_json()
        catalog = face_catalog(design)
        for c in catalog['clusters']:
            assert all(a['scaffold_direction'] in ('FORWARD', 'REVERSE')
                       for a in c['display_frame']['axes'])
        # Includes matching widths with forbidden directed rails, both ends,
        # half/full depths, oblique angles and shifted attachment stations.
        for side, rotation in [('hc-0', 180), ('hc-1', 30), ('hc-6', 0)]:
            for end in ('start', 'end'):
                for angle, station, depth in [(60, 32, .5), (90, 48, .5), (120, 64, 2)]:
                    body = EndSideJoinRequest(method='end_to_side', algorithm_version=6,
                        fixed_cluster_id=host, moving_cluster_id=stem, side_face=side,
                        end_face=end, rotation_deg=rotation, intersection_angle_deg=angle,
                        attachment_bp=station, corner_depth=depth,
                        expected_design_id=design.id, expected_revision=0)
                    try:
                        result = end_side_arrangements(design, body)
                        allowed = bool(result['arrangements'])
                    except ValueError:
                        allowed = False
                    cases.append(dict(catalog=catalog['clusters'], rules=catalog['direction_rules'],
                        first=dict(cluster_id=host, face_id=side), second=dict(cluster_id=stem, face_id=end),
                        params=body.model_dump(), expected=allowed))
        assert design.model_dump_json() == before
    code = """
import {readFileSync} from 'node:fs';
import {endSideLayout} from './frontend/src/scene/end_side_layout.js';
import {joinDirectionCompatibility} from './frontend/src/scene/join_direction_compatibility.js';
const cases=JSON.parse(readFileSync(0,'utf8'));
console.log(JSON.stringify(cases.map(c=>{
  try {return joinDirectionCompatibility(endSideLayout(c),c.rules).state}
  catch {return 'incompatible'}
})));
"""
    run = subprocess.run(['node', '--input-type=module', '-e', code], input=json.dumps(cases),
        capture_output=True, text=True, check=True, cwd=Path(__file__).resolve().parents[1])
    states = json.loads(run.stdout)
    assert len(states) == len(cases)
    assert any(c['expected'] for c in cases)
    assert any(not c['expected'] for c in cases)
    for case, state in zip(cases, states):
        assert (state == 'compatible') == case['expected'], (case['params'], state, case['expected'])
