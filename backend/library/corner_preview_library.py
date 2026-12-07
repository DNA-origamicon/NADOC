"""Exact compact-library placement, restricted to disposable preview workers."""
from collections import defaultdict
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import numpy as np

from experiments.corner_endpoint_templates import EndpointCloud
from experiments.corner_lookup import tuples
from experiments.corner_lookup_fast import FastLookup

ROOT = Path(__file__).resolve().parents[2]


def library_root():
    configured = os.environ.get('NADOC_CORNER_PREVIEW_LIBRARY')
    if configured:
        return Path(configured)
    packaged = Path(__file__).parent / 'corner_tables/representatives-v1'
    return packaged if packaged.is_dir() else ROOT / '.development-artifacts/corner-preview-library-v1'


class PreviewLookup(FastLookup):
    allow_misses = True

    def __init__(self, design, angle, root=None):
        self.groups = defaultdict(list); self.identities = defaultdict(list)
        self.entries = []; self.events = []; self.misses = []
        self.provider_status = 'unavailable'
        root = Path(root) if root is not None else library_root()
        if not (root / 'manifest.json').is_file():
            return
        manifest = json.loads((root / 'manifest.json').read_text())
        if manifest.get('version') != 1:
            raise ValueError('Unsupported Corner preview library')
        family = 'hc' if design.lattice_type.value == 'HONEYCOMB' else 'square'
        angles = corner_angles(design)
        if angle is not None:
            angles.add(float(angle))
        self.provider_status = 'angle-miss'
        seen = set()
        for value in sorted(angles):
            name = f'{family}-a{value:g}'
            spec = manifest['shards'].get(name)
            if spec is None:
                continue
            self._load_shard(root, name, spec, seen)
            self.provider_status = 'loaded'

    def _load_shard(self, root, name, spec, seen):
        blobs = {}
        for filename in (name + '.json.gz', name + '.npz'):
            raw = (root / filename).read_bytes()
            if hashlib.sha256(raw).hexdigest() != spec[filename]:
                raise ValueError(f'Corner preview library changed: {filename}')
            blobs[filename] = raw
        meta = json.loads(gzip.decompress(blobs[name + '.json.gz']))
        layouts = [tuples(v) for v in meta['layouts']]
        with np.load(io.BytesIO(blobs[name + '.npz']), allow_pickle=False) as arrays:
            for cls in meta['classes']:
                anchor_keys, fit_keys = layouts[cls['layout']]
                anchor = EndpointCloud(anchor_keys, arrays[cls['anchor']])
                for v in cls['variants']:
                    if v['id'] in seen:
                        continue
                    seen.add(v['id'])
                    self.add(dict(id=v['id'], anchor=anchor, fit_keys=fit_keys,
                                  xyz=arrays[v['array']], source={'class': cls['id']}))



def endpoint_sites(design):
    from backend.core.corner_seam_placement import corner_insert_links
    return {(getattr(link, end + '_helix_id'), getattr(link, end + '_bp'),
             getattr(link, end + '_direction'))
            for link in corner_insert_links(design) for end in ('three_prime', 'five_prime')}


def corner_angles(design):
    """Load shards for all recorded corners, including children and later edits."""
    if not getattr(design, 'feature_log', None):
        return set()
    from backend.core.part_history_proof import command_rows
    limit = sum(1 + len(getattr(entry, 'children', [])) for entry in design.feature_log)
    angles = set()
    for _, kind, params in command_rows(design, limit):
        if kind == 'corner' and 'angle_deg' in params:
            angles.add(float(params['angle_deg']))
        elif (kind == 'cluster-join' and params.get('method') in ('end_to_side', 'corner_t')
              and 'fixed_cluster_id' in params):
            # These face-aligned joins author opposed right-angle Corner seams.
            angles.add(90.)
    return angles
