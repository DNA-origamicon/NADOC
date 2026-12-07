"""Route the three earlier HC samples not present in the later 38-case panel.

Uses the original native feature rows. Embedded final state is read only to
verify the replay fingerprint; it never serves as a captured construction root.
"""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import benchmark_join_honeycomb as base
from scripts import benchmark_join_honeycomb_routing as routing


def fingerprint():
    value = routing.code_state()
    value['files'][str(Path(__file__).relative_to(ROOT))] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    value['sha256'] = hashlib.sha256(json.dumps(value['files'], sort_keys=True).encode()).hexdigest()
    return value


def cases(folder):
    from backend.core.models import Design
    from backend.core.part_history_proof import digest, AUTHORING_FIELDS
    output = []
    for name, depth in (('solve-rect-v1', 1.), ('solve-deep-v1', 1.5), ('solve-world-30-v1', 1.)):
        source = ROOT / '.development-artifacts/join-honeycomb' / (name+'.jsonl')
        rows = [json.loads(line) for line in source.read_text().splitlines()]
        row = next(r for r in rows if r['depth'] == depth)
        last = row['feature_log'][-1]
        snapshot = Design.model_validate_json(gzip.decompress(base64.b64decode(last['post_state_gz_b64'])))
        assert snapshot.recipe_root.kind == 'empty'
        world = row.get('global_rotation', 0)
        caseid = f'initial-a90-d{depth:g}-world{world:g}'
        inputs = folder / 'inputs' / caseid
        inputs.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, inputs / source.name)
        process = dict(applied=dict(recipe_root=snapshot.recipe_root.model_dump(mode='json'),
                                   feature_log=row['feature_log'], feature_log_cursor=-1))
        path = inputs / 'process.json.gz'
        with gzip.open(path, 'wt') as stream:
            json.dump(process, stream)
        output.append(dict(id=caseid, domain='initial-sample', shape='rect', angle=90, bp=48,
            depth=depth, face=row['face'], roll=row['roll_deg'], world_rotation=world, initial_stem_rotation=0,
            process_input=str(path), process_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            expected_authoring_sha256=digest(snapshot.model_dump(mode='json', include=AUTHORING_FIELDS)),
            original_native_log=str(source), original_native_log_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            original_row_index=rows.index(row)))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('.development-artifacts/join-honeycomb-routing-initial'))
    parser.add_argument('--only', nargs='+')
    parser.add_argument('--timeout', type=float, default=300)
    parser.add_argument('--worker', type=Path)
    args = parser.parse_args()
    if args.worker:
        routing.worker(json.loads((args.worker / 'case.json').read_text()), args.worker)
    else:
        base.run(args, cases=cases(args.output.resolve()), worker_script=Path(__file__).resolve(), fingerprint=fingerprint)


if __name__ == '__main__':
    main()
