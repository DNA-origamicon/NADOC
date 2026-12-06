"""Append-only context return transport; the browser retains the original history."""


def return_delta(assembly, history_count):
    from backend.api.assembly import _assembly_response
    response = _assembly_response(assembly.model_copy(update={
        'feature_log': assembly.feature_log[history_count:],
    }))
    response['history_base_count'] = history_count
    return response
