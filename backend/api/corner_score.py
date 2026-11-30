"""Read-only lookup advice, evaluated only in a bounded disposable process."""

import json

import numpy as np


def assess(design):
    from backend.core.corner_seam_placement import corner_insert_links
    from experiments.corner_lookup_fast import FastLookup

    pairs = {
        frozenset((link.three_prime_helix_id, link.five_prime_helix_id))
        for link in corner_insert_links(design)
    }
    from backend.library.corner_score_sources import score_source

    table, source_label = score_source(design)

    class Probe(FastLookup):
        def matches(self, anchor, fit_keys):
            matches = super().matches(anchor, fit_keys)
            if matches:
                chosen.append(matches[0])
            return matches

    chosen = []
    lookup = Probe(root=table, donors=table / "no-donors")
    try:
        lookup.build(design)
    except ValueError as error:
        if not str(error).startswith("LOOKUP_MISS:"):
            raise
    matched, total = len(lookup.events), len(pairs)
    if matched > total:
        raise ValueError("Ambiguous lookup pair accounting")
    coherent = False
    if chosen and matched == total:
        first, transform = chosen[0]
        coherent = len({entry["id"] for entry, _ in chosen}) == total and all(
            json.dumps(entry["source"], sort_keys=True)
            == json.dumps(first["source"], sort_keys=True)
            and np.allclose(match["rotation"], transform["rotation"], atol=1e-6, rtol=0)
            and np.allclose(
                match["translation"], transform["translation"], atol=1e-6, rtol=0
            )
            for entry, match in chosen
        )
    return {
        "value": 100 * matched / total if total else None,
        "coverage": f"{matched}/{total} seam pairs match the active {source_label} lookup exactly.",
        "routing": "Passed native preview routing checks. Autoscaffold and Autostaple are not assessed by this score.",
        "motif": (
            "All pairs share one donor and rigid transform."
            if coherent
            else "No common donor transform established. Local matches still require an assembled geometry check."
        ),
        "geometry": "Pending — full geometry validation starts after Apply.",
        "geometry_pending": True,
    }
