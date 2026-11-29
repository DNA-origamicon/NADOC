"""Isolated coherent-donor selection for exactly matching whole corner layouts.

Local endpoint equivalence does not imply interchangeable fits in a larger bundle.
When one recorded donor matches the entire layout under one proper rigid transform,
keep its placements together. Otherwise retain ordinary local lookup and its
mandatory whole-model veto. This is not a production geometry provider.
"""

from collections import Counter

import numpy as np

from experiments.corner_lookup import fit_atoms
from experiments.corner_lookup_fast import FastLookup
from experiments.corner_endpoint_templates import NativeEndpointIndex


def coherent_selection(options, source_counts):
    """Find a bijective donor covering all pairs under the same rigid transform."""
    if not options:
        return None
    for first_entry, first_match in options[0]:
        source = first_entry["source"]["review"]
        if source_counts[source] != len(options):
            continue
        used = set()
        selected = []
        for choices in options:
            match = next(
                (
                    (entry, transform)
                    for entry, transform in choices
                    if entry["source"]["review"] == source
                    and entry["id"] not in used
                    and np.max(np.abs(transform["rotation"] - first_match["rotation"]))
                    <= 1e-8
                    and np.linalg.norm(
                        transform["translation"] - first_match["translation"]
                    )
                    <= 1e-6
                ),
                None,
            )
            if match is None:
                break
            used.add(match[0]["id"])
            selected.append(match)
        if len(selected) == len(options):
            return selected
    return None


class ContextLookup(FastLookup):
    def place(self, design, model, links):
        # Construct identities/bonds once, without minimizers. Fixed anchor atoms
        # are not overwritten by the ordinary placement pass.
        super().place(design, model, links)
        index = NativeEndpointIndex(design, model)
        targets = []
        options = []
        for pair in index.pairs:
            anchor = index.candidates(pair, max_retreat=0)[0]
            keys, ids = fit_atoms(index, pair, anchor, model)
            targets.append((pair, ids))
            options.append(self.matches(anchor, keys))
        counts = Counter(entry["source"]["review"] for entry in self.entries)
        selected = coherent_selection(options, counts)
        if selected is None:
            for event in self.events:
                event["selection"] = "independent-pair; no coherent complete donor"
            return
        events = []
        for (pair, ids), (entry, transform) in zip(targets, selected):
            xyz = entry["xyz"] @ transform["rotation"] + transform["translation"]
            for serial, point in zip(ids, xyz):
                model.atoms[serial].x, model.atoms[serial].y, model.atoms[serial].z = (
                    map(float, point)
                )
            events.append(
                {
                    "helix_labels": [index.labels[h] for h in pair],
                    "template": entry["id"],
                    "residual_nm": transform["max_nm"],
                    "selection": "coherent-complete-donor",
                    "source_review": entry["source"]["review"],
                }
            )
        self.events = events
