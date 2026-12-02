"""Prevent assumed base pairs from tearing covalent chains in periodic displays.

Only integer box translations are changed, before the caller's rigid alignment.
This does not repair physical strain or infer which designed pairs are hybridized.
"""
import numpy as np


def preserve_backbone_images(frame, reference, design, box, placed, plan=None):
    """Retry a torn placement with covalent components; cache topology, not poses."""
    if design is None or not frame:
        return placed
    from backend.physics.oxdna_interface import (
        _apply_unwrap_plan, _backbone_adjacency_pairs,
        _build_unwrap_adjacency, _build_unwrap_plan,
    )

    state = plan.get("backbone_guard") if plan is not None else None
    if state is None:
        keys = list(frame)
        indices = {k: i for i, k in enumerate(keys)}

        def present(key):
            return key if key in indices else key[:3]

        pairs = [(present(a), present(b)) for a, b in _backbone_adjacency_pairs(design)]
        pairs = [(a, b) for a, b in pairs if a in indices and b in indices and a != b]
        edges = np.asarray([(indices[a], indices[b]) for a, b in pairs], dtype=int).reshape(-1, 2)
        state = {"keys": keys, "pairs": pairs, "edges": edges, "fallback": None}
        if plan is not None:
            plan["backbone_guard"] = state
    edges = state["edges"]
    if not len(edges):
        return placed
    keys = state["keys"]
    raw = np.asarray([frame[k]["backbone_position"] for k in keys])
    pos = np.asarray([placed[k] for k in keys])
    a, b = edges.T
    delta = raw[b] - raw[a]
    delta -= box * np.round(delta / box)
    # Compare images, not a strain threshold: even one artificial box jump is
    # wrong, whereas a truly stretched minimum-image bond must stay stretched.
    if np.allclose(pos[b] - pos[a], delta, rtol=0, atol=1e-6):
        return placed
    if state["fallback"] is None:
        adjacent = {k: [] for k in keys}
        for a, b in state["pairs"]:
            adjacent[a].append(b)
            adjacent[b].append(a)
        # Retain explicit nanoparticle grafts, which are not assumed WC contacts.
        if any(k[0] == "__gold__" for k in keys):
            for a, neighbors in _build_unwrap_adjacency(frame, design).items():
                for b in neighbors:
                    if a[0] == "__gold__" or b[0] == "__gold__":
                        adjacent[a].append(b)
        state["fallback"] = _build_unwrap_plan(frame, design, adj=adjacent)
    return _apply_unwrap_plan(frame, reference, box, state["fallback"])
