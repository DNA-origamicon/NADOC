"""Read a guarded native part and compare numeric seeds; never write molecular state."""
import json
from pathlib import Path
import numpy as np
from backend.core.models import Design
from experiments.square_corner_units import NumericalStudy


def main():
    source = Path('workspace/Shared Designs/Corner Studies/Square 2x8 - Corner 90deg - direction 0 - bp100 - along hinge.nadoc')
    design = Design.model_validate_json(source.read_text())
    baseline = NumericalStudy(design, along_hinge=True)
    original = baseline.run(design)
    templates = {slot: value for (sweep, slot), value in baseline.templates.items() if sweep == 1}
    assert len(templates) == 8
    seeded = NumericalStudy(design, along_hinge=True, frozen_templates=templates)
    checked = seeded.run(design)
    np.testing.assert_array_equal([[a.x,a.y,a.z] for a in original.atoms],
                                  [[a.x,a.y,a.z] for a in checked.atoms])
    output = Path('.development-artifacts/square-corner-units/direction-0-hinge/final-template-numerics.json')
    output.write_text(json.dumps({'rows':seeded.rows, 'production_atoms_identical':True,
        'template':'Block 1 completed second pass, used in both target passes',
        'scope':'Local optimizer vectors only; no assembled candidate coordinates persisted or applied'}, indent=2,allow_nan=False))
    print(output)


if __name__ == '__main__':
    main()
