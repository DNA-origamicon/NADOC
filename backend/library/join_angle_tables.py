"""Immutable angle-specific construction tables for Join algorithm 5."""
from collections import defaultdict
from functools import lru_cache
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent / 'corner_tables/join-offsets-v2'


@lru_cache(maxsize=1)
def manifest():
    raw = (ROOT / 'manifest.json').read_bytes()
    value = json.loads(raw)
    if value['version'] != 2:
        raise ValueError('Unsupported Join angle construction table.')
    return value, hashlib.sha256(raw).hexdigest()


def angle_key(angle):
    key = str(round(angle))
    if abs(angle - round(angle)) > 1e-6 or key not in manifest()[0]['shards']:
        raise ValueError('Canonical Join constructions currently cover 60°, 75°, 90°, 105° and 120° turns.')
    return key


@lru_cache(maxsize=5)
def table(angle):
    key = angle_key(angle)
    spec = manifest()[0]['shards'][key]
    raw = (ROOT / spec['file']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != spec['sha256']:
        raise ValueError('Join angle construction table is missing or changed.')
    groups = defaultdict(list)
    for row in json.loads(gzip.decompress(raw)):
        groups[tuple(row['offsets']), tuple(row['insert_counts']), tuple(map(tuple, row['anchor_keys']))].append(row)
    result = []
    for (offsets, counts, keys), rows in groups.items():
        xyz = np.array([r['anchor'] for r in rows])
        xyz -= xyz.mean(axis=1, keepdims=True)
        xyz.flags.writeable = False
        result.append((offsets, counts, keys, rows, xyz))
    return tuple(result)
