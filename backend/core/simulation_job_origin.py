"""Small, truthful navigation hints for a job's frozen feature history."""


def snapshot_origin(design):
    from backend.core.oxdna_staleness import effective_feature_log_position

    position = effective_feature_log_position(design)
    entry = design.feature_log[position] if position is not None and position >= 0 else None
    return {
        'feature_index': position,
        'feature_id': entry.id if entry else None,
        'feature_label': entry.label if entry else None,
    }


def job_origin_hint(origin, current, job_id, design_name, *, engine='oxdna'):
    if origin is None:
        return None
    loadout = next((item for item in current.loadouts
                    if item.protected and item.simulation_engine == engine
                    and item.simulation_job_id == job_id), None) if current else None
    return {
        **origin,
        'loadout_id': loadout.id if loadout else None,
        'loadout_name': loadout.name if loadout else f'Simulation · {design_name}',
        'loadout_exists': loadout is not None,
        # Presence is navigation evidence, not proof that seeking this entry in a
        # subsequently edited history recreates the job. The frozen loadout does.
        'feature_in_current_history': bool(current and origin['feature_id'] and
            any(entry.id == origin['feature_id'] for entry in current.feature_log)),
    }
