Corner-aware Autoscaffold review — 2026-11-28

Open HC 6HB - 60deg - scaffold routed.nadoc in NADOC.
The recorded process is Bundle, Make Cluster, Corner, Auto-scaffold (seamed).
The bundle has six HC helices, initially 168 bp long, with a 60-degree corner
at bp84 in bend direction 0. The corner creates the twelve arm segments.

The final result has one scaffold instead of six, with 18 ordinary scaffold
crossovers and all 12 original scaffold/staple corner bridges preserved.
Routing adds 166 occupied scaffold sites at the free ends; original occupied
sites and corner endpoint coordinates are preserved. Crossovers are excluded
within three bp of every corner endpoint and cannot cross between arm frames.

To compare routing, inspect F3 (Corner) and F4 (Auto-scaffold) in the Feature Log.
The saved part was published through the agent structure guard, reopened and
independently replayed. All 2160 realized backbone bonds were measured; none
exceeded the existing 1.2 nm Full-view review envelope. The high forced-junction
fraction comes from the intentional Corner bridges and has a documented review.

This file is for scaffold-routing review. The six original staple precursors
remain; Autostaple has not been changed. No sequence optimization or physical
simulation validation is claimed. Development evidence is kept locally under
.development-artifacts/corner-scaffold/review/ in the source checkout.

Additional molecular screen (completed after publication): routing passes, but
background atomistic validation reports severe contacts and backbone bond-length
issues (0.1357–0.3220 nm), with no detected ring piercing. This is a different
measurement from the 1.2 nm Full O5' endpoint review above. The app correctly
shows a geometry-review notice. Do not interpret the routing pass as a complete
molecular-geometry pass. Native placements were not changed to clear this screen.
