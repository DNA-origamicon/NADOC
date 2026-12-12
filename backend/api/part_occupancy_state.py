"""Disposable occupancy evidence at the native replacement boundary.

The state lock owns preparation, validation and successful adoption. Complete
candidate projections currently establish writes; no caller-supplied scope can
omit a strand. Unknown/in-place edits invalidate evidence at the revision boundary.
"""
from dataclasses import dataclass
import logging

from backend.core.incremental_occupancy import OccupancyIndex


@dataclass
class Evidence:
    source: object
    revision: int
    index: OccupancyIndex


@dataclass
class Prepared:
    evidence: Evidence
    candidate: object
    change: object | None
    conflicts: tuple

    def adopt(self, session):
        if session.design is not self.candidate or session.revision != self.evidence.revision + 1:
            return
        try:
            if self.change is not None:
                self.evidence.index.commit(self.change)
            session.occupancy_evidence = Evidence(self.candidate, session.revision, self.evidence.index)
        except Exception:
            session.occupancy_evidence = None
            logging.getLogger(__name__).warning('Occupancy evidence unavailable after publication.', exc_info=True)


def prepare(session, candidate):
    existing = session.occupancy_evidence
    if (existing is not None and existing.source is session.design
            and existing.revision == session.revision):
        change = existing.index.prepare_complete(candidate.strands, expected_revision=session.revision)
        return Prepared(existing, candidate, change, existing.index.preview_conflicts(change, limit=5))
    # A cold candidate is checked in full, then retained only on publication.
    index = OccupancyIndex(candidate.strands, revision=session.revision + 1)
    evidence = Evidence(session.design, session.revision, index)
    return Prepared(evidence, candidate, None, index.conflicts(limit=5))
