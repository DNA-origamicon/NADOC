"""Recover the saved attachment recipe through the native numerical repair tool.

No snapshot is substituted for construction and no old engine pin is trusted.
The original source is replaced only by the mandatory publication guard.
"""
import argparse
import hashlib
import json
from pathlib import Path

from backend.api.part_proof_commands import dependencies, execute_long
from backend.api.part_recipe_repair import prepare_repair
from backend.core.models import Design
from backend.core.project_revisions import ProjectRevisionStore, refresh_active_revision


def recover(path, revision):
    raw = path.read_bytes()
    current = Design.model_validate_json(raw)
    store = ProjectRevisionStore(path.parent)
    saved = store.load_design(current.id, revision)
    # Revision snapshots intentionally omit the document wrapper. Restore its
    # actual current ownership/branch pointers, without inventing document events.
    source = saved.model_copy(update={name: getattr(current, name) for name in (
        'loadouts', 'active_loadout_id', 'last_editable_loadout_id')})
    actions = [{'action': 'upgrade_numerical_contract', 'feature_id': f.id,
                'expected_engine': f.params['engine']}
               for f in source.feature_log if getattr(f, 'op_kind', None) == 'nanoparticle-attach-overhang']
    request = {'repair_version': 1, 'expected_design_id': source.id,
               'expected_revision': 0, 'actions': actions}
    result = prepare_repair(source, request, source_revision=0,
                            executor=execute_long, dependency_resolver=dependencies)
    if result['status'] != 'ready':
        raise RuntimeError(json.dumps(result))
    return raw, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args()
    raw, result = recover(args.path, args.revision)
    candidate = result['candidate']
    from backend.core.part_history_contract import assess_part_history
    proof = assess_part_history(candidate, execute=execute_long, dependencies=dependencies)
    assert proof['status'] == 'verified', proof
    report = {'source_sha256': hashlib.sha256(raw).hexdigest(), 'recovered_revision': args.revision,
              'repair': result['repair'], 'proof': proof, 'feature_count': len(candidate.feature_log),
              'applied_connections': sum(v.applied for v in candidate.nanoparticle_connection_versions)}
    print('Recovered native recipe:', len(candidate.feature_log), 'features;', report['applied_connections'], 'attachments', flush=True)
    if args.publish:
        from scripts.agent_structure_guard import _audit, publish
        from scripts.agent_bond_review import require_bond_review
        # Check the regenerated part before advancing the real revision store.
        require_bond_review(candidate)
        _audit(candidate.model_copy(update={'loadouts': [], 'active_loadout_id': None,
                                           'last_editable_loadout_id': None}),
               document=False, executor=execute_long)
        if args.path.read_bytes() != raw:
            raise RuntimeError('Source changed during recovery; refusing replacement')
        candidate = refresh_active_revision(args.path.parent, candidate)
        report['publication'] = publish(candidate, args.path, expected_existing_sha256=report['source_sha256'])
        report['reopened_sha256'] = hashlib.sha256(args.path.read_bytes()).hexdigest()
        print('Published and independently reopened/audited:', args.path, flush=True)
    output = Path('.development-artifacts/np-attachment-audit/plasmonic-recovery.json')
    output.write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
