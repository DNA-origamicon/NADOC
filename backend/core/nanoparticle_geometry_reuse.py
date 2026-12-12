"""Refresh only the certified NP attachment footprint in native fitting records.

The caller owns a complete, exact record list for ``before``. Reuse lasts only
for this invocation; unknown geometry dependencies retain the full native path.
This changes neither authoring state nor the subsequent native collision checks.
"""

from collections import defaultdict

from backend.core.attachment_geometry_dependencies import attachment_geometry_change
from backend.core.design_geometry import _geometry_for_helices, fitting_geometry


def refresh_attachment_geometry(before, after, records):
    """Return the same ordered records as a full native emission of ``after``."""
    scoped = scoped_attachment_geometry(before, after, records)
    return fitting_geometry(after) if scoped is None else scoped[0]


def scoped_attachment_geometry(before, after, records):
    """Return native records and their changed helices from one owned comparison.

    No caller-provided footprint is trusted. The exact before/after pair is
    compared here once, then the result is used only during this refresh.
    Unsupported providers return None so callers retain full native emission.
    """
    change = attachment_geometry_change(before, after)
    if change is None:
        return None
    known = {helix.id for helix in before.helices}
    if any(record.get('helix_id') not in known for record in records):
        return None
    grouped = defaultdict(list)
    for record in records:
        if record['helix_id'] not in change.helices:
            grouped[record['helix_id']].append(record)
    for record in _geometry_for_helices(after, change.helices):
        grouped[record['helix_id']].append(record)
    order = [helix.id for helix in after.helices]
    if set(grouped) - set(order):
        return None
    # Supported native emission walks helices in this exact order. Changed
    # topology may add/remove empty carriers while preserving unaffected rows.
    # Non-helix providers (loops, bridges, extensions) were excluded by change.
    return [record for identity in order for record in grouped[identity]], change.helices
