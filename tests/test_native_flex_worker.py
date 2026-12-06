"""Native executable contract and parity with the scientific Python oracle."""

import os
from pathlib import Path
import struct
import subprocess
import ctypes.util
import sys

import numpy as np
import pytest

from backend.core.atomistic_to_nadoc import reassemble_to_posed_reference
from scripts.native_flex_worker import NativeFlexWorker


@pytest.fixture(scope="module")
def executable(tmp_path_factory):
    configured = os.environ.get("NADOC_FLEX_TEST_WORKER")
    if configured:
        return Path(configured)
    if (
        sys.platform != "linux"
        or not Path("/usr/bin/g++").exists()
        or not ctypes.util.find_library("lapack")
    ):
        pytest.skip(
            "Linux C++/LAPACK prototype; set NADOC_FLEX_TEST_WORKER to a compatible build"
        )
    target = tmp_path_factory.mktemp("native-flex") / "worker"
    subprocess.run(
        [
            "/usr/bin/g++",
            "-B/usr/bin",
            "-O3",
            "-std=c++17",
            "native/trajectory_flex/worker.cpp",
            "-Wl,-l:liblapack.so.3",
            "-o",
            str(target),
        ],
        check=True,
        env={**os.environ, "PATH": "/usr/bin:/bin"},
    )
    return target


@pytest.mark.parametrize(
    "case", ["wrapped", "long", "mixed", "no_rigid", "nonperiodic", "empty"]
)
def test_matches_python_pose_and_whole_strand_images(executable, case):
    rng = np.random.default_rng(20261130)
    n = 0 if case == "empty" else 120
    eq = rng.normal(size=(n, 3)) * (12 if case == "long" else 2)
    box = np.array([15.0, 17.0, 19.0]) if case != "nonperiodic" else np.zeros(3)
    labels = np.repeat(np.arange(12), 10)[:n]
    rigid = np.arange(n) % 3 != 0
    snap = np.ones(n, dtype=bool)
    if case == "mixed":
        snap[::4] = False
    if case == "no_rigid":
        rigid[:] = False
    eqc = eq.mean(axis=0) if n else np.zeros(3)
    with NativeFlexWorker(executable) as worker:
        for _ in range(20):
            q, _r = np.linalg.qr(rng.normal(size=(3, 3)))
            p = eq @ q + rng.normal(scale=0.1, size=(n, 3))
            if n:
                p += rng.integers(-2, 3, size=(12, 3))[labels] * box
            expected = reassemble_to_posed_reference(
                p, box, eq, eqc, rigid, snap, labels
            )
            actual = worker.reassemble(p, box, eq, eqc, rigid, snap, labels)
            np.testing.assert_allclose(actual[0], expected[0], rtol=0, atol=1e-10)
            np.testing.assert_allclose(actual[1], expected[1], rtol=0, atol=1e-10)


def test_rejects_bad_input_and_closes_owned_process(executable):
    with NativeFlexWorker(executable) as worker:
        with pytest.raises(ValueError, match="finite"):
            worker.reassemble(
                np.array([[np.nan, 0, 0]]),
                np.ones(3),
                np.zeros((1, 3)),
                np.zeros(3),
                None,
                None,
            )
        with pytest.raises(ValueError, match="shape"):
            worker.reassemble(
                np.zeros((1, 2)), np.ones(3), np.zeros((1, 3)), np.zeros(3), None, None
            )
        process = worker.process
    assert process.poll() == 0


@pytest.mark.parametrize(
    "payload", [b"\x01", struct.pack("<I", 10_000_001), struct.pack("<I", 1)]
)
def test_protocol_rejects_truncated_and_oversized_requests(executable, payload):
    result = subprocess.run(
        [str(executable)], input=payload, capture_output=True, timeout=5
    )
    assert result.returncode == 1
    assert result.stderr
    assert not result.stdout


def test_p1_local_unpaired_images_match_and_preserve_bonds(executable):
    import json
    from backend.core.atomistic_to_nadoc import _unwrap_min_image

    f = json.loads((Path(__file__).parent / 'fixtures/md_p1_local_unpaired_images.json').read_text())
    eq, ids = np.asarray(f['reference']), np.asarray(f['strand_ids'])
    rigid, snap = np.asarray(f['rigid']), np.asarray(f['snap'])
    with NativeFlexWorker(executable) as worker:
        for raw, box in zip(f['raw'], f['boxes']):
            box = np.asarray(box)
            whole = _unwrap_min_image(np.asarray(raw), box, ids)
            args = (whole, box, eq, eq[rigid].mean(axis=0), rigid, snap, ids)
            expected, center = reassemble_to_posed_reference(*args)
            actual, native_center = worker.reassemble(*args)
            np.testing.assert_allclose(actual, expected, atol=1e-10)
            np.testing.assert_allclose(native_center, center, atol=1e-10)
            for strand in np.unique(ids):
                np.testing.assert_allclose(np.diff(actual[ids == strand], axis=0),
                                           np.diff(whole[ids == strand], axis=0), atol=1e-10)
