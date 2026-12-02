"""Focused display-only surface packing and native transfer microbenchmark.

Each mode should run in a fresh process under just validate-safe; reports wall
time and peak RSS. Geometry is a synthetic graphics fixture, never a document.
"""
import argparse
import base64
import json
from pathlib import Path
import resource
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('surface-before','surface-after','transfer-before','transfer-after'))
    args=parser.parse_args()
    n=200_000
    if args.mode.startswith('surface'):
        from backend.core import oxdna_health as health, surface
        mesh=surface.SurfaceMesh(np.random.default_rng(42).normal(size=(n,3)).astype(np.float32),
            np.arange(n*6,dtype=np.int32).reshape(-1,3)%n,['s']*n,['h:0:FORWARD']*n)
        design=SimpleNamespace(strands=[SimpleNamespace(id='s',is_scaffold=False,color='#abcdef')])
        with patch.object(health,'build_display_model',return_value=SimpleNamespace(atoms=[])),patch.object(surface,'figure_surface_from_atoms',return_value=mesh):
            start=time.perf_counter()
            payload=health.frame_surface_json(design,{},detail='chimerax',array_payload=args.mode.endswith('after'))
            wire=health.pack_surface_bin(payload)
            elapsed=time.perf_counter()-start
    else:
        from backend.rendering.optix_buffers import read_request,write_request
        raw=np.random.default_rng(42).normal(size=n*60).astype('<f4').tobytes()
        with tempfile.TemporaryDirectory(prefix='nadoc-video-transfer-') as temp:
            source=Path(temp)/'frame.json'
            start=time.perf_counter()
            if args.mode.endswith('before'):
                source.write_text(json.dumps({'meshes':[{'position':base64.b64encode(raw).decode()}]}))
                wire=base64.b64decode(json.loads(source.read_text())['meshes'][0]['position'])
            else:
                write_request({'meshes':[{'position':raw}]},source,source.with_suffix('.buffers'))
                wire=read_request(source,True)['meshes'][0]['position']
            elapsed=time.perf_counter()-start
            assert wire==raw
    import hashlib
    print(json.dumps({'mode':args.mode,'seconds':elapsed,'peak_rss_mib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
                      'bytes':len(wire),'sha256':hashlib.sha256(wire).hexdigest()}))


if __name__=='__main__':main()
