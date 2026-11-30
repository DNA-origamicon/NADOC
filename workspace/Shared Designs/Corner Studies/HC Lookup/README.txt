HC corner lookup study — 45–90 degrees in five-degree increments

Scope
The primary bend directions are 0 and 30 degrees. Additional 60-degree corner
probes test all 30-degree direction increments, a direction-90 hinge case, and
phase/cut dependence. These representative families do not imply automatic
atomic equivalence under 60-degree rotation. Other angles, cuts, sequences and
cross-sections are not universally covered.

Sources and ownership
reviews/ contains native 168-bp 6HB sources cut at bp84, plus the direction-90,
bp70 probe. platform-reviews/ starts from the actual Honeycomb_platform.nadoc
(14 helices, 140 bp, three edge-sharing 6HB units), preserving its original
bundle-create command before adding the native Corner command at bp70.
The original platform file is never rewritten.

Each gzip journal records the public Review Corner Placement command, the
complete unchanged native source history, current/candidate geometry, exact
source/provider/output hashes, screening and independent saved/reopened replay.
Repairs are isolated numerical candidates. They are not part-authoring features
and are not attached to authored parts as atomistic overrides.

Parts/ and Platform Parts/ contain only sources accepted through the mandatory
publication guard and independently audited after reopening. Native sources with
ring piercings or severe contacts are withheld from the clean-part collection;
their repaired candidates remain available in the recorded review journals.
The corresponding *parts-audit.json records published and withheld cases.
Portable exact-design bond-review receipts are retained beside their evidence.

Tables
- table-initial-6hb/: byte-identical historical 120-placement input for initial probes.
- table-6hb/: 126 isolated 6HB donor placements, retained separately for transfer tests.
- table-platform/: 420 expanded candidates, preferring platform donors on equal matches.
Each table contains a lossless numeric-clouds.npz, scan.json provenance manifest,
and sources.json evidence catalog. Source paths are relative to the NADOC repository
root. Keep the review journals with the numeric tables when copying the repository.
The reviewed expanded archive is enabled for the Corner Score endpoint-matching assessment. Normal geometry placement still uses its existing provider and whole-model validation.

Admission and validation
An exact hit requires matching chemical atom identities and a proper rigid
endpoint alignment with maximum residual <= 1e-6 nm. A hit is not acceptance:
assembled contacts, ring piercing, covalent bonds and bridge angles must pass.
The screening envelope is the existing 0.08-nm severe-contact threshold,
0.10–0.20-nm backbone bond lengths and <=20-degree bridge-angle deviations.
No oxDNA or NAMD simulation qualification is claimed. The source catalog has
explicit native-fit/ring-repair origins and zero physical-validation receipts;
future oxDNA evidence must bind the exact placement and its recorded mapping.
Reviews are qualified against their recorded current-worktree provider. A
provider mismatch requires requalification; archived hashes must not be edited.

Reproduction
Use just validate-safe for the scripts below, serially. Existing donors are
retained; compilation checks current provider identity and replay receipts.
  .venv/bin/python -m scripts.prepare_honeycomb_corner_lookup donors
  .venv/bin/python -m scripts.prepare_honeycomb_corner_lookup donors --platform --position 70
  .venv/bin/python -m scripts.prepare_honeycomb_corner_lookup compile
  .venv/bin/python -m scripts.prepare_honeycomb_corner_lookup compile --platform
  .venv/bin/python -m scripts.benchmark_honeycomb_corner_lookup --output LOCAL.json
  .venv/bin/python -m scripts.benchmark_honeycomb_corner_lookup --platform --positions 70 --platform-table --coherent-context --output LOCAL.json
Inspect native publication plots and junction censuses before writing any
exact-design review receipt. scripts.publish_honeycomb_lookup_sources performs
guarded publication; do not write .nadoc snapshots directly.

Detailed timing/coverage evidence and repair plots remain local under
.development-artifacts/hc-corner-lookup/. Timings are warm-process model builds
with cold geometry caches, not cold application opening or end-to-end UI latency.

Coherent donor selection
experiments.honeycomb_context_lookup keeps one complete donor's placements together
when all corner endpoints and atom identities match under the same rigid transform
with a one-to-one seam mapping. Use --coherent-context in the benchmark. This fixes
incompatible combinations at platform 65/70/75 degrees, direction30, and the
60-degree/direction90 probes. Independent pair choice is retained as negative
evidence; complete donor coherence is not a certificate for a different width or
an altered surrounding environment. Whole-model screening remains mandatory.

Published native documents also record generation provenance through the real
File metadata command: NADOC Git HEAD, dirty-worktree status, exact provider/input
hashes and corner parameters. New designs have no assigned Git commit yet; this
is recorded explicitly rather than inventing a commit. Platform copies use native
Save As identity handling, preserving their upstream molecular feature histories.

Publication inventory
21 native 6HB parts and 16 native platform parts pass saved/reopened independent
process audits. Five platform native sources are withheld: 80/30, 85/0, 85/30,
90/0 and 90/30 (corner angle/bend direction, degrees). Their repaired placements
remain isolated in the 42 replayed review journals and experimental tables.
Native Save As preserves complete platform loadout ownership, including portable
revision evidence. Compression timestamps are fixed only in the study publication
wrapper so inspection and publication refer to the same exact document bytes.
