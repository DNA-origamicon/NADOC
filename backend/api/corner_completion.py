"""Native completion policy, separate from strict library candidate qualification."""

from math import isfinite

NATIVE_SCOPE = 'native-structural-v1'
COMPLETE_STATUSES = ('validated', 'complete')


def native_angle_advisory(verdict):
    """Only a finite angle-envelope miss with every structural check clear.

    Call on the original native model, before any candidate repair. The 20°
    library quality target is not an experimentally established MD failure gate.
    Missing checks, nonfinite geometry and actual defects still fail closed.
    """
    strict = verdict.get('strict', {})
    deviation = strict.get('max_bridge_angle_deviation_deg')
    whole = verdict.get('whole', {})
    templates = verdict.get('templates')
    return (
        verdict.get('passed') is False and strict.get('passed') is False
        and strict.get('bridge_angles_pass') is False
        and isinstance(deviation, (int, float)) and isfinite(deviation)
        and deviation > 20 and not strict.get('reason')
        and strict.get('backbone_bonds_pass') is True
        and strict.get('severe_contact_found') is False
        and strict.get('ring_piercing_found') is False
        and whole.get('clashes') == [] and whole.get('piercings') == []
        and isinstance(templates, list) and bool(templates)
        and all(t.get('passed') is True and t.get('clashes') == []
                and t.get('piercings') == [] for t in templates)
    )


def native_complete(value):
    """A native completion never certifies or caches an alternate atom model."""
    return value.get('status') == 'complete' and value.get('validation_scope') == NATIVE_SCOPE
