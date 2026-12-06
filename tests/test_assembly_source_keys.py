from types import SimpleNamespace
from backend.core.assembly_source_keys import source_keys


def test_keys_share_only_identical_source_objects_and_overrides_within_one_request():
    calls = []
    def compute(instance):
        calls.append(instance.id)
        return instance.id
    source = object()
    a = SimpleNamespace(id='a', source=source, cluster_transform_overrides=[])
    b = SimpleNamespace(id='b', source=source, cluster_transform_overrides=[])
    key = source_keys(compute)
    assert key(a) == key(b) == 'a'
    assert calls == ['a']
    b.source = object()
    assert key(b) == 'b'
    b.source = source
    b.cluster_transform_overrides = [SimpleNamespace(model_dump=lambda **_: {'rotation': 1})]
    assert key(b) == 'b'
    assert len(calls) == 3
    assert source_keys(compute)(a) == 'a'
    assert len(calls) == 4
