# HC Join corner-status review — December 6, 2026

The pending indicator now shows only **Calculating corners** and a spinner. It
is positioned inside `#canvas-area`, 12 px from its upper-right corner, below
the tool strip and outside the sidebars. It follows sidebar collapse and viewport
resizing without hardcoded sidebar widths. Completion hides a successful status;
structural failures show a compact **Geometry review required** disclosure, with
the actual measurements available on hover or click. Retry is offered only for
execution failures (for example a worker error or timeout), not a deterministic
geometry verdict.

The original warning reproduced on both current workspace inputs. It was caused
by the ordinary lattice crossover atom model, not by unresolved Corner/Join
angles or clashes. The old generic message concealed that distinction.

| Current saved input | Beam intersection | Corner/Join angle connections checked | Failing lattice crossover connections | Example O3′–P–O5′ angle | Maximum Join seam bond |
|---|---:|---:|---:|---|---:|
| `Join Tests/T-shape_HC1.nadoc` | 60° | 97, all pass | 20 | Helix 5 bp 70 → Helix 4 bp 70: 180° | 0.16515 nm |
| `Join Tests/T-shape_HC2.nadoc` | 120° | 109, all pass | 20 | Helix 0 bp 83 → Helix 5 bp 83: 180° | 0.16291 nm |

These counts refer to covalent bridge connections, not duplex corner counts.
The ordinary crossover phosphate linkage is straight: its 180° O3′–P–O5′ angle
differs from the existing 103.6° canonical target by 76.4°, exceeding the existing
20° deviation limit. All 20 failing connections in each model map to ordinary
lattice crossover records. All Corner/Join connection angles pass that screen.

Both whole models have zero detected severe atom contacts (0.08 nm threshold),
zero ring piercings, and backbone bond lengths within 0.100–0.200 nm. The measured
range is approximately 0.13572–0.18639 nm for each. The existing fallback takes
about 23–24 seconds and records no repair events; it does not clear the crossover
angle failures. No chemical relaxation or physical-readiness claim follows from
the contact/bond-length checks.

### Follow-up: angle-only findings are diagnostics

The user challenged the warning and the usefulness of Retry. That challenge is
supported by the implementation: Retry changes no search settings; the repair
routine targets ring piercings, exits immediately for these inputs, and cannot
correct their ordinary crossover angles. Repeating the unchanged job offers no
corrective action.

The 20° cutoff originated as a proposed local fitter/library quality screen.
`experiments/corner_fast_fit.py:component_screen` and the November 28 section of
`docs/corner_cold_load_performance.md` explicitly disclaim physical qualification.
No measured NAMD failure boundary at 20° was found. Other native bridge fitters
use angle deviations as a soft objective; the general atomistic audit does not
apply this universal angle threshold. The historical crossover-catenation note
claiming inevitable division by zero for collinear angles is too strong: the
[NAMD angle-force implementation](https://www.ks.uiuc.edu/Research/namd/doxygen/ComputeAngles_8C_source.html)
explicitly guards small sine values. The installed Dec-2025 source agrees.
This source inspection is not a successful relaxation test of these two models.

The unchanged native reconstruction now finishes as `complete` with scope
`native-structural-v1` when its **only** failed criterion is finite deviation from
the angle envelope and all whole-model/local contact, piercing and backbone
length checks pass. Missing checks and nonfinite geometry remain failures.
This classification occurs before candidate repair. The UI removes the spinner
without a warning or Retry. Detailed angle measurements and the original failed
strict screen remain in the headless response. Export/simulation admission
accepts this scoped native completion rather than blocking on the library angle
target; engine-specific preparation checks still apply.

Strict library/candidate screening and publication are unchanged. Native
completion does not cache an alternative atom model, certify a library handoff,
move atoms, change topology or claim MD readiness. Runtime identity includes the
completion policy, so earlier generic/angle-only warnings are not reused after
backend reload.

### Current HC2 differs from the original diagnosis

Subsequent user-directed investigation covers a newer save with99 fine-routing
operations and118 contacts/2piercings. Native replay attributes the failures and
all84 missing Autostaple crossovers; see [HC2 routing diagnosis](hc2_routing_diagnosis.md).
The108-contact result below remains the measurement of the earlier file hash.

The follow-up browser run captured HC2 SHA256
`ca1e1fa58c59676a13c35eac6d836c4be1eff15b15fb654e6a9257d8513a7aa5`,
now including Seamed Autoscaffold and full Autostaple. The original angle-only
HC2 receipt hashes `63d24f25da7f850736aafeb3a471da547583c710bc4a77b7185359e6a949e7be`.
The newer preserved-geometry validator reports **108 atom clashes and 2 ring
piercings**. This is a separate unresolved structural result, not the 20° angle
criterion, and remains a visible issue. No molecular repair was attempted in
this status-policy change. The first follow-up browser assertion assumed the
older angle-only HC2 and therefore failed: the popup correctly remained. The
subsequent check explicitly expects HC1 completion and HC2 structural failure;
the failure must include contacts/piercings and must not offer ineffective Retry.

## Follow-up validation

[Follow-up receipts](raw/join-corner-advisory-2026-12-06.json) record 35 focused
tests (14 completion policy, 9 background/cache, 7 frontend, 5 native handoff),
the additionally rerun worker-failure test, 2 actual-app cases, and 3 smoke checks.
Scoped Ruff passes. HC1's strict numeric screen is exactly unchanged; only its
completion classification differs. Current HC2 remains blocked for contacts and
piercings. The initial stale-input expectation and subsequent corrected case are
both recorded. Screenshots confirm the actual visible viewer and were pruned
after review: 7 captures, 2,882,938 bytes. Both source hashes remain unchanged;
owned scratch, copied inputs, caches, credentials and servers were removed.
Smoke emitted disposable SQLite cache-lock fallbacks; native geometry remained
available and all console/teardown assertions passed. Both main.js task LOC
deltas are zero. No physical relaxation or new molecular candidate was run.

## Original evidence and validation

[Original measurements and receipts](raw/join-corner-status-2026-12-06.json) contain
the exact source hashes, before/after strict screens, examples and browser bounds.
HC1's current hash differs from the earlier fine-routing benchmark: this review
uses the user's current 60° saved state, not the earlier file snapshot.

The original real-application check reopened exact input copies through the native library API
and restores the actual visible viewer. Both cases pass pending-spinner checks,
open/collapsed-sidebar layout, 1280 px resizing, expanded failure details and
geometry-derived framing. Their strict numerical verdicts matched the baseline
exactly. Screenshots were inspected; no uncaught browser exceptions occurred.
The browser exercise reopens saved Join results; it does not repeat mouse picking
and Join Apply. Existing Apply/handoff and native fallback regressions cover the
unchanged pipeline.

Focused checks: six frontend status tests; four diagnostic tests; nine background
worker/cache tests; five native handoff/fallback tests. Scoped Ruff passes.
The three console-error, Close Session and assembly-exit smoke checks also pass.
One disposable display-cache write reported SQLite locking during smoke; the
existing fallback retained geometry and all assertions passed.
Both `main.js` task LOC deltas are zero. Sources remain unchanged. Temporary input
copies, workspace state, caches, credentials and owned servers are removed by the
failure-safe runners; reviewed screenshots are pruned after inspection.

Reproduce the read-only baseline/diagnosis under the serial validation guard:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  bash scripts/validation_guard.sh .venv/bin/python -m scripts.inspect_join_corner_status \
  '.nadoc-workspace/Join Tests/T-shape_HC1.nadoc' \
  '.nadoc-workspace/Join Tests/T-shape_HC2.nadoc' \
  --output .development-artifacts/corner-status-new/diagnosis.json

OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  bash scripts/validation_guard.sh .venv/bin/python -m scripts.run_corner_status_e2e \
  --sources '.nadoc-workspace/Join Tests/T-shape_HC1.nadoc' \
  '.nadoc-workspace/Join Tests/T-shape_HC2.nadoc' \
  --expected-statuses complete issues \
  --output .development-artifacts/corner-status-new/browser
```

Use fresh output paths. `--native-only` skips the background pipeline when only
the native atom diagnostics are needed. No authored review part is published.
