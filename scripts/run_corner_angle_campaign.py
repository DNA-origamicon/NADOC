"""Run the recorded angle study with the existing order-equivalent clash accelerator."""
from pathlib import Path
import sys
from unittest.mock import patch

from backend.core.corner_seam_clashes import find_clashes
from scripts.benchmark_corner_warm_start import LABEL, digest, write
from scripts.study_corner_angle_library import main

if __name__=='__main__':
    root=Path('.development-artifacts/corner-angle-library-20261130')
    if '--root' in sys.argv:
        root=Path(sys.argv[sys.argv.index('--root')+1])
    receipt=root/'validation-accelerator.json'
    source=Path(__file__)
    if not receipt.exists():
        write(receipt,dict(label=LABEL,script_sha256=digest(source.read_bytes()),
            algorithm='Only replace atomistic_validation._find_clashes with the existing exact-order corner_seam_clashes.find_clashes; unchanged threshold/exclusions/report ordering. Earlier rows used original query; replay checks verdict equality.',
            interrupted_run='Original runner interrupted after completed rows; retained rows resume without overwrite. Partial case regenerated from saved input.'))
        (root/source.name).write_bytes(source.read_bytes())
    else:
        import json
        assert json.loads(receipt.read_text())['script_sha256']==digest(source.read_bytes())
    with patch('backend.core.atomistic_validation._find_clashes',find_clashes):
        main()
