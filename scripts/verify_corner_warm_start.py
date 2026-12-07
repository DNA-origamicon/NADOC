"""Independent fresh-process replay of recorded Corner warm-start evidence."""
import argparse
import json
from pathlib import Path

import numpy as np

from backend.api.part_proof_commands import execute, dependencies
from backend.core.atomistic import build_atomistic_model
from backend.core.models import Design
from backend.core.part_history_contract import assess_part_history
from scripts.benchmark_corner_warm_start import LABEL, build, clear, compare, coordinates, digest, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    root = args.root
    manifest = json.loads((root / 'manifest.json').read_text())
    for path, sha in manifest['code_sha256'].items():
        assert digest(Path(path).read_bytes()) == sha, path
    designs = {}
    for name, sha in manifest['input_sha256'].items():
        assert digest((root / name).read_bytes()) == sha
        design = Design.model_validate(json.loads((root / name).read_text())['design'])
        proof = assess_part_history(design, execute=execute, dependencies=dependencies)
        assert proof['status'] == 'verified', proof
        designs[int(name[6:8])] = design
    _, donor, _ = build(designs[84])
    checks = []
    for station in (85,86,87):
        current, _, _ = build(designs[station])
        candidate, _, _ = build(designs[station], donor.saved)
        clear()
        assert build_atomistic_model(designs[station]) == current
        for side, model in [('current', current), ('candidate', candidate)]:
            np.testing.assert_array_equal(coordinates(model), np.load(root / f'{station}-{side}.npz')['xyz'])
        regenerated = compare(designs[station], current, candidate)
        saved = json.loads((root / f'report-{station}.json').read_text())
        assert json.loads(json.dumps(regenerated)) == {k: saved[k] for k in regenerated}
        checks.append(dict(station=station, coordinates_exact=True, diagnostics_exact=True,
                           native_current_exact=True, history_replay='verified'))
        print(json.dumps(checks[-1]), flush=True)
    write(root / 'replay.json', dict(label=LABEL, checks=checks, tolerance_nm=0,
        verifier_sha256=digest(Path(__file__).read_bytes())))
    (root / 'verify_corner_warm_start.py').write_bytes(Path(__file__).read_bytes())


if __name__ == '__main__':
    main()
