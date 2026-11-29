"""Compare the production CUDA kernel with an independent constraint solve."""

import argparse
import json
import subprocess
import numpy as np
from scipy.spatial.transform import Rotation


def validate(binary):
    points = np.array([[2.0, 0, 0], [-1, 2, 0.2], [-2, -1, 0.6], [1, -2, -0.3]])
    results = []
    for angle in (0, 65, 170):
        for load in (-5.0, 0.0, 5.0):
            for wrapped in (False, True):
                r = Rotation.from_euler("y", angle, degrees=True).apply(points) * [
                    1,
                    1.5,
                    0.8,
                ]
                axis = np.array([1.0, 2, 3])
                axis /= np.linalg.norm(axis)
                # Independent 6 x 3N constrained least-squares oracle.
                matrix = np.zeros((6, 3 * len(r)))
                for i, (x, y, z) in enumerate(r):
                    matrix[:3, 3 * i : 3 * i + 3] = np.eye(3)
                    matrix[3:, 3 * i : 3 * i + 3] = [[0, -z, y], [z, 0, -x], [-y, x, 0]]
                expected = np.linalg.lstsq(
                    matrix, np.r_[np.zeros(3), load * axis], rcond=None
                )[0].reshape(-1, 3)
                positions = (r + [29, 15, 29]) % 30 if wrapped else r
                data = (
                    f"{len(r)} {load} "
                    + " ".join(map(str, axis))
                    + " 30\n"
                    + "\n".join(" ".join(map(str, p)) for p in positions)
                    + "\n"
                )
                process = subprocess.run(
                    [str(binary)],
                    input=data,
                    text=True,
                    capture_output=True,
                    check=True,
                )
                actual = np.array(
                    [
                        list(map(float, line.split()))
                        for line in process.stdout.splitlines()
                    ]
                )
                error = float(np.max(np.abs(actual - expected)))
                assert error < 3e-6, (angle, load, wrapped, error)
                np.testing.assert_allclose(actual.sum(axis=0), 0, atol=3e-6)
                np.testing.assert_allclose(
                    np.cross(r, actual).sum(axis=0), axis * load, atol=1e-5
                )
                results.append(
                    dict(angle=angle, load=load, wrapped=wrapped, max_force_error=error)
                )
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("binary")
    a = p.parse_args()
    print(json.dumps(validate(a.binary), indent=2))
