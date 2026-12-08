"""Presentation fields excluded from simulation comparisons (explicit model paths)."""


def strip_presentation(payload):
    for field, keys in {
        'helices': ('label',),
        'strands': ('color', 'name', 'notes'),
        'extensions': ('label',),
        'overhangs': ('label',),
    }.items():
        for item in payload.get(field, []):
            for key in keys:
                item.pop(key, None)
    for overhang in payload.get('overhangs', []):
        for domain in overhang.get('sub_domains', []):
            for key in ('name', 'color', 'notes'):
                domain.pop(key, None)
    return payload


def presentation_command(kind, params):
    """Only commands whose inputs cannot change the simulated molecule."""
    params = {key: value for key, value in params.items() if key != "_proof_version"}
    if kind == 'strands-color-bulk':
        return set(params) <= {'strand_ids', 'color'}
    if kind == 'helix-label':
        return set(params) <= {'helix_id', 'label'}
    if kind == 'strand-patch':
        return set(params) <= {'strand_id', 'color', 'name', 'notes'}
    return False
