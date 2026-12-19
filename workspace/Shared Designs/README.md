# Shared Designs

Open **Library → This computer → Shared Designs**. The needle variants and rail prototype are in **Torque Needle**. Standalone wheels are in **bike wheel**. A normal
clone/pull of NADOC includes the committed designs and portable dependencies.

| Design | Saved document / status |
| --- | --- |
| Bike wheel | [Original wheel](bike%20wheel/Bike%20wheel%20-%20p8064.nadoc) · 30.62 nm mean rim radius, eight crossed swept spokes and a solid 4×4 shaft. The current routing uses 7,922 scaffold nt and 206 staples (23–60 nt). |
| Bike wheel (wide hub) | [Wide hub p8064](bike%20wheel/Bike%20wheel%20-%20wide%20hub%20p8064.nadoc) · Experimental shaft alignment variant with 63 bp between spoke attachment levels. One 8,064 nt scaffold and 209 staples (21–55 nt). |
| Bike wheel (shortened spokes) | [Spoke contraction 8032](bike%20wheel/Bike%20wheel%20-%20spoke%20contraction%208032.nadoc) · Experimental wide hub with one extra skip per spoke helix at bp 50 and unchanged bridge lengths. Uses the first 8,032 nt of p8064 and 209 staples (21–55 nt). The remaining 32 nt are outside the model. |
| Bike wheel (combined prestrain) | [Combined prestrain 7983](bike%20wheel/Bike%20wheel%20-%20combined%20prestrain%207983.nadoc) · Same spoke skips plus a 1 nt reduction in 98 of the 128 ssDNA bridges. Uses the first 7,983 nt of p8064 and 209 staples (20–55 nt). The remaining 81 nt are outside the model. |
| Shallow departure | [15° rail example](Torque%20Needle/Shallow%20departure%20-%2015%20degree%20rail.nadoc) · 4×4 rail on a 30° Revolute arc of radius 320 nm. Edit feature 3 to inspect the depth-two Join at bp 256. All three features replay. Unrouted. |
| Torque needle (zero depth) | [Routed surface joins](Torque%20Needle/Torque%20needle%20-%20zero%20depth.nadoc) · Two zero-depth rail joins, two trusses and eight swept spokes with zero depth at both ends. The bevel tip retains its whole-face attachment. One seeded random scaffold of 15,742 nt including inserts, 420 staples of 18–54 nt, 27 recorded features. The 202 forced records cover 2.66% of all intervals and 46.67% of interhelix intervals. No displayed backbone intervals exceeded 1.2 nm. Mechanical and steric validation pending. |
| Torque needle (junction-aware routing) | [Swept wheel with revised staple routing](Torque%20Needle/Torque%20needle%20-%20swept%20junctions.nadoc) · 32 recorded features. After loop and skip corrections, the design has a 15,184 nt scaffold, six wheel seams and 407 staples of 21–56 nt. The recorded steps include seeded random scaffold assignment, a manual sequence edit and T assignment to unpaired DNA. For mechanical review only. |
| Torque needle (routed crossed spokes) | [Swept wheel with staples](Torque%20Needle/Torque%20needle%20-%20swept%20routed.nadoc) · 25 recorded features. One 15,493 nt scaffold and 456 staples of 16–55 nt, including six wheel seam bridges. Repeated p8064 supplies the scaffold domains. The 299 unpaired staple bases and 38 junction inserts remain N. For mechanical review only. Torque testing pending. |
| Torque needle (crossed spokes) | [Swept spokes and solid 4×4 shaft](Torque%20Needle/Torque%20needle%20-%20swept%20spokes.nadoc) · Eight 2×2 Sweep Braces form four over-under pairs. Each pair spans opposite edges of a shaft face and attaches to the rim at ±18.75° from the face centerline. Closest sampled helix axes within a pair are 3.91 nm apart. The 2×3 wheel has a mean radius of 30.62 nm. The 2×3 rails retain their separated diagonals and 250.4 nm reach. One scaffold uses 15,477 domain bases plus 16 corner inserts = 15,493 nt. The 24 recorded features include two seamed scaffold routing operations. Review spoke O3′–P distances (0.104–0.214 nm) and sweep strain. Staple finishing, sequence assignment and torque testing pending. |
| Torque needle (solid shaft) | [2×3 wheel and solid 6×6 shaft](Torque%20Needle/Torque%20needle%20-%202x3%20solid%20shaft.nadoc) · 30.62 nm mean rim radius, 250.4 nm center to tip. Eight straight 2×2 spokes in four uncrossed pairs alternate between two levels around the solid shaft. Closest spoke axes are 2.196 nm apart near the shaft (2.25 nm nominal spacing). 2×3 rails with separated diagonals and an 11.8° corner. One scaffold uses 16,021 domain bases plus 16 corner inserts = 16,037 nt. All 23 features replay with off-center Revolute Brace and stationary Corner Join support. Review spoke O3′–P distances (0.095–0.249 nm) and tight spacing before simulation. Staple finishing, sequences and torque testing pending. |
| Torque needle (thicker wheel) | [2×4 wheel and 2×3 rails](Torque%20Needle/Torque%20needle%20-%202x4%20wheel%202x3%20rails.nadoc) · 250.4 nm from shaft center to the outermost occupied duplex axis. Square lattice with a 30.62 nm mean rim radius, two radial layers and four axial layers. Eight 2×2 spokes on two levels connect to a hollow 6×4 shaft. Two separated 2×2 diagonals brace the rails, which meet at an 11.8° corner. One scaffold uses 16,076 domain bases plus 16 corner inserts = 16,092 nt, leaving 36 of 16,128. All 23 features replay with off-center Revolute Brace support (±0.079 nm shaft corrections) and stationary Corner Join. Review spoke O3′–P distances (0.090–0.250 nm) and corner compliance. Staple finishing, sequences and torque testing pending. |
| Torque needle (maximum reach explored) | [Extended corner, 2×8064 budget](Torque%20Needle/Torque%20needle%20-%20extended%20corner%202x8064.nadoc) · 501.4 nm from shaft center to the outermost occupied duplex axis. 6×1 rim at 18.71 nm radius, 4×4 shaft, eight spokes and 2×2 rails with two staggered diagonals. F19–20 bevel both ends, F21 prepares the routes, F22 closes the 3.71° tip and F23 routes one scaffold. 16,108 domain bases plus 14 tip inserts = 16,122 nt. F24 records a dimension change. Requires stationary whole-face Corner Join support for replay. Review spoke O3′–P lengths (0.105–0.348 nm), thin rail stiffness and tip compliance. Staple finishing, sequences and torque testing pending. |
| Torque needle (crossed braces) | [Long corner, 2×8064 budget](Torque%20Needle/Torque%20needle%20-%20long%20corner%202x8064.nadoc) · 257.3 nm from shaft center to the outermost occupied duplex axis. Same 6×1 rim, 4×4 shaft and eight spokes. 2×4 rails retain the over-under X. F19–22 close a 7.24° beveled tip. F23 routes one scaffold of 16,090 domain bases plus 24 tip inserts = 16,114 nt. All 23 features replay with stationary whole-face Corner Join support. The reviewed tip accounts for all 68 forced bonds, 0.21% of all bonds and 22.52% of interhelix bonds. No missing or >1.2 nm Full backbone edges. Review spoke O3′–P lengths (0.105–0.348 nm) and tip compliance. Staple finishing, sequences and torque testing pending. |
| Torque needle (3 × 8064) | [Single scaffold, 24,192 nt](Torque%20Needle/Torque%20needle%20-%203x8064.nadoc) · 155 nm overall. 30.62 nm radius, 6×2 rim, 4×4 rails, 6×6 shaft, eight spokes, two crossed braces and one tip brace. All 20 features replay. Review spoke-to-rim O3′–P distances of 0.093–0.311 nm. Staple routing, sequence assignment and mechanical testing remain pending. |
| Torque needle (2 × 8064) | [Single scaffold, 16,128 nt](Torque%20Needle/Torque%20needle%20-%202x8064.nadoc) · 111 nm overall. 28.92 nm radius, 6×2 rim, 4×4 rails and shaft, eight spokes, two crossed braces and one tip brace. All 20 features replay. Review nearby spokes at the shaft (1.73 nm displayed axis clearance, 2.06 nm between occupied axis samples) and spoke-to-rim O3′–P distances of 0.089–0.255 nm. Staple routing, sequence assignment and mechanical testing remain pending. |
| Torque needle (routed) | [Compact needle with one scaffold](Torque%20Needle/Torque%20needle%20-%20routed%20tangent%20rails.nadoc) · F20 routes a single scaffold through the 49.33 nm wheel, both tangent rails, all braces and the shaft. F21 routes the staples and F22 applies loops and skips. The saved design has a 58,066 nt scaffold and 1,560 staples. Sequence assignment is incomplete and torque testing is pending. The compact design’s spoke-to-rim bond review still applies. |
| Torque needle (compact tangent rails) | [Compact laced wheel](Torque%20Needle/Torque%20needle%20-%20compact%20tangent%20rails.nadoc) · 304 nm overall with a 49.33 nm rim radius. All 19 features replay. F4 and F6 join the 4×4 rails directly at depth two with departures from 6.85° to 34°. Includes eight spokes, two crossing braces at separate heights and a tip brace. Rail O3′–P distances are 0.1607 nm. Review spoke-to-rim distances of 0.046–0.313 nm before physical use. Unrouted for manual Autoscaffold. Torque response is untested. |
| Torque needle (tangent rails) | [Laced wheel with direct tangent joins](Torque%20Needle/Torque%20needle%20-%20tangent%20rails.nadoc) · 21 replayed features. Inspect F5 and F8 for the 15° openings on the 321.5 nm rim. A 4×4 brace connects the rails behind the open tip. Eight spokes and two crossing braces occupy separate levels. Unrouted for manual Autoscaffold. Rail O3′–P distances are 0.1607 nm and spoke-to-rim distances span 0.136–0.171 nm. Torque response is untested. |
| Torque needle (geometry prototype) | [Laced wheel and needle](Torque%20Needle/Torque%20needle%20-%20laced%20prototype.nadoc) · 20 replayed features. A 30° tip, two 4×4 rim connectors, two crossing braces and eight spokes on two levels. Unrouted for manual Autoscaffold. Curved O3′–P distances span 0.052–0.516 nm against a 0.1607 nm target. Review these junctions before physical use. Torque response is untested. |
| Torque needle (partial) | [Ring and shaft only](Torque%20Needle/Torque%20needle%20-%20ring%20and%20shaft%20only.nadoc) · Four replayed commands. Unrouted square-lattice Revolute and centered shaft. No spokes, needle, braces or interhelix connections. |
| Plasmonic strain gauge — paired nanoparticles | [Plasmonic_strain_gauge_paired.nadoc](Plasmonic_strain_gauge_paired.nadoc); 12 particles, 24 attachments to their nearest matched OH1/OH2 pattern pairs, including OH111; 85 independently replayed native commands. [Review and contact limits](.provenance/Plasmonic_strain_gauge_paired/current-saved-audit.json). |
| D003 — corner motif | [D003.nadoc](D003.nadoc); current bond review and 1,692-command replay verified; long-junction limitations retained |
| Dietz Pointer v1.12 — mrDNA reference | [Dietz_Pointer_v1_12_mrDNA.nadoc](Dietz_Pointer_v1_12_mrDNA.nadoc); reference import and scaffold assignment; not a publication-image reconstruction |
| HC24 — periodic part | [HC24-polymerization.nadoc](HC24-polymerization.nadoc); upstream part for the 30-mer |
| HC24 — 30-mer assembly | [HC24-30mer.nass](HC24-30mer.nass); 30 instances, 29 joins |
| Spoked wheel — reinforced honeycomb | [Wheel reinforced.nadoc](Wheel%20reinforced.nadoc). Four six-helix spokes connect the shaft to a closed 40 nm rim. All 21 features replay. oxDNA2 completed 300,000 unrestrained steps at 296 K and 0.5 M salt with 71.7% of intended base pairs retained. [Bond review](.provenance/Spoked%20Wheel/receipt.json) |
| D005 — twisted bundle | [D005.nadoc](D005.nadoc); PDF-derived native construction, 2,681 replayed commands, 217/217 staples match |
| D006 — straight 3×6 bundle | [D006.nadoc](D006.nadoc); complete source topology, 209/209 staples, two independently placed loop tracks, 1,434 replayed commands; 18 polymerization seams and four nonlocal loop joins |
| D007 — monolith | [D007.nadoc](D007.nadoc); 60 helices, 144/144 published staples, 1,680 bare terminal scaffold bases preserved; 1,298 replayed commands |
| D008 — square nut | [D008.nadoc](D008.nadoc); 148 table staples plus one drawn 38-base staple with derived sequence; 1,186 replayed commands |
| D009 — railed bridge (partial) | [D009.nadoc](D009.nadoc); 194/197 table staples; 1,592 replayed commands; [completion report](D009.reconstruction.json) |
| D012 — genie bottle, pEGFP variant | [D012.nadoc](D012.nadoc); 54 helices, 121/121 published staple routes, one 71-base scaffold loop and 1,197 replayed commands; [completion report](D012.reconstruction.json) |

The paired Plasmonic strain gauge preserves the source's 20 commands and six
original attachments, with 85 native commands in total. All 12 particles bind
their nearest matched overhang pair, including OH111. Gold cores remain separate
(minimum gap 0.377 nm), but DNA contacts remain: eight particles have DNA-to-core
penetrations, up to 2.834 nm, and five have duplex contact violations. The source
already had seven particles with DNA-to-core penetrations, up to 1.651 nm. This
copy is not sterically resolved or physically relaxed. Native root/graft checks,
independent saved-file replay, rendered poses, picking and save/reload pass; the
original source file is unchanged. Details are in its linked review receipt.

D005 was authored from the published figure/table using native editor operations,
without a caDNAno reference as a construction input. Its original supplement,
construction implementation hashes and publication/reopen audits are retained in
`.provenance/D005/`. This is the native idealized lattice model; experimental
twist/relaxation and simulation readiness are not certified.

Publication-analysis details and limitations: [routing extraction](../../../docs/publication_routing_extraction.md).
D009 is a partial native document visible on the welcome screen. Its report lists
the three omitted staples and remaining interpretation/geometry limitations. Development artifacts remain local.

Store future native designs directly here with unique, descriptive filenames.
Required review evidence lives in `.provenance/`; historical read-only source
paths resolve through `.relocations.json`, which binds their original SHA-256 and complete saved content except the two
ordinary workspace identity path/timestamp fields.
The consolidation preserved native histories and molecular content. NADOC’s
ordinary welcome-screen identity migration subsequently updated relocation paths
and timestamps; those two bookkeeping fields are explicitly allowed by the lookup.
Relocation aliases are for loading dependencies, not save destinations. Editing molecular content, construction history or other metadata
invalidates the historical alias;
record a new source selection rather than silently repointing old history.

## Save and synchronize

Save and close affected designs before synchronizing. From the NADOC repository
root, review `git status` and stage the specific reviewed files, then commit and
push. On other computers, use `git pull --ff-only` with a clean checkout and
refresh the Library. Saving a design alone does not publish it to Git.
Do not automatically merge conflicting molecular JSON or discard local edits.

Before committing agent-authored parts, run the required independent audit:

```bash
.venv/bin/python -m scripts.agent_structure_guard "workspace/Shared Designs/DESIGN.nadoc"
```

For D003's human-reviewed corner motif, repeat the audit from the NADOC root:

```bash
.venv/bin/python -m scripts.agent_structure_guard "workspace/Shared Designs/D003.nadoc" --bond-review "workspace/Shared Designs/.provenance/D003/receipt-20261125.json"
```

D003's read-only review was updated on 2026-11-25 and its saved process independently
replayed (1,692 commands). Molecular content and feature history are unchanged; normal workspace identity
path/timestamp updates are included in the current review binding. Current Full geometry
measures all 14,070 backbone segments, including 266 previously unmeasured insert
segments; 151 of those exceed the 1.2 nm screen, bringing the interhelix total to
572/687. The current receipt acknowledges those limitations for sharing and
inspection, not simulation readiness or a molecular repair. The original human
approval and receipt remain intact; the new agent review does not claim renewed
human approval. The complete seam census and current application views are in
`.provenance/D003/`, with dated filenames.

Its exact historical title exception is documented in
`scripts/agent_metadata_exceptions.py`. A changed design requires a fresh audit
and review; the receipt is bound to the saved design and report.

Author parts through `scripts.agent_structure_guard.publish`. Verify assemblies'
recorded process and dependencies separately. Failed audits block publication;
transfer does not certify scientific validity or simulation readiness.

Keep compact publication review receipts and their referenced evidence in `.provenance/` with
relative receipt-to-evidence links preserved so another computer can repeat its audit. Keep simulation
jobs, trajectories, credentials, and other development evidence out of this folder. Development inputs and reports belong under
`.development-artifacts/all-origami/`. Other workspace folders remain local.

## Existing installations

The old setup script created a nested Git repository without connecting a remote.
If `workspace/Shared Designs/.git` exists, inspect its status, history and remotes
and preserve that metadata outside the workspace before adopting the main-repo
layout. Do not delete an existing repository or overwrite local designs.
If a pull reports untracked files would be overwritten, back up those exact files
outside the workspace, compare them with the incoming versions, and reconcile
before retrying. Do not force the pull.

Git checks out this folder beneath the NADOC checkout. If `NADOC_WORKSPACE` points
elsewhere, explicitly arrange for that workspace's `Shared Designs` to use this
tracked folder (for example, a directory symlink where supported); changing the
workspace setting does not move Git's checkout.

### Archive-backed runtime workspace

Keep `workspace/` a real directory so Git can track Shared Designs. An ignored
`.nadoc-workspace` directory symlink at the NADOC checkout root can select an
existing runtime workspace on another drive. `NADOC_WORKSPACE`, when set, takes
precedence. An unavailable configured drive fails explicitly instead of creating
an empty replacement workspace.

Link that runtime workspace's `Shared Designs` to this checkout's
`workspace/Shared Designs`. NADOC lists and opens this specific trusted link,
while retaining workspace-relative document references. Arbitrary external links
and links escaping the shared folder are not permitted. Existing local designs
and jobs stay in the runtime workspace; only shared designs live in the checkout.
Do not overwrite an existing folder when creating either link. Preserve old
nested Git metadata outside the workspace before adopting this layout.

D006 preserves all 7,704 scaffold sites and 7,658 staple sites, with zero missing,
extra or incorrect reference pointers after mapping the two native loop tracks
back to source row 19. Native visible helix 18 is the loop from helix 0; native
helix 19 is the loop from helix 1. All 46 unpaired bases remain native scaffold
domains; no terminal extensions, inferred oligos or imported root were substituted.

This certifies source topology and recorded construction, not simulation geometry.
The source includes 18 same-helix end-to-end staple connections (~140 nm in the
straight monomer frame) and four auxiliary loop joins. The 18 end-to-end joins are now
explicitly marked as periodic polymerization seams, as confirmed by the user.
The four loop joins remain nonlocal. No axial fitting or relaxation was performed.
Staple construction uses 18 continuous body pens and two auxiliary-track pens,
then native endpoint nicks and crossovers; polymerization staples are drawn separately.
Portable source, code snapshots, replay and reference audits: `.provenance/D006/`.

D007 preserves the full 7,560-base scaffold and only the 144 published staples
(5,880 staple bases). The 1,680 terminal scaffold bases remain unpaired, 28 per
helix; no additional staples from the archived end-stapled variant are added.
All 13,295 backbone edges were measured with zero forced ligations and zero
Full-view O5 spans above 1.2 nm. This is an idealized native lattice model, not
a relaxed prediction of the bare ends. Source and replay audits: `.provenance/D007/`.

D009 is now available as **D009.nadoc (partial)** with 194/197 table staples. Read
[D009.reconstruction.json](D009.reconstruction.json) and
[its provenance](.provenance/D009/README.md) for the three omitted routes,
scaffold-length hypothesis, sequence conflicts and unrelaxed geometry limits.
