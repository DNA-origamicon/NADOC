"""Exact sparse placement, provider misses, cancellation and source isolation."""
import json
from pathlib import Path
import numpy as np
import pytest
from backend.api import headless_build as hb, state
from backend.api.corner_preview import evaluate_corner_preview
from backend.core.models import LatticeType
from backend.library.corner_preview_library import PreviewLookup, endpoint_sites, library_root
from tests.conftest import SIX_HB_CELLS


def candidate():
    with hb.scratch_session(LatticeType.HONEYCOMB):
        hb.create_bundle(SIX_HB_CELLS, 168, lattice=LatticeType.HONEYCOMB, separate_fresh_extrusions=False)
        hb.add_cluster('Preview test', [h.id for h in state.get_or_404().helices], log=True)
        source, _ = state.copy_for_persist()
        cluster = next(c for c in source.cluster_transforms if c.name == 'Preview test')
        _, design = evaluate_corner_preview(source, dict(cluster_id=cluster.id, position_bp=84, angle_deg=90, direction_deg=0))
        return design


@pytest.mark.slow
def test_sparse_preview_is_exact_full_model_projection_and_preserves_source():
    from backend.core.corner_seam_projection import _project_model
    from backend.core.corner_seam_placement import corner_insert_links
    if not (library_root() / 'manifest.json').is_file():
        pytest.skip('Exported compact library not installed')
    design = candidate(); original = design.model_dump_json()
    lookup = PreviewLookup(design, 90)
    sparse = lookup.build(design, sites=endpoint_sites(design))
    assert len(lookup.events) == 6 and not lookup.misses
    full = lookup.build(design)
    assert len(sparse.atoms) < len(full.atoms) / 10
    links = corner_insert_links(design)
    first, second = _project_model(sparse, links), _project_model(full, links)
    assert first[0].keys() == second[0].keys()
    for key in first[0]:
        np.testing.assert_allclose(first[0][key], second[0][key], atol=1e-10, rtol=0)
    for link, inserts in first[1].items():
        for k, fields in inserts.items():
            for field, values in fields.items():
                np.testing.assert_allclose(values, second[1][link][k][field], atol=1e-10, rtol=0)
    assert design.model_dump_json() == original


@pytest.mark.slow
def test_missing_provider_has_explicit_misses_and_cannot_claim_a_hit(tmp_path):
    design = candidate()
    lookup = PreviewLookup(design, 90, root=tmp_path)
    lookup.build(design, sites=endpoint_sites(design))
    assert lookup.provider_status == 'unavailable'
    assert lookup.events == [] and len(lookup.misses) == 6


def test_corrupt_shard_is_refused_before_deserialization(tmp_path):
    class Design:
        lattice_type = LatticeType.HONEYCOMB
    (tmp_path/'manifest.json').write_text(json.dumps(dict(version=1, shards={'hc-a90': {'hc-a90.json.gz':'wrong'}})))
    (tmp_path/'hc-a90.json.gz').write_bytes(b'not trusted coordinates')
    with pytest.raises(ValueError, match='library changed'):
        PreviewLookup(Design(), 90, root=tmp_path)


@pytest.mark.slow
def test_cancelled_validation_reaps_child_and_releases_shared_buffers():
    from backend.api.corner_library_worker import evaluate
    class Cancelled(Exception):
        pass
    def check():
        raise Cancelled()
    from multiprocessing import active_children
    before = {p.pid for p in active_children()}
    with pytest.raises(Cancelled):
        evaluate(candidate(), 90, check, lambda event: None)
    assert {p.pid for p in active_children()} <= before

@pytest.mark.slow
def test_single_seam_miss_attempts_local_repair_without_publishing_bad_geometry(monkeypatch):
    import backend.library.corner_preview_library as library
    from backend.api.corner_library_preview import run
    class MissingOne(PreviewLookup):
        omitted = None
        def matches(self, anchor, keys):
            matches = super().matches(anchor, keys)
            if matches and self.omitted is None:
                self.omitted = matches[0][0]['id']
            return [] if any(m[0]['id'] == self.omitted for m in matches) else matches
    monkeypatch.setattr(library, 'PreviewLookup', MissingOne)
    design = candidate(); original = design.model_dump_json(); events = []
    result = run(design, 90, events.append)
    assert result['matched'] == 5 and result['total'] == 6
    assert result['trials'] and 'local_repair_ms' in result['timings']
    assert all(t['outside_selected_exact'] for t in result['trials'])
    assert all(e['candidate']['geometry_validated'] for e in events)
    assert bool(events) == result['score']['geometry_valid']
    assert design.model_dump_json() == original
