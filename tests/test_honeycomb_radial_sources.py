"""The radial probe uses the established 18HB layout and native authoring."""

from backend.api.part_proof_commands import dependencies, execute
from backend.core.part_history_contract import assess_part_history
from experiments.honeycomb_radial_sources import RADIAL_18_CELLS, radial_source
from tests.conftest import EIGHTEEN_HB_CELLS


def test_radial_source_matches_standard_and_replays():
    assert RADIAL_18_CELLS == EIGHTEEN_HB_CELLS
    design = radial_source(60, 30)
    assert len(design.helices) == 36
    assert [getattr(row, "op_kind", None) or row.feature_type for row in design.feature_log] == [
        "bundle-create", "cluster_create", "corner"
    ]
    assert design.feature_log[0].params["cells"] == [list(c) for c in RADIAL_18_CELLS]
    assert assess_part_history(design, execute=execute, dependencies=dependencies)["status"] == "verified"


def test_subset_matching_requires_distinct_seams_and_one_transform():
    from scripts.analyze_radial_honeycomb_motifs import coherent_subset
    from tests.test_honeycomb_context_lookup import match

    assert coherent_subset([[match('a')], [match('b')]])['templates'] == ['a', 'b']
    assert coherent_subset([[match('a')], [match('a')]]) is None
    assert coherent_subset([[match('a')], [match('b', shift=2)]]) is None
    assert coherent_subset([[match('a', source='one')], [match('b', source='two')]]) is None


def test_subset_matching_can_find_a_consistent_alternative():
    from scripts.analyze_radial_honeycomb_motifs import coherent_subset
    from tests.test_honeycomb_context_lookup import match

    choices = [[match('b', shift=2), match('a')], [match('a', shift=-2), match('b')]]
    assert coherent_subset(choices)['templates'] == ['a', 'b']
