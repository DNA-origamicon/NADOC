"""Read-only Help access to pre-exported, verified corner evidence."""
import hashlib
import json
import os
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

router = APIRouter(prefix='/help/corner-phases', tags=['help'])
DEFAULT = Path(__file__).resolve().parents[2] / '.development-artifacts/corner-representative-full-20261203/viewer'


def root():
    return Path(os.environ.get('NADOC_CORNER_PHASE_VIEWER', DEFAULT)).resolve()


def catalog():
    try:
        return json.loads((root() / 'catalog.json').read_text())
    except (OSError, ValueError) as exc:
        raise HTTPException(503, 'Corner results are not installed. Export the verified corner phase viewer dataset on this machine.') from exc


@router.get('/catalog')
def get_catalog():
    return catalog()


@router.get('/dataset/{name}')
def get_dataset(name: str):
    item = next((d for d in catalog()['datasets'] if d['id'] == name), None)
    if item is None or not name.replace('-', '').isalnum():
        raise HTTPException(404, 'Unknown corner dataset')
    try:
        data = (root() / (name + '.json.gz')).read_bytes()
    except OSError as exc:
        raise HTTPException(503, 'Corner dataset is missing') from exc
    if hashlib.sha256(data).hexdigest() != item['sha256']:
        raise HTTPException(409, 'Corner dataset changed; regenerate the verified viewer export')
    return Response(data, media_type='application/json', headers={'Content-Encoding': 'gzip', 'Cache-Control': 'no-cache'})
