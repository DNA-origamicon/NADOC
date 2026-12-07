"""Reopen every canonical shard and verify coverage, layout and numeric payloads."""
import gzip
import json
from pathlib import Path
import numpy as np
from experiments.corner_1hb_inputs import conditions
from experiments.corner_per_helix_package import sha

root=Path('.development-artifacts/corner-1hb-complete-library-v1')
manifest=json.loads((root/'manifest.json').read_text());seen=set();shards=0
for name,files in manifest['shards'].items():
    for file,digest in files.items():assert sha(root/file)==digest
    with gzip.open(root/(name+'.json.gz'),'rt') as f:meta=json.load(f)
    with np.load(root/(name+'.npz'),allow_pickle=False) as arrays:
        used=set()
        for cls in meta['classes']:
            layout=meta['layouts'][cls['layout']];anchor=arrays[cls['anchor']];used.add(cls['anchor'])
            assert anchor.shape==(len(layout[0]),3) and np.isfinite(anchor).all()
            for variant in cls['variants']:
                assert variant['id'] not in seen;seen.add(variant['id']);fit=arrays[variant['array']];used.add(variant['array'])
                assert fit.shape==(len(layout[1]),3) and np.isfinite(fit).all()
        assert used==set(arrays.files)
    shards+=1
assert seen=={c.name for c in conditions()}
receipt=dict(verified=True,conditions=len(seen),shards=shards,manifest_sha256=sha(root/'manifest.json'),checks=['shard hashes','unique exhaustive condition keys','atom layout shapes','finite coordinates','no unreferenced coordinate arrays'])
(root/'verification.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt))
