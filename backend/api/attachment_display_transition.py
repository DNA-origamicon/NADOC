"""Stage native local geometry before publication; cache only after commit.

An exact source display-cache miss retains ordinary full generation. These
private projections never authorize a command or change its feature history.
The current bridge still merges/encodes a complete packet; incremental browser
ownership and transport will remove that O(model) cost in a subsequent stage.
"""
from dataclasses import dataclass
import logging

from backend.api.display_result_cache import DisplayResult
from backend.core.attachment_geometry_dependencies import attachment_geometry_change

_LOG = logging.getLogger(__name__)


@dataclass
class PreparedDisplay:
    cache: DisplayResult
    payload: dict
    changed_helices: int
    generated_records: int
    delta: dict | None = None

    def publish(self):
        try:
            self.cache.save(self.payload)
        except Exception:
            self.cache.status = 'unavailable'
            _LOG.warning('Attachment display cache unavailable after commit; using full native geometry.', exc_info=True)


def _replace_buckets(before, patch, scope):
    return {**{key: value for key, value in before.items() if key not in scope}, **patch}


def _replace_axes(before, patch, scope):
    return [a for a in before if a['helix_id'] not in scope] + patch


def _straight_from_compact(compact):
    fields = ('bp', 'bb', 'bs', 'bn', 'at', 'sp', 'sq', 'pv', 'sid', 'extid', 'ismod', 'mod')
    return {hid: {direction: {field: bucket.get(field) or
                ([False if field == 'ismod' else None] * len(bucket['bp'])) for field in fields}
                  for direction, bucket in directions.items()} for hid, directions in compact.items()}


def prepare(source, candidate):
    """Called on decoded native candidates, outside the shared publication lock."""
    from backend.api.crud import _has_effective_display_pose
    from backend.core.design_geometry import (
        _geometry_for_helices, _compact_geometry_from_nucleotides,
        _positions_by_helix, deformed_helix_axes, _apply_ovhg_rotations_to_axes,
    )
    change = attachment_geometry_change(source, candidate)
    if change is None or not change.helices:
        return None
    target = DisplayResult(candidate, route='embedded', compact=True, straight=None, measured=True)
    if target.key is None:
        return None
    baseline = None
    for compact in (True, False):
        base_cache = DisplayResult(source, route='embedded', compact=compact, straight=None, measured=True)
        baseline = base_cache.load()
        if baseline is not None:
            break
    if baseline is None:
        return None
    base_compact = baseline.get('nucleotides_compact')
    if base_compact is None:
        base_compact = _compact_geometry_from_nucleotides(baseline['nucleotides'])
    need_straight = _has_effective_display_pose(candidate)
    if need_straight and _has_effective_display_pose(source) and 'straight_positions_by_helix' not in baseline:
        return None
    scope = change.helices
    records = _geometry_for_helices(candidate, scope)
    axes = deformed_helix_axes(candidate, helix_ids=scope)
    _apply_ovhg_rotations_to_axes(candidate, axes, records)
    payload = {'nucleotides_compact': _replace_buckets(base_compact, _compact_geometry_from_nucleotides(records), scope),
               'helix_axes': _replace_axes(baseline['helix_axes'], axes, scope)}
    count = len(records)
    if need_straight:
        straight = candidate.model_copy(update={'deformations': [], 'cluster_transforms': []})
        records = _geometry_for_helices(straight, scope)
        axes = deformed_helix_axes(straight, helix_ids=scope)
        _apply_ovhg_rotations_to_axes(straight, axes, records)
        payload.update(straight_positions_by_helix=_replace_buckets(
            baseline.get('straight_positions_by_helix') or _straight_from_compact(base_compact),
            _positions_by_helix(records), scope),
            straight_helix_axes=_replace_axes(baseline.get('straight_helix_axes', baseline['helix_axes']), axes, scope))
        count += len(records)
    delta = {'geometry_key': target.key, 'geometry_delta': {
        'version': 1, 'base_key': base_cache.key, 'target_key': target.key,
        'changed_helix_ids': sorted(scope), 'has_straight': need_straight},
        'nucleotides_compact': {key: value for key, value in payload['nucleotides_compact'].items() if key in scope},
        'helix_axes': [axis for axis in payload['helix_axes'] if axis['helix_id'] in scope]}
    if need_straight:
        delta.update(straight_positions_by_helix={key: value for key, value in payload['straight_positions_by_helix'].items() if key in scope},
                     straight_helix_axes=[axis for axis in payload['straight_helix_axes'] if axis['helix_id'] in scope])
    return PreparedDisplay(target, payload, len(scope), count, delta)


def adopt_transition(candidate, revision, prepared):
    """Only the still-live committed owner may expose this derived patch."""
    from backend.api import state
    from backend.api.doc_context import get_current_doc
    with state._lock:
        session = state._sessions.get(get_current_doc())
        if session is not None and session.design is candidate and session.revision == revision and prepared.delta:
            session.display_transition = (candidate, revision, prepared.delta)


def transition_for(design, base_key):
    from backend.api import state
    from backend.api.doc_context import get_current_doc
    with state._lock:
        session = state._sessions.get(get_current_doc())
        if session is None:
            return None
        transition = session.display_transition
        if (transition and session.design is design and transition[0] is design
                and transition[1] == session.revision
                and transition[2]['geometry_delta']['base_key'] == base_key):
            return transition[2]
    return None


def try_prepare(source, candidate):
    # Optional derived cache preparation cannot reject an otherwise valid edit.
    try:
        return prepare(source, candidate)
    except Exception:
        _LOG.warning('Attachment display preparation unavailable; using full native geometry.', exc_info=True)
        return None
