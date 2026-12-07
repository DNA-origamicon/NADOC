"""Admission only: reserve future worker peaks; never terminate active fits."""
from pathlib import Path

GIB = 1024**3


def reservation(spec):
    # Includes worker + background child + serialization. Admission estimates,
    # not per-process limits; the scope backstop leaves an additional 2 GiB.
    return {6: .75, 12: 1.0, 24: 1.5}[spec['size']] * GIB


def admit(available, current, reserved, candidate, pressure, budget=22*GIB, reserve=4*GIB):
    future = max(current, reserved) + candidate
    return (pressure < 1.0 and future <= budget
            and available - max(0, reserved-current) - candidate >= reserve)


def snapshot():
    info = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
    relative = next(line[3:] for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
    scope = Path('/sys/fs/cgroup') / relative.lstrip('/')
    pressure = dict(item.split('=') for item in (scope/'memory.pressure').read_text().splitlines()[1].split()[1:])
    host_pressure = dict(item.split('=') for item in Path('/proc/pressure/memory').read_text().splitlines()[1].split()[1:])
    return dict(available=int(info['MemAvailable'].split()[0])*1024,
                current=int((scope/'memory.current').read_text()),
                pressure=max(float(pressure['avg10']), float(host_pressure['avg10'])))
