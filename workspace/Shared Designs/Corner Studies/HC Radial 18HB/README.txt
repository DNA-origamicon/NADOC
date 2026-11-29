Radial 18HB corner transfer test — November 28, 2026

Construction and delivery
The cross-section and cell order match the established workspace/18hb.nadoc and
tests.conftest.EIGHTEEN_HB_CELLS: three six-helix rings. Native bundle length is
168 bp, matching the earlier 6HB lookup study. All authoring uses native Create
Bundle, Make Cluster and Corner operations; generation provenance is added through
the real File metadata command. These are geometric test bundles.

Parts/ contains native 60-degree corners at directions 0 and 30 degrees, cut bp84.
Both have complete saved/reopened independent process audits in parts-audit.json.
Their native atomistic geometry passes contact, ring, bond and bridge-angle screens.
The two public review journals were saved/reopened and independently replayed;
no repairs were needed. Bond-review receipts account for all 36 reciprocal Corner
seams, visible helix pairs 0–18 through 17–35. No atomic override is attached.

Existing-library transfer
Tested 45, 60 and 90 degree corners, both bend directions, at cuts bp84 and bp70.
The original HC tables were not changed and the new radial donors were not used
as lookup inputs. The expanded 420-placement platform table provides:
- bp84: 10/18 exact seam matches at direction0; 12/18 at direction30, at all three
  angles. Incomplete models are refused; there is no full lookup pass here.
- bp70: 18/18 at both directions and all three angles. All six complete models
  pass contact/ring/bond/bridge-angle screening with minimizers disabled.

Motifs at 60 degrees
The ring groups use visible incoming-arm labels 0–5, 6–11 and 12–17.
Cut  Direction  Exact seams per ring  Coherent whole 6HBs  Best disjoint 2HBs/ring
84   0          4 / 4 / 2             0 / 3               2 / 2 / 1
84   30         3 / 6 / 3             1 / 3               1 / 3 / 1
70   0          6 / 6 / 6             1 / 3               2 / 2 / 3
70   30         6 / 6 / 6             3 / 3               3 / 3 / 3

Coherent means distinct donor seams with the same source and proper rigid transform.
For two-helix units, both alternating partitions into three adjacent pairs around
each six-helix ring were considered; counts use the better partition for each ring.
These endpoint/topology matches do not imply coordinates identical to the native
radial solver or a certificate independent of surrounding geometry. Whole-model
acceptance was tested for the complete bp70 models, not the incomplete bp84 cases.

Starting points and limitations
At bp84, the 14 unmatched seams across the two 60-degree directions were searched
with 0–8 bp inward retreat at each duplex tip (1,134 endpoint combinations).
No additional exact match or seed within 0.05 nm maximum anchor error and 5 degrees
phase error was found. Retreat proposals are read-only; no endpoints were edited.
Larger-error seeds may still help a solver, but convergence improvements were not
measured. The 6HB-only table has no bp70 matches; the platform donors supply them.

Native 90-degree direction0 fails the ring screen at both cuts; native bp70
90-degree direction30 has ring piercing and a severe contact. Existing lookup
placements pass both bp70 cases with native defects. These candidates remain
isolated: no production geometry, export or simulation provider was changed.
No oxDNA/NAMD qualification is claimed.

Median bp70 construction: native 8.15 s, lookup 2.58 s (3.15x). Lookup screening
adds 3.86 s. Warm Python process, cold geometry caches; startup and UI excluded.
This is not a five-second cold-start result.

Reproduction
Use just validate-safe serially with:
  .venv/bin/python -m scripts.benchmark_honeycomb_corner_lookup --radial-18 --angles 45 60 90 --directions 0 30 --positions 84 --platform-table --coherent-context --output LOCAL.json
Repeat with --positions 70 for the phase-matched platform transfer.
  .venv/bin/python -m scripts.analyze_radial_honeycomb_motifs
  .venv/bin/python -m scripts.summarize_radial_honeycomb
For native review examples use scripts.prepare_honeycomb_corner_lookup donors
--radial-18 --angles 60 --directions 0 30 --position 84. Guarded publication uses
scripts.publish_honeycomb_lookup_sources with --radial-18, after visual/bond review.
Local numerical results, CSV and cross-section coverage figure are retained under
.development-artifacts/hc-radial-18/. Source and table hashes bind each experiment.
