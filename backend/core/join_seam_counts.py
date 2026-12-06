"""Stable selection identities for recorded directed Join seam lengths."""


def insert_count_key(role, host, stem, side, direction):
    return f'{role}|{host}|{stem}|{side}|{direction}'
