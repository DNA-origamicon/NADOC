"""Bounded native construction search; no molecular-coordinate overrides."""
from backend.core.join_oblique import candidate_key


def geometry_score(checks):
    return (checks['max_seam_bond_nm'] > .2, checks['join_clashes'],
            checks['ring_piercings'], checks['max_seam_bond_nm'])


class CornerCandidateSearch:
    def __init__(self, body, limit=64):
        self.body, self.limit = body, limit
        self.choices = dict(body.corner_candidate_indices)
        self.counts = dict(body.seam_insert_counts)
        self.offsets = (0, -1, 1, -2, 2, -3, 3, -4, 4)
        self.offset_index, self.running = 0, True
        self.attempts, self.stop_reason = [], None
        self.phase = 'canonical'
        self.best = None
        self._corner_resume = None

    def __iter__(self):
        while self.running and len(self.attempts) < self.limit:
            yield self.body.model_copy(update=dict(corner_candidate_indices=dict(self.choices),
                seam_insert_counts=dict(self.counts), short_connection_offset_bp=self.offsets[self.offset_index]))
        if self.running:
            self.stop_reason = 'bounded-search-limit'

    def _attempt(self, **details):
        return dict(phase=self.phase, corner_candidate_indices=dict(self.choices),
                    seam_insert_counts=dict(self.counts),
                    short_connection_offset_bp=self.offsets[self.offset_index], **details)

    def _increase_counts(self, report, checks, *, stop=True):
        conflicts = set(checks.get('conflict_link_ids', ()))
        changed = False
        for bridge in report['bridges']:
            key = bridge.get('insert_count_key')
            if bridge['id'] in conflicts and key and bridge['extra_bases'] < self.body.max_bridge_nt:
                self.counts[key] = bridge['extra_bases'] + 1
                changed = True
        if not changed and stop:
            self.running, self.stop_reason = False, 'native-seam-count-search-exhausted'
        return changed

    @staticmethod
    def _only_corner_conflicts(report, checks):
        """Unattributed faults must retain the broader construction search."""
        conflicts = set(checks.get('conflict_link_ids', ()))
        corners = {b['id'] for b in report['bridges'] if b['role'] == 'corner'}
        return bool(conflicts) and conflicts <= corners and not checks.get('conflict_helix_ids')

    def _try_corner_counts(self, report, checks):
        # Canonical cuts/counts are the seed. Once those cut alternatives are
        # exhausted, vary only the failing directed seams before moving short
        # connections that have already passed. This is a reversible branch:
        # count exhaustion, a new non-corner fault, or construction rejection
        # restores the original canonical state and resumes its station search.
        if not self._only_corner_conflicts(report, checks):
            return False
        resume = dict(self.choices), self.offset_index, dict(self.counts)
        if not self._increase_counts(report, checks, stop=False):
            return False
        self._corner_resume = resume
        self.phase = 'corner-seam-counts'
        return True

    def _resume_canonical(self):
        self.choices, self.offset_index, self.counts = self._corner_resume
        self._corner_resume = None
        self.phase = 'canonical'
        self.offset_index += 1

    def _begin_counts(self):
        if self.best is None:
            self.running, self.stop_reason = False, 'construction-rejected'
            return
        _, choices, offset, counts, report, checks = self.best
        self.choices, self.offset_index, self.counts = dict(choices), offset, dict(counts)
        self.phase = 'native-seam-counts'
        self._increase_counts(report, checks)

    def observe(self, report, checks):
        self.attempts.append(self._attempt(geometry=dict(checks)))
        score = geometry_score(checks)
        # A failed speculative branch must not displace the original fallback
        # seed with a seam already at its length bound. The API separately
        # retains the best evaluated geometry for diagnostic reporting.
        if self.phase != 'corner-seam-counts' and (self.best is None or score < self.best[0]):
            self.best = score, dict(self.choices), self.offset_index, dict(self.counts), report, checks
        if not checks['join_clashes'] and not checks['ring_piercings'] and checks['max_seam_bond_nm'] <= .2:
            self.running, self.stop_reason = False, 'validated'
            return
        if self.phase == 'native-seam-counts':
            self._increase_counts(report, checks)
            return
        if self.phase == 'corner-seam-counts':
            if not (self._only_corner_conflicts(report, checks)
                    and self._increase_counts(report, checks, stop=False)):
                self._resume_canonical()
            return
        conflict_ids = set(checks.get('conflict_link_ids', ()))
        conflict_helices = set(checks.get('conflict_helix_ids', ()))
        bridges = {b['id']: b for b in report['bridges']}
        pairs = {frozenset((b['from']['helix_id'], b['to']['helix_id'])) for i, b in bridges.items()
                 if i in conflict_ids and b['role'] == 'corner'}
        changed = False
        for cut in report['cuts']:
            receipt = cut['canonical_offsets']
            h, s = cut['host_helix_id'], cut['shaft_helix_id']
            if frozenset((h, s)) not in pairs and not {h, s} & conflict_helices:
                continue
            key = receipt.get('candidate_key', candidate_key(dict(host=h, stem=s, side=cut['side'])))
            index = receipt['candidate_index'] + 1
            if index < receipt['candidate_count']:
                self.choices[key] = index
                changed = True
        if changed:
            return
        has_short = any(b['role'] == 'short' for b in bridges.values())
        if has_short and self.offset_index + 1 < len(self.offsets):
            if self._try_corner_counts(report, checks):
                return
            self.offset_index += 1
            return
        self._begin_counts()

    def reject(self, error):
        self.attempts.append(self._attempt(construction_error=str(error)))
        if self.phase == 'corner-seam-counts':
            self._resume_canonical()
        elif self.phase == 'canonical' and str(error).startswith('No short polarity-compatible inner-layer connection') and self.offset_index + 1 < len(self.offsets):
            self.offset_index += 1
        elif self.phase == 'canonical' and self.best is not None:
            self._begin_counts()
        else:
            self.running, self.stop_reason = False, 'construction-rejected'

    def report(self):
        return dict(attempts=self.attempts, stop_reason=self.stop_reason, limit=self.limit,
                    phase=self.phase, proves_geometric_impossibility=False)
