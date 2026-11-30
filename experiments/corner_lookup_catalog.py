"""Optional evidence-filtered source loader for isolated Corner lookup reviews."""
import json
from pathlib import Path

from backend.library.corner_lookup_sources import load_catalog


def load_libraries(path, *, root, engine=None):
    from backend.api.corner_fit_review import implementation_digest
    from experiments.corner_lookup import Lookup

    catalog = load_catalog(path, root=root)
    eligible = set(catalog.candidates(engine=engine))
    libraries = {}
    for table in catalog.tables:
        selected = {identity for source, identity in eligible if source == table.id}
        if not selected:
            continue
        manifest_path = Path(root)/table.manifest.path
        cloud_path = Path(root)/table.coordinates.path
        if manifest_path.name != 'scan.json' or cloud_path != manifest_path.parent/'numeric-clouds.npz':
            raise ValueError('Atomistic lookup requires the numeric table archive layout')
        manifest = json.loads(manifest_path.read_text())
        if manifest.get('implementation_sha256') != implementation_digest():
            raise ValueError('Lookup provider changed; independently qualify this source before reuse')
        library = Lookup(root=manifest_path.parent, donors=manifest_path.parent/'no-donors')
        entries = [entry for entry in library.entries if entry['id'] in selected]
        if {entry['id'] for entry in entries} != selected:
            raise ValueError('Qualified lookup identities were not loaded')
        library.entries = []
        library.groups.clear()
        library.identities.clear()
        for entry in entries:
            library.add(entry)
        libraries[table.id] = library
    return libraries
