"""Native angle diagnostics must not masquerade as structural or engine failure."""
from copy import deepcopy

import pytest

from backend.api.corner_completion import NATIVE_SCOPE, native_angle_advisory


def angle_only():
    return dict(passed=False, strict=dict(passed=False, bridge_angles_pass=False,
        max_bridge_angle_deviation_deg=76.4, backbone_bonds_pass=True,
        severe_contact_found=False, ring_piercing_found=False),
        templates=[dict(passed=True, clashes=[], piercings=[])],
        whole=dict(clashes=[], piercings=[]))


def test_angle_only_native_completion_preserves_failed_library_verdict():
    verdict = angle_only()
    before = deepcopy(verdict)
    assert native_angle_advisory(verdict)
    assert verdict == before
    from backend.library.corner_validated_result import publish
    with pytest.raises(ValueError, match='Unvalidated'):
        publish(None, None, verdict, {})


@pytest.mark.parametrize('field,value', [
    ('severe_contact_found', True), ('ring_piercing_found', True),
    ('backbone_bonds_pass', False), ('backbone_bonds_pass', None),
    ('reason', 'nonfinite-atoms'), ('max_bridge_angle_deviation_deg', float('nan')),
    ('max_bridge_angle_deviation_deg', float('inf')),
    ('max_bridge_angle_deviation_deg', None),
])
def test_actual_or_unknown_failures_are_never_advisories(field, value):
    verdict = angle_only()
    verdict['strict'][field] = value
    assert not native_angle_advisory(verdict)


@pytest.mark.parametrize('field,value', [
    ('whole', {}), ('whole', dict(clashes=[{'serials': [1, 2]}], piercings=[])),
    ('templates', []), ('templates', [dict(passed=False, clashes=[], piercings=[{}])]),
])
def test_missing_or_failed_local_and_whole_checks_remain_failures(field, value):
    verdict = angle_only()
    verdict[field] = value
    assert not native_angle_advisory(verdict)


def test_native_completion_admits_existing_geometry_without_certifying_candidate(monkeypatch):
    from backend.api import corner_background as jobs
    from backend.library import corner_runtime_store as cache
    from backend.library.corner_validated_result import geometry_for_apply
    from backend.core.part_history_contract import create_empty_part
    from fastapi import HTTPException

    design = create_empty_part('advisory', 'SQUARE')
    key = cache.key_for(design)
    monkeypatch.setattr(jobs, 'applies', lambda _: True)
    cache.save(key, dict(status='complete', validation_scope=NATIVE_SCOPE,
                        screen=angle_only()['strict'], retryable=False))
    jobs.require_validated(design)
    assert jobs.ensure(design) == key and not jobs._jobs
    assert jobs.inspect(design)['corner_background']['status'] == 'complete'
    assert geometry_for_apply(design) is None
    assert cache.validated_model(design) is None
    monkeypatch.setattr(jobs, 'ensure', lambda _: None)
    for value in [dict(status='complete'), dict(status='issues', screen=angle_only()['strict'])]:
        cache.save(key, value)
        with pytest.raises(HTTPException):
            jobs.require_validated(design)
