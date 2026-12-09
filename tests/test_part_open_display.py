"""Opening defers optional work, retains native placement, and never edits source."""
import orjson
import pytest

from backend.api import corner_background as jobs, state
from backend.api import scaffold_corner_display
from backend.api.crud import get_active_design
from backend.api.part_geometry_response import response
from backend.core.native_geometry_binary import unpack_geometry_binary
from backend.library import corner_runtime_store as runtime
from tests.test_corner_solved_reuse import native_corner  # noqa: F401


@pytest.mark.slow
def test_open_defers_reconstruction_but_full_requests_keep_native_contract(native_corner, monkeypatch):  # noqa: F811
    from tests.test_corner_solved_reuse import resize_remote_end
    native_corner = resize_remote_end()
    from backend.api.corner_background_geometry import geometry
    from backend.core.design_geometry import _compact_geometry_from_nucleotides
    source = native_corner.model_dump_json()
    expected = geometry(native_corner, native_corners=False)
    key = runtime.key_for(native_corner)
    # A real authored input, but deliberately cold optional derived caches.
    monkeypatch.setattr(jobs, 'load', lambda *a, **kw: None)
    with monkeypatch.context() as patch:
        def forbidden(*a, **kw):
            pytest.fail('Opening launched a foreground native build or validation job')
        patch.setattr(jobs, 'ensure', forbidden)
        patch.setattr('backend.api.corner_projection_worker.prepare_corner_display_pair', forbidden)
        patch.setattr('backend.api.part_edit_preparation.prepare_current', forbidden)
        result = jobs.display(native_corner, defer_native=True)
        assert result['corner_background']['status'] == 'queued'
        assert result['nucleotides'] == expected['nucleotides']
        assert get_active_design()['design']['id'] == native_corner.id
        binary = response(result, 'ndgb1')
        decoded = unpack_geometry_binary(binary.body)
        assert decoded['nucleotides_compact'] == _compact_geometry_from_nucleotides(expected['nucleotides'])
        assert decoded['straight_positions_by_helix'] == expected['straight_positions_by_helix']
        assert binary.headers['content-encoding'] == 'identity'
        assert orjson.loads(response(result, 'json').body)['nucleotides'] == expected['nucleotides']
    calls = []
    monkeypatch.setattr(jobs, 'ensure', lambda *_: key)
    monkeypatch.setattr('backend.api.corner_projection_worker.prepare_corner_display_pair',
                        lambda *a, **kw: calls.append('native'))
    monkeypatch.setattr('backend.api.corner_background_geometry.geometry',
                        lambda *a, **kw: {'nucleotides': [], 'helix_axes': [], 'native': kw['native_corners']})
    assert jobs.display(native_corner)['native'] is True
    assert calls == ['native']
    assert native_corner.model_dump_json() == source
    assert state.get_or_404() is native_corner


def test_native_display_arrives_before_advisory_review_even_when_review_fails(monkeypatch):
    from backend.core.part_history_contract import create_empty_part
    design = create_empty_part('Background contract', 'SQUARE')
    before = design.model_dump_json()
    model, packet, stages = object(), {'nucleotides': ['native'], 'helix_axes': []}, []
    monkeypatch.setattr('backend.core.atomistic.build_atomistic_model', lambda _: model)
    monkeypatch.setattr('backend.api.corner_background_geometry.geometry', lambda d, m: packet)
    monkeypatch.setattr(runtime, 'save', lambda key, value: stages.append(value))
    def reject(*a, **kw):
        assert stages[-1]['status'] == 'checking'
        assert stages[-1]['geometry'] is packet
        raise ValueError('Existing geometry finding')
    monkeypatch.setattr('backend.api.part_scaffold_join_geometry.check_routed_join', reject)
    result = scaffold_corner_display.evaluate_preserved(design, 'key')
    assert result['corner_status'] == 'issues'
    assert stages[-1]['geometry'] is packet
    assert stages[-1]['detail'] == 'Existing geometry finding'
    assert design.model_dump_json() == before


def test_extension_open_preserves_beads_and_completes_exact_native_slabs(monkeypatch, tmp_path):
    from backend.api import headless_build as hb, routes_extensions
    from backend.api.corner_background_worker import evaluate
    from backend.core.design_geometry import _geometry_for_design
    from backend.core.models import LatticeType
    monkeypatch.setenv('NADOC_DISPLAY_CACHE_DIR', str(tmp_path))
    monkeypatch.setattr(jobs, 'ensure', lambda *a, **kw: None)
    with hb.scratch_session(LatticeType.HONEYCOMB):
        hb.create_bundle([[0, 0]], 12, lattice=LatticeType.HONEYCOMB,
                         separate_fresh_extrusions=False)
        routes_extensions.add_strand_extension(routes_extensions.StrandExtensionRequest(
            strand_id=state.get_or_404().strands[0].id, end='five_prime', sequence='AC'))
        design = state.get_or_404()
        before = design.model_dump_json()
        expected = _geometry_for_design(design)
        saved = {}
        monkeypatch.setattr(jobs, 'load', lambda key, **kw: saved.get(key))
        monkeypatch.setattr(runtime, 'load', lambda key, **kw: saved.get(key))
        monkeypatch.setattr(runtime, 'save', lambda key, value: saved.update({key: value}))
        with monkeypatch.context() as patch:
            def forbidden(*a, **kw):
                pytest.fail('Initial extension display rebuilt atoms or launched a worker')
            patch.setattr(jobs, 'ensure', forbidden)
            patch.setattr('backend.core.extension_slabs.attach_extension_slabs', forbidden)
            packet = jobs.display(design, defer_native=True)
        actual = packet['nucleotides']
        assert [n['backbone_position'] for n in actual] == [n['backbone_position'] for n in expected]
        for n, full in zip(actual, expected):
            if n.get('extension_id'):
                assert n['slab_position'] is None and full['slab_position'] is not None
            else:
                assert n == full
        key = runtime.key_for(design)
        assert evaluate(design, key)['corner_status'] == 'complete'
        assert saved[key]['validation_scope'] == 'extension-display-only'
        assert saved[key]['geometry']['nucleotides'] == expected
        assert jobs.display(design, defer_native=True)['nucleotides'] == expected
        assert design.model_dump_json() == before
