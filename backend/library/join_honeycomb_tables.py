"""Immutable honeycomb construction seeds for native Join algorithm 6."""
from collections import defaultdict
from functools import lru_cache
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent / 'corner_tables/join-honeycomb-v1'


@lru_cache(maxsize=1)
def manifest():
    raw = (ROOT / 'manifest.json').read_bytes()
    value = json.loads(raw)
    if value.get('family') != 'hc' or value['version'] != 1:
        raise ValueError('Unsupported honeycomb Join construction table.')
    return value, hashlib.sha256(raw).hexdigest()


@lru_cache(maxsize=5)
def table(angle):
    from backend.library.join_angle_tables import angle_key
    spec = manifest()[0]['shards'][angle_key(angle)]
    raw = (ROOT / spec['file']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != spec['sha256']:
        raise ValueError('Honeycomb Join construction table is missing or changed.')
    groups = defaultdict(list)
    for row in json.loads(gzip.decompress(raw)):
        if row['condition']['family'] != 'hc':
            raise ValueError('A honeycomb Join seed has the wrong lattice family.')
        groups[tuple(row['offsets']), tuple(row['insert_counts']), tuple(map(tuple, row['anchor_keys']))].append(row)
    result = []
    for (offsets, counts, keys), rows in groups.items():
        xyz = np.array([r['anchor'] for r in rows])
        xyz -= xyz.mean(axis=1, keepdims=True)
        xyz.flags.writeable = False
        result.append((offsets, counts, keys, rows, xyz))
    return tuple(result)
