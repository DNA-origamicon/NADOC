"""Optional timing of context-save stages in the isolated benchmark app only."""
from functools import wraps
from time import perf_counter
import sys


def install():
    from backend.api import assembly_edit_context as context, assembly_state, assembly
    from backend.api import assembly_source_update_command as update, routes_assembly_workspace as workspace
    from backend.api import assembly_context_return as transport
    for module, names in [(assembly_state, ['copy_for_persist', 'publish_candidate', 'encode_assembly_snapshot']),
                          (assembly, ['_apply_assembly_mutation_with_feature_log']),
                          (update, ['update_instance_sources', 'replace_sources']),
                          (workspace, ['save_assembly', 'save_design_to_workspace']),
                          (transport, ['return_delta'])]:
        for name in names:
            original = getattr(module, name)
            def wrap(function, label):
                @wraps(function)
                def measured(*args, **kwargs):
                    started = perf_counter()
                    try:
                        return function(*args, **kwargs)
                    finally:
                        if context._publishing.get():
                            print(f'CONTEXT_STAGE {label} {(perf_counter() - started) * 1000:.1f} ms', flush=True, file=sys.stderr)
                return measured
            setattr(module, name, wrap(original, name))
