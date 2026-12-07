"""Same angle experiment with buffered JSON and coordinate-keyed detector reuse."""
from collections import OrderedDict
from copy import deepcopy
import gzip
import json
from pathlib import Path
import sys
from unittest.mock import patch

from backend.core.corner_seam_clashes import find_clashes
from backend.core.ring_piercing import model_piercings
from scripts import benchmark_corner_warm_start as benchmark
from scripts import study_corner_angle_library as study

CACHE=OrderedDict()


def fingerprint(model):
    return benchmark.digest(benchmark.coordinates(model).tobytes())+benchmark.digest(str(model.bonds).encode())


def cached_screen(model):
    if len(model.atoms)<5000:
        return benchmark_screen(model)
    key=fingerprint(model)
    if key not in CACHE:
        CACHE[key]=benchmark_screen(model)
        while len(CACHE)>4:
            CACHE.popitem(last=False)
    return deepcopy(CACHE[key])


def cached_piercings(model, *, positions=None, max_report=200, progress=None, cancelled=None):
    if positions is None and progress is None and cancelled is None and len(model.atoms)>=5000:
        key=fingerprint(model)
        if key in CACHE:
            return deepcopy(CACHE[key]['piercings'][:max_report])
    return model_piercings(model,positions=positions,max_report=max_report,progress=progress,cancelled=cancelled)


def buffered_dump(obj, stream, **kwargs):
    stream.write(json.dumps(obj,**kwargs))


benchmark_screen=benchmark.screen

if __name__=='__main__':
    root=Path('.development-artifacts/corner-angle-library-20261130')
    if '--root' in sys.argv:
        root=Path(sys.argv[sys.argv.index('--root')+1])
    receipt=root/'validation-reuse.json';source=Path(__file__)
    if receipt.exists():
        assert json.loads(receipt.read_text())['script_sha256']==benchmark.digest(source.read_bytes())
    else:
        benchmark.write(receipt,dict(label=benchmark.LABEL,script_sha256=benchmark.digest(source.read_bytes()),
            algorithm='Identical serialized JSON text buffered into a single write. Exact native-order clash accelerator. Reuse full detector results only when SHA256 of all coordinates and ordered bonds matches; deep-copy results, preserve caps; bounded four-model cache. No optimizer or geometry changes.',
            interruption='Two earlier runs interrupted; complete rows retained; incomplete atom metadata quarantines the associated report for regeneration. Original archives retained. Independent replay covers all variants.'))
        (root/source.name).write_bytes(source.read_bytes())
    # Interrupted evidence is never treated as a completed row.
    if '--replay' not in sys.argv:
        for report in root.glob('*-report.json'):
            name=report.name[:-12]
            try:
                json.loads(report.read_text())
                for size in ('small','large'):
                    with gzip.open(root/f'{name}-{size}-atoms.json.gz','rt') as stream:
                        json.load(stream)
                import numpy as np
                with np.load(root/f'{name}-coordinates.npz') as arrays:
                    assert {'small','large'}<=set(arrays.files)
            except (OSError,EOFError,json.JSONDecodeError):
                report.rename(report.with_suffix('.interrupted.json'))
    with patch('json.dump',buffered_dump), patch('backend.core.atomistic_validation._find_clashes',find_clashes), \
         patch.object(study,'screen',cached_screen), patch.object(benchmark,'screen',cached_screen), \
         patch('backend.core.ring_piercing.model_piercings',cached_piercings):
        study.main()
