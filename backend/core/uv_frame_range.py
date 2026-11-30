"""UV selections index free-production frames, one-based with inclusive end."""
from backend.core.md_flex_range import flex_frame_indices


def selected_frames(total, selection=None):
    if selection is None:
        return range(total)
    return flex_frame_indices(total, dict(start=selection.get('start') if selection.get('start') is not None else 1,
        end=selection.get('end') if selection.get('end') is not None else total,
        interval=selection.get('interval', 1)))


def canonical_range(total, selection=None):
    indices = selected_frames(total, selection)
    if indices == range(total):
        return None  # preserve existing whole-production result-cache identities
    return dict(start=indices.start + 1, end=indices.stop, interval=indices.step)
