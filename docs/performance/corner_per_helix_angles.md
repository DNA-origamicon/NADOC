# Per-helix Corner library: all-angle qualification

Completed all **25 angles from 30° through 150° in 5° increments**, for square
lattice, bend direction 0°, BP phase 0. Inputs use 320-bp duplexes with the plane
at BP160, preserving the pilot's phase while leaving material past high-angle
tip clearance. This is an angle sweep at one phase/direction, not exhaustive
incoming–outgoing phase-pair coverage or honeycomb qualification.

**17 angles qualified**, contributing 76 additional conformations. Each passes
isolated-template and whole-model clash/piercing checks and strict bond/angle
checks on the 3×6 target, 2×6 and 4×6 transfers, and 2×2 and 4×4 controls. All 17 donor
solves and all generated library-placement arrays reproduced exactly
(maximum coordinate difference 0 nm). No regressions were detected.

**Eight donor solves remained unresolved** under the unchanged bounded repair
budget; no extension was exported or admitted for these angles:

| Angle | Remaining clashes | Remaining piercings |
| --- | ---: | ---: |
|40°|0|1|
|85°|1|1|
|90°|0|2|
|110°|0|4|
|120°|0|4|
|125°|0|4|
|135°|0|12|
|145°|2|7|

These are bounded-solver failures, not claims that no valid solution exists.
The original library remains the only available shard at excluded angles.

## Why 3×8 still needs fallback

The pilot learns new configurations from 3×6. At all 17 qualified angles:

- 3×6 improves 12/18→18/18 matches.
- 2×6 improves 8/12→12/12; 4×6 improves 16/24→24/24.
- 3×8 improves 12/24→18/24, leaving the same six outer joins uncovered.

Adding rows repeats transverse offsets already present in the donor. Widening
across the bend adds farther offsets and new two-sided intersection/endpoint
configurations. Sweeping the angle does not enumerate those missing phase pairs.

Every covered 3×8 join passes its isolated checks. Every remaining whole-model
clash or piercing touches an uncovered join. This supports a missing-coverage
explanation; it does not guarantee that solving those joins independently will
clear their neighboring interactions. Their solutions still need whole-model
qualification. The next expansion should learn these missing configurations,
then transfer them to a fresh wider context.

## Review and reproduction

Evidence: `.development-artifacts/corner-per-helix-all-angles/`.

- `coverage.png` / `coverage.pdf`: angle-by-context coverage and validation map.
- `REVIEW.md`, `review.json`: all outcomes, including exclusions and fallbacks.
- `fallback-classification.json`: defects touching uncovered versus covered joins.
- `a*/inputs/`: native recorded inputs with independent history proofs.
- `a*/report.json`, `*-audit.json`: solver outcomes and exact affected atoms,
  bonds and rings; `coordinates.npz` and solved atoms retain numeric evidence.
- `a*/donor-replay.json`: independent successful donor-solve replay.
- `a*/complete.json`: immutable file receipts for each completed angle.
- `review-replacement-files/`: 17 qualified replacement shards plus a proposed
  full manifest. This is not a standalone complete library and is **not enabled**.

The proposed manifest preserves the remaining 33 original shards. New class
labels are assigned globally unique IDs without changing numeric coordinates,
ordered atom identities, or matching rules. The original production manifest
was checked unchanged. User review remains required before enabling anything.

One command now prepares a fresh campaign, runs bounded workers, resumes sealed
angles, regenerates successful donors and placements, and creates review output:

```bash
uv run python -m scripts.run_corner_per_helix_angle_workers \
  --root .development-artifacts/corner-per-helix-angles-new --workers 4
```

Use the same command to resume with unchanged code and inputs. Use a new root
after implementation changes. The completed run retains its original code
archive and worker snapshot; later CLI preparation/reporting improvements do
not replace that frozen evidence. Numerical threads are limited per worker;
the campaign remains within the existing 8 GiB validation scope. Earlier serial
checkpoints 30°/35° were preserved, including their numerical thread profiles.

Four focused tests pass, covering failure visibility, package admission,
noncolliding class labels, and preparation without geometry execution. Scoped
Ruff checks pass. The coverage chart was visually inspected. Parallel timing
measurements are retained for diagnosis but are not controlled speed benchmarks.
Normal preview, rebuild, Apply and production-library files are unchanged.
