# Smooth EM dependency for the dedicated renderer

This is the browser-free **EM preparation component**, not a complete movie
renderer. It ships the same C++ tetrahedral kernel as NADOC's WASM display,
with full-precision trajectory archives, explicit visual crossfades, and the
existing native OptiX volume wire format. It needs neither Node nor a browser.
Preparing archived fields does not require MiePy, CUDA, or a new field solve.
The C++ field evaluator is also included; solving new fields still needs NADOC's
separate MiePy environment and solver inputs.

Build a portable source runtime from the NADOC checkout:

```sh
uv run python scripts/package_em_renderer.py em-runtime.tar.gz
```

Extract into an empty directory. On the Linux render worker, install Python 3.12
and a C++17 compiler, then run from that directory:

```sh
python3.12 -m venv .venv
.venv/bin/pip install -r native/smooth_em/renderer_requirements.txt
.venv/bin/python scripts/build_smooth_em.py --output ./libsmooth_em.so
export NADOC_EM_NATIVE=required
export NADOC_EM_NATIVE_LIBRARY="$PWD/libsmooth_em.so"
```

Runtime sources have SHA-256 entries in `runtime-manifest.json`; the native build
writes a source/binary hash and ABI receipt alongside its library. Dependencies
are version pinned; the runtime intentionally builds locally rather than shipping
a machine-specific binary.

Create a separate field package using a committed NADOC EM volume archive,
the exact selected linear RGBA palette (256 by 4 float NPY), and a JSON timeline:

```json
[
  {"frame_index": 0, "fields": [{"source_frame_index": 5, "weight": 1}]},
  {"frame_index": 1, "fields": [
    {"source_frame_index": 5, "weight": 0.5},
    {"source_frame_index": 9, "weight": 0.5}
  ]},
  {"frame_index": 2, "fields": []}
]
```

```sh
.venv/bin/python -m backend.rendering.em_package pack SOURCE_ARCHIVE FIELD_PACKAGE \
  --schedule schedule.json --palette palette.npy --minimum 3 --color-low .1 --color-high 100
.venv/bin/python -m backend.rendering.em_package prepare FIELD_PACKAGE \
  --frame 1 --output frame-em.json
```

Source indices are trajectory frame IDs, not archive ordinals. Empty `fields`
disables EM. Crossfades blend two displayed fields, not Maxwell solutions or
sample coordinates. Fields retain their own poses and sample grids. New package
and output paths are required. All referenced field and palette assets are
checksummed; packages remain usable after relocating or removing the source.

Embed `EMRenderPackage(path).native_frame(frame_index)` into an existing native
frame request to supply `volumes` and `smoothEM`. Reuse one package instance per
serial worker: it retains at most two prepared endpoints / 64 MiB, alongside the
shared 64 MiB connectivity cache. Native working buffers are limited to 256 MiB;
these are payload budgets, not a total-process memory guarantee (Qhull, Python,
encoding and the render engine need additional memory). Frames are loaded on
demand, without holding an entire movie in memory. The package currently hashes
all assets on open, so opening a long trajectory incurs sequential disk I/O.

The [local dedicated renderer](../dedicated_renderer/README.md) now consumes a
separate frozen Appearance package with scene/camera/material inputs, captured
display depth and shared shaders. It runs camera Smooth EM integration, denoise,
grading, persistent OptiX tracing and video encoding without a browser, with
checkpoint/resume/cancel support. `frame-em.json` alone still only supplies native
reflected-ray volumes; it is not a complete movie input. Original-field archive
recomputation inside that movie runner, sidebar integration and dedicated RunPod
deployment remain future work. The existing production RunPod worker remains
browser-driven and also bundles/builds these kernels.
