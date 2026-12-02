# Experimental MagicDNA simple-bundle interchange

This is an experimental developer bridge. Straight-bundle checks below passed;
the curved native batch workflow remains incomplete and caused desktop
interference. See [current status](magicdna_headless.md).

The initial command-line bridge supports a honeycomb six-helix ring and a contiguous
3×6 (or 6×3) square bundle. It transfers directed scaffold/staple routing through
caDNAno v2 JSON and constructs NADOC parts with real, independently replayable
editor operations. It is not a general MagicDNA `.mat` importer or a 3D pose bridge.

## Local MagicDNA version

Use `/home/joshua/Applications/MagicDNA2`, extracted editable source from the
[authors' free-form release linked in their README](https://github.com/cmhuang2011/MagicDNA).
The existing GitHub clone already contains free-form/MagicDNA 2 code; its main GUI,
`InitialGUI`, `freeformcurve`, and `hyperbundle` match the package before local fixes.
The [2023 paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC10371015/) identifies the
free-form upgrade as MagicDNA 2.0. The package's app manifest says **1.0.1**: this is installer metadata, not a reliable
MagicDNA generation identifier. The original Git checkout is retained separately.

The official `.mlappinstall` SHA-256 is
`3c9035225bd495d923d609c6788511855d19f3f7db411652ecbc6cca5fbf16fb`.
The free-form package disables two hard-coded blocks still active in GitHub's
`functions/FFCurve.m`; use the extracted package source for further work.

The local launcher `Applications/MagicDNA-local/launch-from-wsl.sh` now selects
`MagicDNA2`. MATLAB R2020a, Bioinformatics Toolbox, and Statistics and Machine
Learning Toolbox are activated and working. Source files remain editable for
breakpoints/debugging. The package omits `Previous Mechanism/Hinge.mat`, which its
`main.m` opens on startup; the matching existing GitHub example was copied there.

Apply the reproducible local source patches after extracting a fresh package:

```sh
python3 -m tools.magicdna.prepare_matlab /path/to/MagicDNA2
```

The patcher checks exact source anchors and preserves line endings. It adds optional
file arguments, a routing-only parser mode that avoids random sequence assignment,
and headless export colors. It also fixes a verified upstream bug in both scaffold
compilers: at a crossover, the predecessor bp was overwritten with the current bp
before the pointer was written, producing nonreciprocal caDNAno routing. No geometric
constants or molecular coordinate algorithms were changed.

## Native curved test designs

For unattended native construction, save/reopen and independent recipe replay of
curved 6HB and 3×6 designs, see [the free-form development loop](magicdna_headless.md).
This is separate from the bounded straight-bundle NADOC importer below.

## Commands

Run from the NADOC repository using `.venv/bin/python`:

```sh
# Export a new directory containing routing.json, source.nadoc, manifest.json.
.venv/bin/python -m tools.magicdna export source.nadoc new-package

# Validate before passing a routing file to the MATLAB helper.
.venv/bin/python -m tools.magicdna validate new-package/routing.json --lattice HONEYCOMB

# Import a standalone MagicDNA caDNAno file (explicit lattice required).
.venv/bin/python -m tools.magicdna import designHC.json imported.nadoc --lattice HONEYCOMB

# Reconstruct MagicDNA's returned JSON, retaining the original upstream process.
.venv/bin/python -m tools.magicdna reimport new-package returnedHC.json returned.nadoc

# Restore the exact original part, including its sequences, from an unchanged package.
.venv/bin/python -m tools.magicdna restore new-package restored.nadoc
```

Use `SQUARE` and the native `SQ.json` output for 3×6 square bundles. Importing a
package's `routing.json` as a standalone file is refused: use `restore` or `reimport`
to retain its upstream history. Reimport currently requires unchanged routing;
edits need a future recorded reconciliation path, rather than discarding history.
`restore` verifies the source hash and routing graph before returning the original.

In MATLAB, with the patched MagicDNA source and NADOC helper on the path:

```matlab
cd('path/to/MagicDNA2'); addpath(genpath(pwd));
addpath('path/to/NADOC/tools/magicdna/matlab');
[model, parsed, report] = nadoc_magicdna_bundle('path/to/new-package/routing.json', 'HONEYCOMB');
model.ExportJSON('returned', 'path/to/new-output-directory');
```

This constructs native `BundleCylinderHC`/`BundleCylinderSQ`, `jsonObject`, and
`hyperbundle` objects, then invokes native routing compilers and `ExportJSON`.
For the native source regression, call
`verify_nadoc_bundle(sourceFile, lattice, newOutputDirectory)`. It runs the same
native compiler/exporter and asserts exact scaffold, staple, insertion, and deletion
arrays against the input, ignoring only empty padding.

The exporter writes both HC and SQ files; use only the one matching the actual
lattice. This helper is an explicit API, not a new MagicDNA GUI menu or a complete
saved-project loader. Occupied bp indices must be ≥1 for the native MATLAB compiler.
It preserves source indices after satisfying the bundle constructor's origin padding.

## Scope and fidelity

- One linear scaffold; linear staples; canonical equal-bp crossovers; no forced
  ligation substitutions. Circular molecules, noncanonical junctions, arbitrary
  footprints, overhang/extension features, and posed/deformed bundles are refused.
- Single-base insertion/deletion encodings are accepted. More complex insertions
  are refused. Editing indels after assigning sequences can invalidate sequence
  lengths; export refuses that state until sequences are reassigned. The end-to-end MATLAB examples currently have no indels.
- caDNAno carries no arbitrary bundle pose or assigned sequences. Each editor uses
  its own native geometry: NADOC uses 0.334 nm rise and 2.25 nm lattice spacing,
  whereas this MagicDNA source uses 0.34 nm and 2.5 nm. Exact routing agreement does
  **not** mean atom-coordinate agreement.
- Original sequences, poses, and construction history remain authoritative in the
  source sidecar. A reconstructed raw import has unassigned sequences. No random
  DNA sequence is silently substituted.
- NADOC imports use `helix-add-at-cell`, `strand-add`, `crossover-place`, and
  `loop-skip-insert`, retain exact input bytes, and embed a known upstream document
  with its complete history. Publication goes through `agent_structure_guard`.
- This first bridge is CLI/MATLAB only; no frontend implementation was changed.

## Verified examples

Portable files are in `workspace/Shared Designs/MagicDNA/simple-bundles-v1/`.
`6hb/` and `3x6/` contain the original packages and native MagicDNA exports;
`6hb-returned.nadoc` and `3x6-returned.nadoc` are reconstructed native exports.
The source fixtures use **synthetic repeating test sequences**, not experimental
sequence designs. Returned files deliberately have unassigned sequences.

| Bundle | Scaffold / staples | Nucleotides | Replayed import commands |
|---|---:|---:|---:|
| Honeycomb 6HB | 1 / 14 | 1,134 | 121 |
| Square 3×6 | 1 / 41 | 4,032 | 388 |

Both were parsed into native MagicDNA objects and recompiled/exported in Windows
MATLAB R2020a. Independent comparisons matched every directed occupied site, edge,
and indel mark; native parser walks also matched. Saved/reopened NADOC imports
passed independent replay and bond review: zero forced ligations, zero missing
bonds, zero backbone bonds longer than the 1.2 nm review threshold. This is an
interchange check, not simulation or experimental certification.

Local detailed reports and MATLAB logs are retained under
`.development-artifacts/magicdna-converter/`; installation/version evidence is under
`.development-artifacts/magicdna-setup/`. MATLAB's legacy JavaFrame and WSL UNC
change-notification warnings remain, but the tested GUI and routing exports work.

Focused validation completed: 14 Python cases (including two indel cases rerun
after correcting their initially sequenced fixture), two isolated Chromium app
checks, native MATLAB exact-array regression for both lattices, and Ruff checks.
Both returned parts were visually inspected. Browser copies/project stores and
review screenshots were removed; shared-file hashes remained unchanged in the
final isolated check. No broad regression suite or scientific simulation was run.

## Join/Corner source audit — November 27, 2026

Read-only audit of the installed authors' free-form source; MATLAB was not run.
The relevant construction stages are distinct:

- `functions/FFCurve.m:1079` (`CalCurveLocal`) transports bundle orientation,
  calculates complementary edge gradients, and adjusts axial register using
  lattice periods (21 for HC, 32 for SQ). Its gradient calculation uses
  0.34 nm rise and 2.5 nm spacing. These are MagicDNA's parameters, not permission
  to change NADOC's constants. This routine rejects branched line models; general
  assembly connectivity is a separate stage.
- `class/hyperbundle.m:6145` constructs exposed side and paired terminal sites.
  `SortDist` at line 7651 respects requested adjacency/counts, endpoint-type
  restrictions and manually reserved sites, then ranks distances without reusing
  sites. This is not simply nearest-neighbour ligation of arbitrary termini.
- `functions/GUIAsignSSInfo3.m:383` displays the sum of the two endpoint ssDNA
  contributions. Its export at line 649 stores original and adjusted endpoint
  addresses plus bundle-end shifts. That differs from NADOC's added connector
  domain, whose entire nucleotide count is bounded per directed bridge.
- `functions/SearchStap.m:67` calls `ConnectStapleIf_0ntOnScaf` after initial
  staple routing. `class/hyperbundle.m:5750` checks whether staple termini's
  complementary scaffold addresses are consecutive in scaffold routing, excludes
  scaffold boundaries, and merges staples in directed order. A later variant
  operates on `StapList3`. The operation is route-driven; matching face normals
  or geometric proximity alone does not authorize staple merging.

Corner already preserves source strand ownership and directed traversal through
its cut, with explicit scaffold and staple seam records. Independently beveled
bundles lack that original cross-interface route. Unification should share end
selection, directed connection planning, nucleotide accounting and validation,
while distinguishing flexible scaffold bridges from an end-to-end seam with
staple continuity. Corner's approved molecular provider is explicitly restricted
to Corner-owned history; assigning a Corner-like ID to a Join is not valid reuse.

On November 28 the user authorized bounded terminal adjustments and local
rerouting. Join now offers a separate end-to-end method: integer terminal edits
within user bounds, preserved requested poses, and directed scaffold and staple
bridges. This is informed by MagicDNA's terminal adaptation, not a literal port
of its lattice-register/zero-nt staple-fusion algorithm. NADOC retains its native
phase and flexible placement providers; all four bridges obey the chosen nt
bounds. See [Join behavior and scope](cluster_join.md). Curved MagicDNA export
is not established by this implementation.

Audited local SHA-256 values (the installed source includes the documented local
interchange patches):

| File | SHA-256 |
|---|---|
| `class/hyperbundle.m` | `a58d5da79e0081da599517150af6f5886430fecd38c7557eb1d6af664ef5be12` |
| `functions/FFCurve.m` | `895f54e8c7fd06a0927ce37f79ab2175da785a55a403724e2b2a98c965ddf029` |
| `functions/SearchStap.m` | `46e042d9dda4ac928d2f78ca0a08c88bddbe6502a47da67f75c0852d6a77b4c6` |
| `functions/GUIAsignSSInfo3.m` | `1ae4b49dcbeb8e9fec4efb70bdcac0eb8e45753ff91baf34366b0db8eb7fff54` |

## Whole-face Join follow-up — November 28, 2026

The user authorized Corner-style end-to-end construction and compatible terminal
staple fusion before autoscaffold routing. The new `corner` method establishes a
complete polarity-compatible face correspondence, joins scaffold and staple paths
with explicit inline seam inserts, and minimizes insert count over bounded terminal
choices. Defaults are 0–8 nt; zero inserts are admitted when native screening passes.
The previous `end_to_end` method remains available for paired flexible construction
and exact replay. This shares Corner topology conventions and its native screening
helper, not its separately approved molecular fitting provider. Special guards for
already autoscaffolded bundles and curved export qualification remain deferred.

Read-only MAT inspection found per-end clearance settings of 0/1 in the supplied
FiveStarKnot example and 0/3 in CupidHeart. These are endpoint contributions, not
measured final bridge lengths or evidence of mechanical rigidity. MATLAB was not run.

Follow-on seamless autoscaffold currently attempts to rewrite these inline seams.
The existing routing-integrity guard rejects that operation atomically and retains
the joined design. A successful Join → seamless-autoscaffold workflow requires
seam-preserving router integration; this change does not provide it. Tests cover
that rejection and document preservation, not successful downstream autorouting.
