"""Equivalent local fits cannot silently mix incompatible donor placements."""

import numpy as np
from experiments.honeycomb_context_lookup import coherent_selection


def match(identity, source="donor", shift=0):
    return (
        {"id": identity, "source": {"review": source}},
        {
            "rotation": np.eye(3),
            "translation": np.array([shift, 0.0, 0.0]),
            "max_nm": 0.0,
        },
    )


def test_selects_consistent_global_transform_and_unique_source_pairs():
    options = [[match("b", shift=2), match("a")], [match("a", shift=-2), match("b")]]
    result = coherent_selection(options, {"donor": 2})
    assert [entry["id"] for entry, _ in result] == ["a", "b"]


def test_local_repetition_does_not_claim_whole_layout_coverage():
    assert coherent_selection([[match("a")], [match("a")]], {"donor": 1}) is None
    assert coherent_selection([[match("a")], [match("a")]], {"donor": 2}) is None
    assert (
        coherent_selection([[match("a")], [match("b", shift=2)]], {"donor": 2}) is None
    )


def test_does_not_mix_sources_to_make_complete_donor():
    options = [[match("a", source="one")], [match("b", source="two")]]
    assert coherent_selection(options, {"one": 2, "two": 2}) is None
