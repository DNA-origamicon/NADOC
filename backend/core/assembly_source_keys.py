"""Request-local source key reuse while inspecting one assembly snapshot."""
import json


def source_keys(compute):
    cache = {}

    def key(instance):
        identity = (id(instance.source), json.dumps([
            item.model_dump(mode='json') for item in instance.cluster_transform_overrides
        ], sort_keys=True))
        if identity not in cache:
            cache[identity] = compute(instance)
        return cache[identity]
    return key
