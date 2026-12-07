# Compact Corner preview library

50 per-angle numeric shards: honeycomb and square, 30–150° at 5° steps.
Exported from the independently verified compact representative campaign on
2026-12-03. `manifest.json` pins every shard and the original package hashes.
There are 22,736 representatives in 22,718 ordered endpoint/chemistry classes.
The numeric files contain canonical anchor and fitted atom coordinates only;
no authored parts or captured structure histories are included.

Runtime use is read-only, in isolated Corner preview and background workers. Exact
ordered atom identities and endpoint alignment within 1e-6 nm are mandatory.
A hit does not certify a novel cross-section: isolated seam and whole-model
clash/piercing, backbone bond and bridge-angle gates are checked asynchronously.
Misses or failed gates get bounded local fitting with fixed surroundings.
Unresolved/unsupported cases remain explicit. Passed results populate the exact-design
derived runtime cache; Apply retains its native recorded command and reuses those
validated coordinates. Uncached rebuild/reload uses the same library and native
fallback. No interpolated solution is accepted. These geometric checks do not certify simulation readiness.

Reproduce from a verified full representative package:

```sh
uv run python -m scripts.export_corner_preview_library \
  --root .development-artifacts/corner-representative-full-20261203 \
  --out backend/library/corner_tables/representatives-v1
```

An alternate installation can be selected with `NADOC_CORNER_PREVIEW_LIBRARY`.
No full catalog or original campaign files are needed at runtime.
