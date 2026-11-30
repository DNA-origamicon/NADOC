# Independent Smooth EM kernels

This component has no dependency on the NADOC document model, browser, OptiX or
CUDA. It contains two separate C ABI operations:

* `smooth_em_exterior`: double-precision outgoing vector spherical harmonics,
  consuming MiePy's multiparticle scattering coefficients. The Python adapter
  adds the incident field and retains the qualified pole convention. Supported
  orders are 1–12 in a real, positive background wavenumber without interfaces.
* `smooth_em_prepare`: double-precision tetrahedron transforms, degeneracy
  rejection and affine interpolation planes, producing float32 GPU buffers.
  The same source builds natively and to WebAssembly for the live browser.

MiePy still solves coupled multipoles. Adaptive sampling, convergence decisions,
interior fields and triangulation retain their existing implementations. Smooth
volume drawing remains the existing GPU GLSL integration shader. This component
accelerates recalculation and display preparation; it does not promise faster
steady-state drawing or path tracing. Preparation still runs on the browser main
thread. WASM memory is bounded to 256 MiB, with owned output copies to prevent
later calls or memory growth from invalidating live Three.js buffers.

## Build and use

Linux native build (requires a C++17 compiler, override with `CXX`):

```sh
just validate-safe uv run python scripts/build_smooth_em.py
```

The default install is `$XDG_DATA_HOME/nadoc/engines/em/native/libsmooth_em.so`
(or `~/.local/share/...`). Existing and newly started isolated EM processes find
it automatically. `NADOC_EM_NATIVE=off` selects the reference CPU evaluator;
`auto` uses the native library when installed; `required` refuses a missing
library. `NADOC_EM_NATIVE_LIBRARY` selects an explicit library. Invalid explicit
paths/ABI fail rather than silently using another implementation. Unsupported
physics and pole samples retain their existing qualified reference paths. No
compiler runs during a live request. This installer currently targets Linux;
Windows/macOS native packaging remains future work. Other systems retain the
existing CPU/GPU evaluators and browser WASM path.

Rebuild the checked-in browser deployment asset with the pinned compiler:

```sh
just validate-safe uv run --with ziglang==0.14.1 python scripts/build_smooth_em.py --wasm
```

The library and WASM each have an adjacent build receipt containing ABI, source
and binary hashes. Rebuild after source changes. The browser preloads the asset
when an EM overlay is created and retains JavaScript preparation if loading is
unavailable or still pending. `compiledVolumeStatus()` exposes readiness/error;
volume meshes record `userData.emPreparationBackend` for diagnostics. Kernel
input errors fail explicitly. Vite serves/copies `public/smooth-em.wasm`.

## Qualification and measurements

`tests/test_em_native.py` checks the native ABI and invokes the independent MiePy
complex-vector oracle. The existing solver suite covers physical limits,
convergence and cancellation. `em_compiled.test.js` compares WASM against the
independent JavaScript implementation, including reflected poses, thin cells,
masked samples, invalid inputs and buffer ownership. Browser specs
`em_compiled.spec.js` and `em_smooth.spec.js` exercise the live API and panel.

Run `scripts/benchmark_smooth_em.py` with the isolated EM Python, `PYTHONPATH=.`,
one BLAS/OMP thread and `just validate-safe`. It reads Plasmonic_test.nadoc without
editing it, warms both CPU paths, alternates three timed pairs and records
preparation, convergence, field evaluation and total solve medians separately.
Connectivity is measured separately. Optional `--display-fixture` is disposable
optical data for the browser benchmark; remove it after the run.

The browser benchmark accepts `NADOC_EM_DISPLAY_FIXTURE` and writes compact JSON
only when `NADOC_EM_BENCHMARK_OUTPUT` is set. It measures preparation with copies
and bounds included, plus full compiled overlay creation. Run with one Playwright
worker in an isolated workspace; there are no documents or paid jobs. GPU draw
speed is not inferred from CPU preparation timing.

### Local baseline, 2026-11-29

AMD Ryzen 5 3600, WSL2 Linux, one solver thread; Plasmonic_test's two 20 nm
spheres, 520 nm parallel polarization, adaptive resolution 33, order 10,
41,065 samples and 241,974 display tetrahedra. These are warm medians, not startup
or network timings. CPU evaluation uses three alternating measured pairs after
warm-up; Chromium preparation uses seven measured iterations per path after two
warm-ups, one browser worker. Default cutoff is 3× incident intensity.

| Stage | Existing path | Compiled path | Speedup |
|---|---:|---:|---:|
| Field grid | 893 ms | 302 ms | 2.96× |
| Complete solve | 1,522 ms | 902 ms | 1.69× |
| Tetrahedron preparation, cutoff 3 | 706 ms | 48 ms | 14.6× |
| Tetrahedron preparation, cutoff 1 | 812 ms | 59 ms | 13.7× |

Unchanged convergence: ~130 ms. Unchanged adaptive triangulation: 2,569 ms
median, now the dominant delay. Browser grid conversion: 6.2 ms. Fresh full
compiled overlay creation: 53.3 ms, excluding first GPU draw/upload. Existing
cached overlay redisplay is a different measurement and is not counted as fresh
creation. Do not add overlapping timings (field grid is inside complete solve;
tetrahedron preparation is inside overlay creation).

Maximum intensity difference versus existing CPU evaluation: 4.09e-13. The
independent complex-vector MiePy oracle also passes; these comparisons validate
the implementation rather than imposing pixel-identical movie requirements.
Compact raw measurements are local development evidence in
`.development-artifacts/smooth-em-compiled/{solver,display}.json`. The temporary
11 MiB optical field fixture, browser workspace/caches/captures and port
credentials were removed after validation. No user structure was modified.

### Adaptive connectivity and transport follow-up

The NADOC API now uses a process-local exact-coordinate LRU for display
connectivity (four entries, 64 MiB retained payload cap). Immutable int32 arrays
are shared safely across requests; in-flight misses are serialized to prevent
duplicate triangulation. Live recalculation and trajectory reads both use it.
Masks, intensity, optical settings and poses are never cached with connectivity.
Snapshots now use the same worker-thread packed NumPy JSON serialization as
trajectory reads, avoiding FastAPI's recursive per-integer encoding on its event
loop. JSON schema and the scientific archives remain unchanged except for added
diagnostic cache-hit and connectivity timing fields in display responses.

`scripts/benchmark_em_connectivity.py` compares the prior triangulation plus
FastAPI encoding path against the new path, using the same Plasmonic adaptive33
sample coordinates. Intensities are synthetic because this measures topology and
transport independently of the solver. Three alternating timed pairs after one
warm-up, same machine as above:

| Server display stage | Previous | New |
|---|---:|---:|
| Cold connectivity | 2.675 s | 2.697 s |
| Reused connectivity | 2.675 s | 0.0142 s |
| Cold connectivity + JSON preparation | 4.014 s | 2.728 s |
| Reused connectivity + JSON preparation | 4.014 s | 0.0415 s |

One retained Plasmonic entry uses 4,857,144 bytes. The 241,974 tetrahedra have
identical ordered index hashes in old, cold-new and cached paths. The response
is ~7.9 MB in this fixture; network and browser parse costs remain separate.
Cold Qhull has not become faster. Changed sample grids and entries evicted from
the bounded cache still pay that cost. Alternative Qhull settings were profiled
but not shipped: modest gains did not justify changing interpolation topology.
Compact raw rows: `.development-artifacts/em-connectivity/benchmark.json`.

`benchmark_smooth_em.py` explicitly clears the cache for each cold-connectivity
measurement and reports a separate reused-connectivity time, so warmed runs do
not misrepresent cold triangulation performance.
