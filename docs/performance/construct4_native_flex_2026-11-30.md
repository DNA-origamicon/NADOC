# Construct4 P1: compiled flex comparison, November 30, 2026

The compiled prototype accelerates the cached full flex worker by **1.36×** on
this sample. Initial trajectory reads dominated the first profile, so this is
not evidence of a similar improvement in cold loading or the entire UI flow.

## Input and scope

- Completed Alpine job `d115818897b3`, design `Construct4`, 200 ns production,
  parent `b92ba3c43ab2`. The longer continuation was not analyzed or changed.
- Source: `/media/jojo/Archive/NADOC/md_jobs/d115818897b3`.
- DCD: `Construct4_01_production_200ns_k0.dcd`, 23,405,120,276 bytes,
  10,000 frames. Only frames **9,801–10,000**, one-based inclusive, were selected.
- 95 phosphate-mapped bases plus recovered termini, 2,007 DNA heavy atoms.
- AMD Ryzen 9 9950X, Linux x86-64, Python 3.12.3, NumPy 2.4.3;
  CMake Release build, GNU C++ 14.3.0, LAPACK, BLAS/OMP threads limited to one.
- C++ replaces pose-first periodic-image reconstruction only. DCD reading,
  sequential alignment, extraction and statistics retain the existing Python
  implementation. This is a hybrid native-worker prototype, not a whole-pipeline
  rewrite and not enabled in the application.

## Results

Medians of five runs per engine; order alternated to reduce ordering bias.
Times include process startup, binary-pipe exchanges, and output formatting.
Metadata setup is excluded from these steady-state measurements.

| Measured path, 200 selected frames | Existing | C++ prototype | Speedup |
| --- | ---: | ---: | ---: |
| File-backed flex core, OS cache warm | 157.5 ms | 98.0 ms | 1.61× |
| Memory-resident flex core | 159.7 ms | 95.4 ms | 1.67× |
| Actual flex worker: preview + checkpoints + chunk yields | 269.0 ms | 197.2 ms | 1.36× |

The full-worker measurement calls the actual uncached `calculate_flex` path,
with an isolated checkpoint destination and a progress receiver. It includes
32 preview frames followed by the selected 200-frame chronological pass; preview
statistics remain separate. It exercises two result publications per call.
It excludes HTTP transfer, UI rendering, admission queues, analysis-result cache
hits, and the application's outer process supervisor.

Fresh metadata-table construction took 0.201 s. The explicit memory-resident
sample occupied **7,464,000 bytes**. This allocation is a benchmark control;
the compiled worker itself retains only one request's arrays at a time.

Before the repeated comparisons warmed the selected pages, a separate profiled
Python pass took **4.991 s**, of which **4.661 s (93.4%)** was `pread` time.
This was an initial observed read, not a controlled cold-cache A/B trial.
Do not compare that 4.991 s directly with the native warm-cache times: that
would credit disk caching to compilation. No global cache flushing was performed.

## Correctness and verification

- Maximum final RMSF difference: **1.2887e-13 nm**.
- Maximum accumulated coordinate-sum difference: 4.5475e-13; mean-coordinate
  differences are smaller after division by 200.
- All accumulation arrays checked: phosphate/terminal positions, squared norms,
  normals, base-ring centers/counts, heavy-atom means, and frame counts.
- Full-worker final numeric outputs agree within 1e-10 absolute/relative
  tolerances. Source input sizes and mtimes remain unchanged.
- Ten focused tests pass, including 120 randomized parity cases for wrapped,
  long, mixed-mask, absent-rigid-mask, nonperiodic, and empty inputs, plus
  executable lifecycle and malformed protocol coverage.
- Direct GCC build passes `-Wall -Wextra -Werror`; CMake Release build passes.
  Targeted Ruff checks pass. Repository-wide `just lint` still reports five
  findings in unrelated existing files (`publication_loop_search.py`,
  `test_shared_design_paths.py`, `test_strand_loop_history.py`, and
  `test_workspace_location.py`). Those files were not modified by this task.
- No application behavior changed; no browser/UI speed claim. `main.js` LOC Δ: 0.

Raw timing rows, code/executable fingerprints and selected-data digest are in
`.development-artifacts/compiled-flex-20261130/comparison.json`; initial profile
and its driver are alongside it. Temporary benchmark checkpoint/metadata
folders are removed automatically. No source design, job cache, trajectory, or
simulation configuration was changed, and no structure files were delivered.

## Interpretation

The native executable provides a measurable computation speedup, but only about
72 ms on the full cached 200-frame worker here. This construct is small in atom
count despite its long trajectory. First-read storage latency deserves attention
alongside native arithmetic: a compact DNA-prefix cache or measured read-ahead
could help, but neither was implemented or benchmarked in this task. Scaling to
larger constructs and integrating this prototype into NADOC remain separate work;
these results should not be extrapolated to the full trajectory or other jobs.

Build and rerun instructions: [native worker README](../../native/trajectory_flex/README.md).
