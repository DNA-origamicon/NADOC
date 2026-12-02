"""Lossless codecs for dedicated graphics package assets (format v2).

Each stored asset carries an explicit encoding record in the manifest::

    {"codec": "raw" | "gzip" | "shuffle4-gzip", "raw_bytes": N, "raw_sha256": HEX}

``shuffle4`` transposes a buffer of 4-byte elements (float32/uint32) into four
byte planes before gzip, which groups similar exponent/high-order bytes and
compresses molecular coordinates and indices far better than plain gzip. It is a
permutation, so decoding is exact. Every decode is verified against the raw
length and SHA-256 recorded when the browser prepared the package.
"""
from __future__ import annotations

import gzip
import hashlib
import re
import zlib

import numpy as np

CODECS = ("raw", "gzip", "shuffle4-gzip")
_HEX = re.compile(r"[a-f0-9]{64}")
# One asset is one buffer; the browser never produces anything near this size.
MAX_RAW_BYTES = 4 * 1024**3


def validate_encoding(encoding) -> None:
    if not isinstance(encoding, dict) or set(encoding) != {"codec", "raw_bytes", "raw_sha256"}:
        raise ValueError("Invalid package asset encoding")
    if encoding["codec"] not in CODECS:
        raise ValueError(f"Unsupported package codec {encoding['codec']!r}")
    size = encoding["raw_bytes"]
    if type(size) is not int or not 0 <= size <= MAX_RAW_BYTES:
        raise ValueError("Invalid decoded asset size")
    if not isinstance(encoding["raw_sha256"], str) or not _HEX.fullmatch(encoding["raw_sha256"]):
        raise ValueError("Invalid decoded asset checksum")
    if encoding["codec"] == "shuffle4-gzip" and size % 4:
        raise ValueError("Byte shuffle requires whole 4-byte elements")


def shuffle4(raw: bytes) -> bytes:
    if len(raw) % 4:
        raise ValueError("Byte shuffle requires whole 4-byte elements")
    return np.frombuffer(raw, np.uint8).reshape(-1, 4).T.tobytes()


def unshuffle4(planes: bytes) -> bytes:
    if len(planes) % 4:
        raise ValueError("Byte shuffle requires whole 4-byte elements")
    return np.frombuffer(planes, np.uint8).reshape(4, -1).T.tobytes()


def _gunzip(data: bytes, expected: int) -> bytes:
    # Bounded inflate: a corrupt or hostile stream cannot expand past the size
    # declared in the manifest.
    inflater = zlib.decompressobj(16 + zlib.MAX_WBITS)
    raw = inflater.decompress(data, expected + 1)
    if len(raw) > expected or inflater.unconsumed_tail:
        raise ValueError("Decoded package asset exceeds its declared size")
    raw += inflater.flush()
    if not inflater.eof:
        raise ValueError("Truncated compressed package asset")
    return raw


def decode(stored: bytes, encoding: dict) -> bytes:
    validate_encoding(encoding)
    codec = encoding["codec"]
    if codec == "raw":
        raw = stored
    else:
        raw = _gunzip(stored, encoding["raw_bytes"])
        if codec == "shuffle4-gzip":
            raw = unshuffle4(raw)
    if len(raw) != encoding["raw_bytes"] or hashlib.sha256(raw).hexdigest() != encoding["raw_sha256"]:
        raise ValueError("Decoded package asset does not match its recorded checksum")
    return raw


def encode(raw: bytes, codec: str, level: int = 6) -> tuple[bytes, dict]:
    """Reference encoder (tests and offline conversion). The browser encoder
    must produce assets this module decodes to identical bytes."""
    if codec not in CODECS:
        raise ValueError(f"Unsupported package codec {codec!r}")
    if codec == "raw":
        stored = raw
    elif codec == "gzip":
        stored = gzip.compress(raw, compresslevel=level, mtime=0)
    else:
        stored = gzip.compress(shuffle4(raw), compresslevel=level, mtime=0)
    return stored, {"codec": codec, "raw_bytes": len(raw), "raw_sha256": hashlib.sha256(raw).hexdigest()}
