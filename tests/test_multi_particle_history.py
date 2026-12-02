"""Successive particle additions remain replayable after sidebar group edits."""
from datetime import datetime, timezone
from uuid import uuid4
import numpy as np
import pytest
from backend.api.part_evaluation import evaluate
from backend.api.part_evaluation_worker import native_thread_limit
from backend.api.part_proof_commands import execute_long, dependencies
from backend.api.part_history_revert import prepare_revert
from backend.api.part_history_suppression import prepare_suppression
from backend.api.crud import _seek_feature_log
from backend.core.models import Design
from backend.core.part_history_contract import assess_part_history
from experiments.recorded_review_process import Process
from experiments.nanoparticle_multi_distal_review import source
from experiments.nanoparticle_distal_review import append_fit
from tests.conftest import valid_overhang_sites

pytestmark = [pytest.mark.headless, pytest.mark.slow]


def test_three_successive_particles_attach_revert_suppress_and_scrub():
    with native_thread_limit():
        base, selections = source(1)
        p = Process('Successive nanoparticle history', executor=execute_long)
        target, handle = selections[0]
        p.design = append_fit(base, 'nanoparticle-attach-overhang', {
            'nanoparticle_id': 'gold', 'overhang_id': target, 'strand_id': handle})
        first_particle = p.design.nanoparticles[0]
        for i in (1, 2):
            particle, host = f'gold-{i}', str(uuid4())
            add = lambda kind, params: p.append(kind, {'_proof_version': 1, **params}, kind)
            add('staple-groups-set', {'groups': [g.model_copy(update={'strand_ids': []}).model_dump(mode='json')
                if j == 0 else g.model_dump(mode='json') for j, g in enumerate(p.design.staple_groups)]})
            add('helix-add-at-cell', {'row': i*100, 'col': 0, 'length_bp': 42,
                'populate_strands': True, '_helix_id': host,
                '_scaffold_id': f'scaffold-{host}', '_staple_id': f'staple-{host}'})
            site = next(s for s in valid_overhang_sites(p.design) if s['helix_id'] == host and not s['is_five_prime'])
            old = {o.id for o in p.design.overhangs}
            add('overhang-extrude', {'history_seed': str(uuid4()), **site,
                'direction': site['direction'].value, 'length_bp': 20})
            target = next(o.id for o in p.design.overhangs if o.id not in old)
            add('overhang-sequence', {'overhang_id': target, 'sequence': 'ACGT'*5, 'defer_reassign': False})
            add('nanoparticle-create', {'nanoparticle_version': 1, 'nanoparticle_id': particle, 'diameter_nm': 10.})
            h = next(h for h in p.design.helices if h.id == host)
            pose = np.eye(4); pose[:3, 3] = [h.axis_start.x, h.axis_start.y, h.axis_start.z+25]
            add('nanoparticle-patch', {'nanoparticle_version': 1, 'nanoparticle_id': particle, 'pose': pose.reshape(-1).tolist()})
            add('nanoparticle-conjugate', {'thiol_version': 1, 'history_seed': str(uuid4()),
                'nanoparticle_id': particle, 'conjugation_id': f'graft-{i}', 'replace_conjugation_ids': [],
                'scheme': 'direct_thiol', 'sequence': 'ACGT'*5, 'count': 1,
                'attach_end': '5p', 'spacer_nm': None, 'seed': 17})
            before = p.design
            handle = before.nanoparticle_conjugations[-1].surface_strands[0].strand_id
            result = evaluate(before, {'header': {'identity': str(uuid4()),
                'timestamp': datetime.now(timezone.utc).isoformat()}, 'request': {
                'operation': 'append', 'kind': 'nanoparticle-attach-overhang', 'expected_revision': 0,
                'params': {'nanoparticle_id': particle, 'overhang_id': target, 'strand_id': handle}}})
            assert result['status'] == 'ready', result.get('issues')
            p.design = Design.model_validate(result['candidate'])
            assert p.design.nanoparticles[0] == first_particle
        final = Design.model_validate_json(p.design.model_dump_json())
        assert len(final.nanoparticle_connection_versions) == 3
        assert assess_part_history(final, execute=execute_long, dependencies=dependencies)['status'] == 'verified'
        last = len(final.feature_log)-1
        reverted, _ = prepare_revert(final, last, None, execute_long)
        assert len(reverted.nanoparticle_connection_versions) == 2
        suppressed, _ = prepare_suppression(final, last, True, executor=execute_long, dependency_resolver=dependencies)
        assert len(suppressed.nanoparticle_connection_versions) == 2
        restored, _ = prepare_suppression(suppressed, last, False, executor=execute_long, dependency_resolver=dependencies)
        assert restored.nanoparticle_connection_versions == final.nanoparticle_connection_versions
        for position in [-2, *range(len(final.feature_log)), -1]:
            assert _seek_feature_log(final, position).feature_log == final.feature_log
