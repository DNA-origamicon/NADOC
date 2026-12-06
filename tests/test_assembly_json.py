import json
import math
from backend.core.assembly_json import dumps


def test_fast_encoding_preserves_numbers_unicode_and_indent():
    value = {'name': 'hinge α', 'values': [1.25, -1e30, 2**80]}
    assert json.loads(dumps(value)) == value
    assert dumps(value, indent=4) == json.dumps(value, indent=4)
    assert json.loads(dumps({'values': [1.25, -1e30]})) == {'values': [1.25, -1e30]}


def test_legacy_nonfinite_numbers_are_never_silently_converted_to_null():
    value = json.loads(dumps({'nested': [{'values': [float('nan'), float('inf')]}]}))
    assert math.isnan(value['nested'][0]['values'][0])
    assert value['nested'][0]['values'][1] == float('inf')
