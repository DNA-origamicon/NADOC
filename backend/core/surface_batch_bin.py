"""Typed trajectory transport retaining decimal-rounded double skinning inputs."""
import struct


def surface_batch_chunks(frames):
    from backend.core.oxdna_health import pack_surface_bin

    yield struct.pack("<II", 0x4E534231, len(frames))
    for index, mesh in frames.items():
        packed = pack_surface_bin(mesh, float_colors=True, double_vertices=True)
        yield struct.pack("<II", int(index), len(packed))
        yield packed
