"""Describe observed native projection reuse without changing placement policy."""


def projection_detail(design):
    from backend.core.corner_seam_projection import prepare_cached_projection

    views = (design, design.model_copy(update={'deformations': [], 'cluster_transforms': []}))
    cached = [prepare_cached_projection(view) for view in views]
    if all(cached):
        return 'Exact cached placements found for both views; reusing geometry without a new fit.'
    return ('No complete cached placement for these inputs. Preparing geometry and searching '
            'individual fits as needed; new angles, phases and cross-sections can take longer.')
