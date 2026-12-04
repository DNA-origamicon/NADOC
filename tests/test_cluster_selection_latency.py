"""The requested two-layer benchmark uses native construction and exact selections."""
from time import perf_counter

import numpy as np

from backend.api import crud, routes_clusters as routes, state
from backend.core.cluster_bases import occupied_keys
from backend.core.deformation import deformed_nucleotide_arrays
from backend.core.models import Design
from tests.test_geometry_group_history import document as document, _verified


def test_two_square_layers_preserve_geometry_and_replay_under_500ms(document):
    crud.create_bundle(crud.BundleRequest(cells=[[r, c] for r in range(2) for c in range(3)],
        length_bp=64, lattice_type="SQUARE"))
    source = state.get_or_404()
    original = {h.id: deformed_nucleotide_arrays(h, source)['positions'] for h in source.helices}
    timings = []
    for row in range(2):
        ids = [h.id for h in source.helices if h.grid_pos[0] == row]
        assert len(ids) == 3
        bases = [dict(helix_id=h, bp_index=bp, direction=d, copy_k=k)
                 for h, bp, d, k in occupied_keys(source) if h in ids]
        start = perf_counter()
        response = routes.add_cluster(routes.AddClusterBody(name=f"Layer {row + 1}", helix_ids=ids, base_ids=bases))
        timings.append((f"create {row + 1}", (perf_counter() - start) * 1000))
        assert response['geometry_unchanged']
    created = Design.model_validate_json(state.get_or_404().model_dump_json())
    _verified(created)
    for h in created.helices:
        np.testing.assert_array_equal(deformed_nucleotide_arrays(h, created)['positions'], original[h.id])
    for cluster in created.cluster_transforms:
        if cluster.is_default:
            continue
        start = perf_counter()
        response = routes.delete_cluster(cluster.id)
        timings.append((f"dissolve {cluster.name}", (perf_counter() - start) * 1000))
        assert response['geometry_unchanged']
    final = Design.model_validate_json(state.get_or_404().model_dump_json())
    _verified(final)
    for h in final.helices:
        np.testing.assert_array_equal(deformed_nucleotide_arrays(h, final)['positions'], original[h.id])
    print('CLUSTER_SERVER_LATENCY', timings)
    for action, ms in timings:
        assert ms < 500, (action, ms)
