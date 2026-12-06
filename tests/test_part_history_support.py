"""Support inspection never executes or promotes a history."""
from backend.api.part_history_support import history_support
from backend.core.part_history_contract import create_empty_part
from backend.core.models import Design


def test_missing_root_warns_and_native_empty_is_not_certified():
    assert history_support(Design())["unsupported"] is True
    assert history_support(create_empty_part('Empty', 'SQUARE')) == {"unsupported": False, "verified": False}


def test_unknown_or_malformed_command_warns_without_execution(monkeypatch):
    from backend.api import part_history_support as support
    design = create_empty_part('Empty', 'SQUARE')
    before = design.model_dump_json()
    monkeypatch.setattr(support, 'command_rows', lambda *_: [('legacy', 'no-such-command', {})])
    assert history_support(design) == {"unsupported": True, "reason": "unsupported_command", "feature_id": "legacy"}
    assert design.model_dump_json() == before


def test_both_read_only_routes_share_contract(monkeypatch):
    from backend.api import routes_feature_log as part, routes_assembly_geometry as assembly
    from types import SimpleNamespace
    design = Design()
    monkeypatch.setattr(part.design_state, 'get_or_404', lambda: design)
    monkeypatch.setattr(assembly.assembly_state, 'get_or_404', lambda: object())
    monkeypatch.setattr(assembly, '_find_instance', lambda *_: SimpleNamespace(source=object()))
    monkeypatch.setattr(assembly, '_assembly_source_path', lambda *_: None)
    monkeypatch.setattr(assembly, '_load_design_from_source', lambda *_: design)
    assert part.get_part_history_support() == assembly.get_instance_history_support('part')
