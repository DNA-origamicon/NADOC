"""Explicit, provisional chemistry assignments for effective gold grafts.

The C6 profile is an opt-in simulation approximation, not an atomistic force
field or a fit to Hartl's dimer separations. It uses the existing reciprocal
backbone-to-body harmonic interaction. Generic alkyl designs are not silently
reclassified as six-carbon linkers.
"""

from dataclasses import asdict, dataclass
import math


@dataclass(frozen=True)
class C6Thiol:
    """Reduced terminal C6 thiol represented by a freely pivoting spring.

    Length is measured from the mathematical gold surface to the oxDNA
    backbone site. The unresolved Au-S/alkyl/phosphate geometry is lumped into
    this distance. Defaults are hypotheses; sensitivity is required.
    """

    rest_nm: float = 1.0
    stiffness: float = 3.0  # oxDNA energy / length**2

    def __post_init__(self):
        if not math.isfinite(self.rest_nm) or not 0.6 <= self.rest_nm <= 1.4:
            raise ValueError("C6 effective rest length must be 0.6..1.4 nm")
        if not math.isfinite(self.stiffness) or not 1.0 <= self.stiffness <= 30.0:
            raise ValueError("C6 effective stiffness must be 1..30 oxDNA units")

    def manifest(self):
        return {
            "model": "c6_thiol_harmonic_v1",
            "chemistry": "reduced terminal C6 thiol",
            "potential": "0.5*k*(distance(backbone,body_fixed_site)-rest_length)^2",
            **asdict(self),
            "parameter_basis": "provisional geometric/compliance assumptions; not fitted",
            "parameters_qualified": False,
            "chemical_identity_source": "https://doi.org/10.1021/acs.nanolett.8b00412.s001",
            "limitations": [
                "No alkyl torsions, adsorption, finite contour limit or Au-S exchange",
                "No claim that stiffness is an atomic Au-S spring constant",
                "Authored seed spacer is not an equilibrium calibration",
            ],
        }


def resolve_linkers(conjugations, c6_linkers, default_k):
    """Validate every explicit assignment before any export file is modified."""
    profiles = {} if c6_linkers is None else dict(c6_linkers)
    known = {c.id for c in conjugations}
    if set(profiles) - known:
        raise ValueError("C6 assignment references an unknown conjugation")
    result = {}
    for conj in conjugations:
        if conj.id in profiles:
            profile = profiles[conj.id]
            if not isinstance(profile, C6Thiol) or conj.scheme != "alkyl_thiol":
                raise ValueError(
                    "Explicit C6 profile requires an alkyl_thiol conjugation"
                )
            result[conj.id] = (profile.rest_nm, profile.stiffness, profile.manifest())
        elif conj.scheme == "direct_thiol":
            if not 0.3 <= conj.spacer_nm <= 1.5:
                raise ValueError("C3 effective spacer must be 0.3..1.5 nm")
            result[conj.id] = (conj.spacer_nm, float(default_k), None)
        else:
            raise ValueError(
                "Mobile gold supports direct_thiol/C3 or explicitly assigned C6; "
                "generic alkyl and PEG require separate linker calibration"
            )
    return result
