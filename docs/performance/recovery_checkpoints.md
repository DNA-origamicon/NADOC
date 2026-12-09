# Optional part-history recovery checkpoints

Implemented December 8, 2026. Recovery bodies accelerate navigation; the recipe
root, portable inputs, and ordered feature commands remain authoritative.
Independent construction verification always executes the recorded inputs and
never accepts a checkpoint as proof.

## Policy

- `NADOC_RECOVERY_CACHE_BYTES` configures retained encoded recovery bytes per
  document/rebuild. Default: **8,000,000 decimal bytes**. Zero disables optional
  recovery storage. This is an eviction threshold, not a design-admission limit.
- A full checkpoint row, including any routing-child differences, is an eviction
  unit. Keep the newest checkpoint first, then checkpoints with the largest
  measured reconstruction cost during regeneration, then more recent rows.
  Oversized rows are omitted. Copy-on-write eviction preserves undo states and
  other loadouts. All command rows, parameters, inputs and identities survive.
- Recipes of up to eight rows retain detailed recovery when space permits.
  Longer native regeneration/prefix verification emits checkpoints after about
  100 ms of accumulated execution work, after 16 payload-bearing rows, or at the
  final payload-bearing row. This is a scheduling target, not a latency promise.
  Long routing groups retain commands instead of encoding every child diff.
- Navigation can load the nearest retained POST checkpoint and replay its suffix.
  Partial routing groups never use their full-group POST as a child checkpoint.
  Corrupt/unusable recovery falls back to native replay. Numerical suffixes still
  use the supervised navigation worker; this change does not run arbitrary
  numerical work synchronously in a navigation request.
- A browser response explicitly marked evicted cannot refill its bodies from an
  older client cache. Missing routing differences similarly remain evicted.
- Rootless/unsupported histories and the parked named-group recovery contract
  retain their existing required bodies. They are not automatically certified,
  migrated or stripped. This policy changes disposable native recipe caches,
  not legacy recovery that may be the only available historical representation.

Encoded storage, decoded memory and execution are separate concerns. The old
cumulative `RecoveryBudget.charge()` failure is gone; charging records encoding
work only. Retained-storage inspection still validates shapes/counts and accepts
an explicit transport allowance when a caller needs one. Existing worker input,
output, deadline, cancellation, structural and publication checks remain. The
cache limit is neither an RSS cap nor a promise that arbitrary documents fit a
worker. No document-wide feature limit was removed.

## Measurements and default

Evidence: `.development-artifacts/recovery-checkpoints-20261208/`. Runs were
serial, one numerical thread, inside a 2 GiB memory / zero-swap systemd scope,
with the user's exception to HC3's validation lock. HC3 was active; these are
workstation observations, not isolated latency guarantees.

Nvidia's complete corrected native reconstruction executed **229 commands / 79
feature rows in 10.69 s**, including 10.37 s in command execution. It retained
**19 checkpoints / 5,134,188 encoded bytes**, with zero orphan skips. JSON reopen
followed by backend tip restoration took **52 ms**. Peak process RSS was
**411,376 KiB (about 402 MiB)**. Existing Nvidia files and active sessions were
not replaced or republished.

| Retention allowance | Retained bytes | Checkpoints |
| --- | ---: | ---: |
| 0 | 0 | 0 |
| 1 MB | 992,692 | 3 |
| 2 MB | 1,989,520 | 7 |
| 4 MB | 3,997,380 | 12 |
| 8 MB | 5,134,188 | 19 |
| 16 MB | 5,134,188 | 19 |

This sweep compacts the checkpoints selected during one replay; it is not six
independent solver runs or a measurement of every possible navigation position.
It supports retaining the existing 8 MB storage default for this workload,
without claiming a universal optimum. Previously that same number incorrectly
limited *all bytes encoded across execution*, and stopped Nvidia at command 102.

Median snapshot timings (three encodes/decodes per model, separate scaling run):

| Native model | Encoded snapshot | Encode | Decode |
| --- | ---: | ---: | ---: |
| 2×8, 32 bp | 2,952 B | 0.18 ms | 0.36 ms |
| 2×8, 128 bp | 2,960 B | 0.20 ms | 0.61 ms |
| 2×8, 512 bp | 2,964 B | 0.14 ms | 0.34 ms |
| 8×8, 128 bp | 6,080 B | 0.34 ms | 1.15 ms |
| 32×8, 128 bp | 18,020 B | 2.43 ms | 11.36 ms |
| Nvidia, 120 helices / 329 strands | 292,092 B | 9.39 ms | 30.05 ms |

Length alone barely changes a straight bundle's snapshot because domains are
stored as ranges. Object counts, curves and other stored authoring data matter
more than nucleotide count alone. Four reopened Nvidia document copies took
0.249 s to parse and their four encoded checkpoints occupied 1,168,368 bytes.
The measured incremental RSS was allocator-dependent (previous fixtures had
already allocated reusable arenas); do not use it as a per-document RAM estimate.
This experiment excludes viewport geometry/rendering and concurrent server work.

Reproduce on a locally available source (metrics only; no authored output):

```bash
scripts/validation_guard.sh env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=. \
  .venv/bin/python scripts/benchmark_recovery_checkpoints.py \
  --source /path/to/source.nadoc --report .development-artifacts/recovery-benchmark.json
```

Use `--snapshots-only` for serialization/model-scaling checks without replaying
the supplied source. Configure `NADOC_DISPLAY_CACHE_DIR` to disposable development
storage for benchmark runs. The source hash is recorded by the script.

## Validation

Focused coverage includes native edit/repair/append, sparse checkpoints,
oversized individual rows, nested routing differences, prefix regeneration,
reopen/seek/revert/undo, corrupt-cache fallback, independent proof, legacy
preservation, immutable sealing, imports and group/extension recording.
The final affected-contract pass had 482 passing tests and one obsolete fixture
failure; that fixture was corrected to use supported native inputs and its full
file subsequently passed within the 228-test recording/navigation pass. No test
failure remains in these selected cache contracts. Frontend: 18 focused tests.
Browser: one isolated Chromium workflow with `NADOC_RECOVERY_CACHE_BYTES=0`
passed (18 s including startup), proving empty-state/back-to-tip navigation and
client eviction preservation. Test parts, project history, display-cache files,
reports and temporary workspace were checked and cleaned. `main.js` delta: 0.

An initially overbroad selection also ran `test_publication_recovery.py`, which
concerns recovering literature staple sequences, not history caches. Its
`test_derive_only_existing_drawn_route_without_counting_as_table_evidence` failed;
that unrelated implementation was not changed. No broad-suite pass is claimed.

## Design references

- [Akka snapshot retention](https://doc.akka.io/libraries/akka-core/current/typed/persistence-snapshot.html): bounded checkpoints plus subsequent event replay.
- [Microsoft event sourcing guidance](https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing): snapshot frequency balances storage and reconstruction time.
- [GIMP undo configuration](https://www.gimp.org/man/gimprc.html): configurable memory retention rather than a universal byte threshold. NADOC preserves the full construction log even when its optional recovery bytes are evicted.
