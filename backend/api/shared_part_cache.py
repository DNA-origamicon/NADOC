"""One atomic recovery record per shared part, independent of editor handles."""
import gzip
import hashlib
import json

from backend.api.shared_part_sessions import owner
from backend.api.document_identity import require_document_identity
from backend.core.models import Design
from backend.core.project_revisions import _atomic_bytes, _atomic_json

DIRECTORY = '.part-owners'
REFERENCE = 'part_owner.json'
_written = {}


def key(identity):
    return hashlib.sha256(identity.encode()).hexdigest()


def persist(state, root, doc_id, design, revision):
    """The cache writer owns serialization; no disk work under the state lock."""
    with state._lock:
        session = state._sessions.get(doc_id)
        if session is None or session.transient or session.design is None or session.revision != revision or session.design.id != design.id:
            return False
        shared = owner(session)
        handles = sorted(doc for doc, value in state._sessions.items() if owner(value) is shared)
        epoch = shared.identity
    target = root / DIRECTORY / (key(design.id) + '.json.gz')
    stamp = (epoch, revision, tuple(handles))
    if _written.get(str(target)) != stamp or not target.is_file():
        record = {'version': 1, 'owner_id': epoch, 'revision': revision,
                  'handles': handles, 'design': design.model_dump(mode='json')}
        _atomic_bytes(target, gzip.compress(json.dumps(record, separators=(',', ':')).encode(), compresslevel=1))
        _written[str(target)] = stamp
    # The owner record lists all handles too, closing the crash window between
    # updating that record and replacing any individual handle's pointer.
    _atomic_json(root / doc_id / REFERENCE, {'version': 1, 'design_id': design.id})
    return True


def read(root):
    """Return canonical handle values and unreadable explicit references."""
    values, references, failures = {}, {}, {}
    for sub in root.iterdir():
        ref = sub / REFERENCE
        if sub.is_dir() and ref.is_file():
            try:
                record = json.loads(ref.read_text())
                if record['version'] != 1:
                    raise ValueError('Unsupported shared recovery reference')
                references[sub.name] = record['design_id']
            except (OSError, ValueError, KeyError, TypeError) as error:
                failures[sub.name] = str(error)
    for path in (root / DIRECTORY).glob('*.json.gz'):
        try:
            record = json.loads(gzip.decompress(path.read_bytes()))
            if record['version'] != 1:
                raise ValueError('Unsupported shared recovery record')
            design = Design.model_validate(record['design'])
            if path.name != key(design.id) + '.json.gz':
                raise ValueError('Shared recovery identity mismatch')
            for doc in record['handles']:
                require_document_identity(doc)
                # Closed handles have no directory. A handle explicitly opened
                # on another part must not be reclaimed by its previous owner.
                if (root / doc).is_dir() and references.get(doc, design.id) == design.id:
                    values[doc] = design
        except (OSError, ValueError, KeyError, TypeError):
            continue  # Explicit missing references below remain fail-closed.
    for doc, identity in references.items():
        if doc not in values:
            failures[doc] = f'Shared recovery for part {identity} is unavailable; preserved legacy bytes were not substituted.'
    return values, failures
