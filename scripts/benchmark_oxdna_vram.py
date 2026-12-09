#!/usr/bin/env python3
"""Serial VRAM calibration using native, independently replayed NADOC fixtures.

No user job is started or altered. Outputs stay in the explicit evidence folder.
Run inside a bounded scope; each engine child has a deadline and file-backed logs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def query(*fields):
    return subprocess.check_output(['nvidia-smi', *fields, '--format=csv,noheader,nounits'], text=True, timeout=10).strip()


def make_fixture(root, rows, cols, bp):
    from backend.api import headless_build as hb, state
    from backend.api.crud import create_design, CreateDesignRequest
    from backend.api.doc_context import _skip_geometry
    from backend.core.models import Design, LatticeType
    from backend.core.design_geometry import _geometry_for_design
    from backend.physics.oxdna_interface import write_topology, write_configuration
    from scripts.agent_structure_guard import publish
    directory = root / f'{rows}x{cols}x{bp}'
    directory.mkdir(exist_ok=True)
    part = directory / 'fixture.nadoc'
    if not part.exists():
        with hb.scratch_session(LatticeType.SQUARE):
            token = _skip_geometry.set(True)
            try:
                create_design(CreateDesignRequest(name=f'VRAM calibration {rows}x{cols}x{bp}', lattice_type=LatticeType.SQUARE))
                hb.extrude_segment([(r,c) for r in range(rows) for c in range(cols)], bp, 0, ligate_adjacent=False)
                hb.full_sequence('custom', custom_sequence='ATGC' * (bp + 10))
                design = state.get_or_404()
                receipt = publish(design, part)
                (directory / 'process-audit.json').write_text(json.dumps(receipt, indent=2))
            finally:
                _skip_geometry.reset(token)
    design = Design.model_validate_json(part.read_text())
    if not (directory / 'conf.dat').exists():
        write_topology(design, directory / 'topology.top')
        write_configuration(design, _geometry_for_design(design), directory / 'conf.dat', oxdna_native_seed=True)
    assert ' N ' not in (directory / 'topology.top').read_text()
    return directory


def run(directory, binary, steps, external, repeat, *, temperature=296, salt=.5):
    from backend.core.oxdna_protocol import OxdnaStageSpec, render_stage_input
    from scripts.benchmark_oxdna_memory import parse_oxdna_log
    suffix = '' if (temperature, salt) == (296, .5) else f'-T{temperature}-salt{salt}'
    run_dir = directory / f'forces-{int(external)}-r{repeat}{suffix}'
    run_dir.mkdir(exist_ok=True)
    report_path = run_dir / 'measurement.json'
    if report_path.exists():
        prior = json.loads(report_path.read_text())
        if (prior['binary_sha256'] != sha(binary) or prior['topology_sha256'] != sha(directory/'topology.top')
                or prior['configuration_sha256'] != sha(directory/'conf.dat')
                or prior.get('steps', 5000) != steps):
            raise ValueError('Existing evidence differs; use a fresh output directory')
        return prior
    spec = OxdnaStageSpec(name='memory_probe', kind='md_relax', sim_type='MD', steps=steps,
        backend='CUDA', temperature=f'{temperature}K', salt_concentration=salt, dt=0.00001,
        thermostat='bussi', seed=424242 + repeat, external_forces=external, absolute_forces=external,
        max_backbone_force=5, max_backbone_force_far=10,
        print_conf_interval_override=steps+1, print_energy_every_override=steps+1)
    pos = (directory / 'conf.dat').read_text().splitlines()[3].split()[:3]
    (run_dir / 'forces.txt').write_text('{\ntype = trap\nparticle = 0\nstiff = 1\nrate = 0\npos0 = ' + ', '.join(pos) + '\ndir = 0, 0, 1\n}\n')
    text = render_stage_input(spec, str(directory / 'topology.top'), str(directory / 'conf.dat'), 'forces.txt')
    text += '\ntrajectory_file = /dev/null\nlastconf_file = /dev/null\nenergy_file = /dev/null\n'
    # Native renderer controls all force/integrator parameters. Outputs discarded only.
    (run_dir / 'input').write_text(text)
    free = int(query('--query-gpu=memory.free').splitlines()[0])
    if free < 4096:
        raise RuntimeError('Less than 4 GiB free VRAM; defer this calibration')
    command = [str(binary), 'input']
    samples = []
    start = time.monotonic()
    with (run_dir / 'engine.log').open('w') as log:
        proc = subprocess.Popen(command, cwd=run_dir, stdout=log, stderr=subprocess.STDOUT)
        try:
            while proc.poll() is None:
                if time.monotonic() - start > 90:
                    raise TimeoutError('Engine probe exceeded 90 seconds')
                for line in query('--query-compute-apps=pid,used_memory').splitlines():
                    fields = [s.strip() for s in line.split(',')]
                    if fields[0] == str(proc.pid):
                        samples.append([time.monotonic() - start, int(fields[1])])
                time.sleep(.025)
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
    log = (run_dir / 'engine.log').read_text()
    result = {**parse_oxdna_log(log), 'returncode': proc.returncode, 'command': command,
        'binary': str(binary), 'binary_sha256': sha(binary), 'external_forces': external,
        'library_sha256': sha(binary.parent.parent/'lib/liboxdna_common.so'),
        'temperature_k': temperature, 'salt_m': salt, 'steps': steps,
        'n_particles': int((directory/'topology.top').read_text().split()[0]),
        'peak_process_mib': max((s[1] for s in samples), default=None), 'samples': samples,
        'seconds': time.monotonic()-start, 'fixture': directory.name,
        'input_sha256': sha(run_dir/'input'), 'topology_sha256': sha(directory/'topology.top'),
        'configuration_sha256': sha(directory/'conf.dat'), 'repeat': repeat}
    report_path.write_text(json.dumps(result, indent=2))
    print(json.dumps({k:v for k,v in result.items() if k != 'samples'}), flush=True)
    if proc.returncode or len(samples) < 2:
        raise RuntimeError(f'Invalid memory measurement: {run_dir}; see engine.log')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--pilot', action='store_true')
    parser.add_argument('--steps', type=int, default=5000)
    args = parser.parse_args()
    from backend.core.oxdna_runner import find_oxdna, oxdna_build_flavor
    binary = Path(find_oxdna()).resolve()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True)
    (root/'hardware.json').write_text(json.dumps({'gpu':query('--query-gpu=name,uuid,driver_version,memory.total'),
        'library_sha256':sha(binary.parent.parent/'lib/liboxdna_common.so'),
        'binary':str(binary), 'flavor':oxdna_build_flavor(str(binary)), 'sha256':sha(binary)}, indent=2))
    shapes = [(2,8,64)] if args.pilot else [(2,8,bp) for bp in (16,32,64,128,256,512)] + [(8,8,128),(2,32,128),(2,16,512)]
    results = []
    for shape in shapes:
        directory = make_fixture(root,*shape)
        for external in (False, True):
            for repeat in range(2):
                results.append(run(directory,binary,args.steps,external,repeat))
        (root/'measurements.json').write_text(json.dumps(results,indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
