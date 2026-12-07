"""Execution adapter; numerical worker and its recorded source remain unchanged."""

import json, sys
from pathlib import Path

root = Path(sys.argv[1])
manifest = json.loads((root / "manifest.json").read_text())
sys.path[:0] = [str(Path(__file__).parent), str(root / "code"), manifest["frozen"]]
from backend.core import ring_piercing
from corner_incremental_piercing import IncrementalPiercing

ring_piercing.model_piercings = IncrementalPiercing(ring_piercing)
from scripts import (
    run_corner_angle_campaign_fast as fast,
    study_corner_angle_library as study,
)
from corner_prepared_audit import PreparedAudit

from corner_execution_helpers import coordinates

fast.benchmark.coordinates = coordinates
prepared = PreparedAudit(fast.cached_screen, ring_piercing.model_piercings)
fast.cached_screen = prepared.screen
study.audit = prepared.audit
worker = root / "code" / "consolidate_corner_case.py"
source = worker.read_text()
assert source.count("from copy import deepcopy") == 1
source = source.replace(
    "from copy import deepcopy",
    "from corner_execution_helpers import copy_model as deepcopy",
)
old_metadata = (
    'with gzip.open(lib / "exact.json.gz", "rt") as f:\n        meta = json.load(f)'
)
assert source.count(old_metadata) == 1
source = source.replace(
    old_metadata,
    'from corner_execution_helpers import load_metadata\n    meta = load_metadata(NAME, lib / "exact.json.gz")',
)
start = source.index("\ndef setxyz(")
end = source.index("\ndef run():", start)
source = (
    source[:start] + "\nfrom corner_execution_helpers import setxyz\n" + source[end:]
)
exec(
    compile(source, str(worker), "exec"),
    {"__name__": "__main__", "__file__": str(worker)},
)
