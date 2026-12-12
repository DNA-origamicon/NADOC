"""Scoped fitting refresh compared with an independent full native emission."""

from uuid import uuid4

import pytest

from backend.core import nanoparticle_geometry_reuse as reuse
from backend.core.design_geometry import fitting_geometry
from backend.core.attachment_geometry_dependencies import attachment_geometry_change
from backend.core.models import Design
from backend.api.part_evaluation import evaluate
from experiments.nanoparticle_distal_review import append_fit
from experiments.nanoparticle_multi_distal_review import source
from tests.plasmonic_input import PLASMONIC_PATH, read_plasmonic_input

pytestmark = [pytest.mark.headless, pytest.mark.slow]


def test_recorded_attachments_keep_every_native_record_with_local_refresh(monkeypatch):
    base, selections = source(2)
    original = base.model_dump_json()
    refresh, emit = reuse.refresh_attachment_geometry, reuse._geometry_for_helices
    scopes, checked = [], []

    def local(design, helices):
        scopes.append((len(helices), len(design.helices)))
        return emit(design, helices)

    def observed(before, after, records):
        actual = refresh(before, after, records)
        assert actual == fitting_geometry(after)
        checked.append(after.id)
        return actual

    monkeypatch.setattr(reuse, '_geometry_for_helices', local)
    monkeypatch.setattr(reuse, 'refresh_attachment_geometry', observed)
    current = base
    for overhang, strand in selections:
        current = append_fit(current, 'nanoparticle-attach-overhang',
                             {'nanoparticle_id': 'gold', 'overhang_id': overhang,
                              'strand_id': strand})
    assert len(checked) >= 2
    assert scopes and all(0 < changed < total for changed, total in scopes)
    assert len(current.feature_log) == len(base.feature_log) + 2
    assert base.model_dump_json() == original


@pytest.mark.parametrize(('particle', 'target'), [
    ('04e5b741-253d-5c0b-aaad-285bdb8e9445', 'ovhg_h_XY_2_3_71_3p'),
    ('b888ceb6-a433-40fd-b176-0338f6968d2c', 'ovhg_h_XY_2_3_7_3p'),
])
def test_plasmonic_overhang_pose_keeps_unchanged_scaffold_domains_local(monkeypatch, particle, target):
    path = PLASMONIC_PATH
    raw = read_plasmonic_input(path)
    source = Design.model_validate_json(raw)
    refresh = reuse.refresh_attachment_geometry
    scopes = []

    def observed(before, after, records):
        actual = refresh(before, after, records)
        assert actual == fitting_geometry(after)
        change = attachment_geometry_change(before, after)
        scopes.append(change.helices)
        return actual

    monkeypatch.setattr(reuse, 'refresh_attachment_geometry', observed)
    result = evaluate(source, {
        'request': {'operation': 'append', 'kind': 'nanoparticle-attach-overhang',
                    'params': {'nanoparticle_id': particle, 'overhang_id': target},
                    'expected_revision': 7},
        'header': {'identity': str(uuid4()), 'timestamp': '2026-12-12T12:00:00+00:00',
                   'source_revision': 7, 'source_design_id': source.id,
                   'attachment_recording_version': 1},
    })
    assert result['status'] == 'ready', result
    candidate = Design.model_validate(result['candidate'])
    assert candidate.feature_log[:-1] == source.feature_log
    host = next(o for o in source.overhangs if o.id == target)
    strand = next(s for s in source.strands if s.id == host.strand_id)
    domains = {domain.helix_id for domain in strand.domains}
    assert len(domains) > 1  # The regression requires a multi-helix scaffold.
    assert scopes and any(not domains <= scope for scope in scopes)
    for before, after in ((source, candidate), (candidate, source)):
        change = attachment_geometry_change(before, after)
        assert change is not None and host.strand_id in change.strands
        full = fitting_geometry(after)
        assert refresh(before, after, fitting_geometry(before)) == full
        retained = [n for n in fitting_geometry(before) if n['helix_id'] not in change.helices]
        retained.extend(reuse._geometry_for_helices(after, change.helices))
        key = lambda n: (n['helix_id'], n['bp_index'], n['direction'], n.get('copy_k', 0))
        assert {key(n): n for n in retained} == {key(n): n for n in full}
    assert path.read_bytes() == raw
