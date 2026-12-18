"""Versioned routing view of existing connections, independent of tool names."""
from contextlib import contextmanager
from contextvars import ContextVar

from backend.core.topology_integrity import forced_edge, slot

_version = ContextVar('scaffold_connection_routing', default=0)


@contextmanager
def connection_routing_version(version):
    if type(version) is not int or version not in (0, 1, 2, 3, 4, 5):
        raise ValueError('Unsupported scaffold connection-routing version')
    token = _version.set(version)
    try:
        yield
    finally:
        _version.reset(token)


def enabled():
    return _version.get() in (1, 2, 3, 4, 5)


def protect_miter_ports():
    return _version.get() in (2, 3, 4, 5)


def route_closed_tracks():
    return _version.get() in (4, 5)


def route_revolute_tracks():
    return _version.get() == 5


def route_join_tracks():
    return _version.get() == 3


def scaffold_connections(design):
    """Retain authored ligations and realized longitudinal segment connections.

    Ordinary crossovers remain reroutable. No touching geometry creates an edge,
    and connections on reference strands never enter the active routing graph.
    """
    from backend.core.backbone_continuations import backbone_continuation_edges

    active = {slot(dm.helix_id, bp, dm.direction)
              for strand in design.scaffolds() if not strand.is_reference
              for dm in strand.domains
              for bp in range(min(dm.start_bp, dm.end_bp), max(dm.start_bp, dm.end_bp) + 1)}
    edges = {forced_edge(link) for link in design.forced_ligations}
    edges.update(backbone_continuation_edges(design))
    return {edge for edge in edges if edge[0] in active or edge[1] in active}
