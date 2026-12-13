"""Numeric 8×8 sequence regression for the production miter, without document edits.

Run under just validate-safe. Defaults to one case. --full runs all 1,920
sequence cases serially. Only the local arm window is checked for contacts.
"""

import argparse
import csv
import sys

import numpy as np

from backend.core.phase_miter import BASES, _replay_fits
from backend.core.phase_miter_fit import fit_window


def check(angle, offset, paired):
    rng = np.random.default_rng(67500 + 32 * angle + offset)
    base = rng.integers(4, size=(8, 8, 576))
    letters = np.array(list(BASES))
    cells = [(r, c, 8 * r + c) for r, c in np.ndindex(8, 8)]
    sequences = {}
    for r, c, hid in cells:
        sequences[hid, 0] = dict(enumerate(letters[base[r, c]]))
        sequences[hid, 1] = dict(enumerate(letters[base[r, c] ^ 1] if paired else "T" * 576))
    fits, contacts = fit_window(angle, 256 + offset, cells, sequences)
    records = []
    for r, c, hid in cells:
        for role in (0, 1):
            fit = fits[hid][(r + c) % 2 ^ role]
            records.append((2 * hid + role, fit["sequence"], tuple(map(tuple, fit["rotations"]))))
    _replay_fits(angle, 256 + offset, tuple(records))
    return contacts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--angle", type=int, choices=range(5, 151, 5), default=145)
    parser.add_argument("--offset", type=int, choices=range(32), default=2)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout)
    writer.writerow(["turn", "offset", "templates", "clashes", "piercings", "error"])
    clear = total = 0
    for angle in range(5, 151, 5) if args.full else [args.angle]:
        for offset in range(32) if args.full else [args.offset]:
            for paired in (True, False):
                total += 1
                key = [angle, offset, "paired" if paired else "scaffold_only"]
                try:
                    contacts = check(angle, offset, paired)
                except ValueError as exc:
                    writer.writerow([*key, "", "", str(exc)])
                else:
                    clear += int(not any(contacts))
                    writer.writerow([*key, *contacts, ""])
    print(f"{clear}/{total} local screens clear", file=sys.stderr)
    return int(args.full and clear * 100 < 99 * total)


if __name__ == "__main__":
    sys.exit(main())
