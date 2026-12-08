"""Mandatory fail-closed publication boundary for agent-authored NADOC parts."""

import argparse
import hashlib
import json
import os
from pathlib import Path

from backend.core.models import Design
from backend.core.part_history_proof import command_rows
from experiments.recorded_review_process import ProcessRequired, verify


def _audit_with_process(design, *, document=True):
    """Require part authoring operations as well as complete process replay."""
    # Fail fast in-process on non-authoring steps before spawning the worker.
    for feature_id, kind, params in command_rows(design, 4000):
        if kind == 'diagnostic-process' or kind.startswith('assembly-'):
            action = params.get('action', kind)
            raise ProcessRequired(
                f'Feature {feature_id} ({action}) is not a user-facing part operation. '
                'Assembly and internal simulation/diagnostic steps cannot author a .nadoc part.'
            )
    # Native numerical histories must run in a bounded process even during the
    # independent physical/provenance audit. The worker runs `_audit`, which
    # repeats this check and performs the document audit and replay `verify`.
    # This is not a snapshot shortcut.
    from scripts.agent_structure_guard_worker import bounded_audit
    return bounded_audit(design, document=document)


def audit(design, *, document=True, bond_review=None):
    """Require documented bond review independently of construction replay."""
    from backend.core.skip_occupancy import require_occupied_skips
    require_occupied_skips(design)
    from scripts.agent_bond_review import require_bond_review
    review = require_bond_review(design, bond_review)
    result = _audit_with_process(design, document=document)
    return {**result, 'bond_review': review}


def _audit(design, *, document=True, executor=None, replay_cache=None):
    """Require part authoring operations as well as complete process replay."""
    from backend.core.skip_occupancy import require_occupied_skips
    require_occupied_skips(design)
    if replay_cache is None:
        replay_cache = {}
    for feature_id, kind, params in command_rows(design, 2000):
        if kind == 'diagnostic-process' or kind.startswith('assembly-'):
            action = params.get('action', kind)
            raise ProcessRequired(
                f'Feature {feature_id} ({action}) is not a user-facing part operation. '
                'Assembly and internal simulation/diagnostic steps cannot author a .nadoc part.'
            )
    if document and design.document_history:
        from scripts.agent_document_audit import audit as audit_document
        return audit_document(design, lambda branch, **kw: _audit(branch, executor=executor, replay_cache=replay_cache, **kw),
                              executor=executor, replay_cache=replay_cache)
    if design.document_history:
        from scripts.agent_document_audit import verify_inputs
        verify_inputs(design, executor=executor, replay_cache=replay_cache)
    return verify(design, executor=executor)


def publish(design, path, *, expected_existing_sha256=None, bond_review=None):
    """Verify the serialized artifact before creating/replacing the named file."""
    path = Path(path)
    # A valid portable process can still be unsavable in its destination when
    # authored against a separate revision store. Never publish over an existing
    # workspace branch without reconciling it through the revision store first.
    from backend.core.project_revisions import ProjectRevisionStore, STORE_DIR
    workspace = next((parent for parent in path.resolve().parents
                      if (parent / STORE_DIR).is_dir()), None)
    if workspace is not None:
        revisions = ProjectRevisionStore(workspace)
        for branch in design.loadouts:
            head = revisions.branch_head(design.id, branch.id)
            if head is not None and head != branch.head_revision_id:
                raise ProcessRequired(
                    f'AGENT_PROCESS_REQUIRED: destination branch {branch.name!r} differs from '
                    'the publication revision; reconcile workspace revisions before publishing')
    raw = design.model_dump_json()
    result = audit(Design.model_validate_json(raw), bond_review=bond_review)
    if path.exists():
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if expected_existing_sha256 is None or actual != expected_existing_sha256:
            raise ProcessRequired('Existing destination changed or replacement was not explicitly bound')
    elif expected_existing_sha256 is not None:
        raise ProcessRequired('Expected replacement target is missing')
    # Verification completes before any file is created. Exclusive staging and
    # replacement preserve an existing file if writing fails.
    temporary = path.with_name(path.name + '.agent-writing')
    owns_staging = False
    try:
        with temporary.open('x') as stream:
            owns_staging = True
            stream.write(raw)
        if expected_existing_sha256 is None:
            os.link(temporary, path)  # refuse if a destination appeared during staging
        else:
            if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != expected_existing_sha256:
                raise ProcessRequired('Replacement destination changed during staging')
            temporary.replace(path)
    finally:
        if owns_staging:
            temporary.unlink(missing_ok=True)
    return {**result, 'path':str(path), 'sha256':hashlib.sha256(raw.encode()).hexdigest()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--bond-review', type=Path, help='Exact-design documented review receipt')
    args = parser.parse_args()
    print(json.dumps(audit(Design.model_validate_json(args.file.read_text()),
                           bond_review=args.bond_review), indent=2))
