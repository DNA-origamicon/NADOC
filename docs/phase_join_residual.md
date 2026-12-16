# Residual routing in Phase-Aware Join

Choose two separate, unassigned, unrouted bundles on the same square or
honeycomb lattice with adjacent ligation off. Use straight, equal-length
axes within each bundle, starting at bp 0, without loops or skips. The
current input checks require 24 bp on each crossbar arm and a stem of
at least 33 bp. Select a crossbar side, attachment bp and stem end. **Beam angle** is
the angle from the forward crossbar axis to the stem pointing away from the
junction. It defaults to 90°. The slider uses 0.1° steps. Enter a more precise
value in the number box. **Stem roll** rotates the stem about its native
positive axis in 90° increments. Auto tries 0°, 90°, 180° and 270° in order.
A manual choice fixes the roll. Within each roll, registration tries lateral
translations nearest the face center first. The pivot moves with the
registered stem.

A stem can be narrower than its crossbar. Matching is by occupied lattice
position. The two outer flanks must mirror each other along the crossbar
axis and match the cuts in the crossbar. Missing interior sites are retained.
An unmatched through helix outside the stem stays intact. Each residual
column needs a continuous crossbar helix, paired staple ports and a complete
set of adjacent scaffold returns. Odd projected stem spans put like ends
opposite one another on one flank. On direction conflicts the viewport shows
a red 5′–5′ / 3′–3′ callout, the panel lists affected pairs and Apply is disabled.

Square depth counts the projected layer span, including vacant lattice
planes. Honeycomb depth counts occupied planes in half-layer steps. Rotating a rectangular stem changes its depth bound. Port occupancy,
strand direction, arm length and bridge closure can restrict the geometric
bound further. Lower depths leave a purple residual interface.

Two complete 8 × 8 square sections give these counts.

| Depth | Stem tracks in both miters | Uncut crossbar scaffold tracks | Extra staple bridges | Stem scaffold returns |
| --- | ---: | ---: | ---: | ---: |
| 1 | 16 | 56 | 48 | 24 |
| 2 | 32 | 48 | 32 | 16 |
| 3 | 48 | 40 | 16 | 8 |
| 4 | 64 | 32 | 0 | 0 |

## Azimuth around the crossbar

**Azimuth** turns the stem about a line through the registered face pivot
parallel to the forward crossbar axis. Set 0° to follow the selected face.
Positive angles follow the right-hand rule about increasing crossbar bp.
The slider covers −180° to 180° in 0.1° steps. The number field accepts
finer values. The face, depth, and stem roll still select the directed
pairs. Select another side face to change those attachments.

At fixed beam angle β, rotate the face normal **n** by the azimuth to
obtain **n′**. The outgoing stem points along
**n′** sin β + **z** cos β, where **z** is the forward crossbar axis.
For each pair let **d** run from the crossbar axis at the attachment bp
to the stem axis at the pivot station. Travel along the stem by
t = −(**d** · **n′**) / sin β. The corresponding crossbar displacement
is **d** · **z** + t cos β. The remaining separation lies along
**n′** × **z**. Its sign in the lookup frame reverses on the opposite flank.

The two duplex phases are measured about their own axes. The paired lookup
uses the registered cut stations and phases, then fits the bridges with
the signed separation and checks containment against the corresponding
half-cylinder on each side. At nonzero azimuth every pair has its own
recorded transfer, including pairs of equal layer and polarity. Replaying
the Join uses the stored cuts and torsions and checks both attachments.
Zero retains the original layer-based lookup and feature format.

### Automatic lateral registration

On release, Join first tries the requested pose at the original pivot. If
a nonzero-azimuth join cannot close or still has seam contacts after local
refinement, Join can slide the stem along **n′** × **z**. The panel shows
the signed shift in nm and the marker follows the shifted pivot. The beam
angle, azimuth, attachment bp, depth, roll and directed lattice pairs stay
fixed. The moving preview uses the original registration.

In a common lateral direction, let the smallest and largest signed axis
gaps be *a* and *b*. Moving by −(*a* + *b*) / 2 minimizes the largest
absolute gap. Join tries that shift and then either side at 0.15 nm.
If a bridge closes with contacts, Join probes smaller displacements around
the closed fit. Each trial repeats the clearance and phase checks. Only a
closed fit that clears the seam screen can replace the original result.
If none qualifies, the original error or advisory result remains.

The continuous registration is separate from the occupied column selected
on the original face. Shifted features record `lateral_offset_nm` along
with the chosen cuts and transfers. Apply and history replay restore that
exact registration without running the fallback again.

The angular controls describe the requested pose. For a skew Join, the
beam slider shows the nominal 5°–175° interval and the solver checks stock
at the individual projected stations. Some angles cannot close for a given
footprint. Try a smaller azimuth or another face if the fit fails. A
successful preview still requires checking contacts after Apply.

## Helix identity in caDNAno

Join keeps the original helix labels, order and bp coordinates. Both sides
of each crossbar cut occupy one path row and share one slice label. The
empty interval between them has no backbone bond. Each arm connects to
its own stem track. AutoScaffold follows those connections separately
and protects both ports. Straight residual tracks stay in their original
bundles. Joining two 8 × 8 sections therefore leaves 128 helices at every depth.

Older Join histories retain their recorded split identities for replay.
The editor groups the matching segments on the original helix row and
uses its label for both. Edits still target the recorded segment at that bp.

## Moving and settling the beam angle

While the slider moves, the editor draws provisional cylinders and coalesces
updates to one outstanding drag request. The server projects the retained
duplex endpoints and looks up the two backbones independently. It tries
up to six distinct screened cuts per lane. If none closes, the preview
shows just the cylinder ends for that lane until refinement. The purple
segments show the residual interface. Only the settled request runs
the broad coupled fallback, fits the through
staples and prepares the Full representation. Release or a pause of 180 ms
starts this request. Apply stays unavailable until a current, valid Full
preview returns. A drag result cannot enter the Apply cache or feature log.

Before fitting, clip the finite stem axes against the crossbar cylinders in
the selected crossbar frame. Expand by the opposing radius and the native
0.037 nm proximity threshold. In each overlapping interval, check native
residues and covalent edges, including sugar and base rings. Exclude missing
staple ends and bonds across nicks. Account for the honeycomb receiving
phosphate. A cylinder overlap alone is insufficient to reject a miter.

A conflict at stations f and h rules out every paired trim retaining both
stations. The phase search and its retries must trim beyond one of them.
A clash or piercing between a residual return and a continuous crossbar
rules out that registration before either flank is fitted. At grazing beam
angles the honeycomb search can try other legal registrations in one repeat.
If none works, move toward 90° or change the depth. The red slider intervals
are stock bounds. Discrete exclusions can still occur inside those bounds.

For the paired strands, index each donor's terminal O3′ displacement and
O3′–C3′ direction in its originating port frame. Rank scaffold and staple
separately, retain several lengths, and test closure and mutual clearance.
The existing shared-donor search still provides fallback cuts and the
initial grazing-angle registration. The settled search compares more
candidates at each length and prefers fewer combined nucleotides, then
fewer scaffold nucleotides. Express both chosen fits as signed rotations
from a single length-compatible donor for replay. This search does not
guarantee a globally shortest pair or a contact-free design. Use the
viewport toggle after Apply to inspect remaining contacts.

## Honeycomb planes and through cuts

Each 0.5 layer selects one more occupied helix-center plane on each
flank. Determine the ordered planes separately for the selected side
and the rolled stem. One lateral translation must register all paired
columns. Advertised depth and angle bounds are geometric estimates.
At 90° and 270° roll the two ports feeding one cut would need the same
native y coordinate. In the honeycomb convention y/R = 3 row + parity.
Equal y forces equal strand directions. The two ends of a cut require
opposite directions, so these rolls cannot register even when widths
match. The regular 8 × 8 examples on sides 1 and 7 use
0° or 180° according to the end selected. The 30° steps in the ordinary
End to side method do not apply to Phase-Aware Join.

Let u be a stem plane's signed coordinate along the untilted crossbar
axis, v the outward distance of its matched host plane from the innermost
selected host plane, and D the distance of that innermost plane from the
face pivot. For sign s = +1 on the incoming flank and −1 on the other,
the local turn α is θ or 180° − θ, respectively. The two axial distances
used to register the lookup frames, in nm, are

    travel = v tan(α/2)
    host = −s [u + (v − D) cos θ] / sin θ − travel
    stem = [v + u cos θ] / sin θ − travel

Round the two distances to integer bp independently. Keep both fractional
remainders in the native port frames. Each occupied plane and parity uses
the 21 bp honeycomb library for both backbones. A residual stem needs
reciprocal honeycomb scaffold crossover sites and two staple ends per
through cut. Through scaffolds remain continuous.

At a cut the virtual terminal O3′ can lie inside the outgoing O3′ contact
threshold of 0.037 nm. Turn OP1 and OP2 of the receiving phosphate
together by 6° around P–O5′, choosing the sign with greater O3′ separation.
This leaves P, O5′, the sugars and all internal phosphate distances fixed.
Refit the returning insert and require closure. Each returning link retains
its cut marker independently of the neighboring outgoing link.

If an oblique through staple exceeds 16 bases, check up to one 21 bp
repeat of stem registrations for a shorter legal route. For grazing
turns of 15° or less on either flank, also check the core duplexes.
An alternative must close and reduce the number of local contacts.
The crossbar attachment stays fixed. Save the stem offset, donor
identities, cuts and torsions so Apply and replay skip the search.

## Square strand paths

The crossbar defines the reference frame. Let d be depth, P the square pitch,
r the axial rise per bp, H the crossbar thickness and S the projected stem
span, both in lattice layers. The hinge sits ((H + 1) / 2 − d) P from
the crossbar center toward the chosen side, with the selected lateral shift.
The beam rotates about the selected face pivot. Its two flanks turn through
θ and 180° − θ. Each flank uses its own port phases and integer bp stations.

Let D = (d − ½) P be the distance inward from the face pivot to the hinge
plane. A stem slice at signed transverse distance u from its center meets
that plane at the following axial positions.

| Coordinate | Distance in nm |
| --- | --- |
| Crossbar, relative to the attachment | (u − D cos θ) / sin θ |
| Stem, relative to its centerline at the hinge plane | u cot θ |

For the two innermost paired sites use u = ±((S + 1) / 2 − d) P.
Round the two distances independently to whole bp and include their
signed residuals in the registered frames. Use each flank's exact
half-angle tangent to project the remaining layers. The registered donor
lookup seeds the inverse kinematics. A bridge must close on its actual
duplex ports before Apply. No interpolation between solved angles is used.

The two turns each require at least 5°, giving a nominal beam interval
of 5°–175°. At zero azimuth the slider bounds the two ends independently. Its red zones
exclude angles that lack material on either crossbar arm or the stem, or
that would leave a residual axis without a legal return partner. An angle
inside the interval still requires complete matching and chemical closure.

Number stem slices 0 through S − 1 in the direction of increasing u.
Pair successive occupied straight slices at each width position from d
through S − 1 − d. For slices i and j, use u = (i + j − S + 1) P / 2
in the crossbar formula above and divide by r to locate the staple cut
relative to the attachment bp. Cutting a **staple** between k and k + 1
exposes one donor and one acceptor. The two stem staples consume these ports
in chemical order, reversing the spatial assignment for reverse travel.
Between successive cuts the crossbar staple runs directly from one stem
track to the next. The scaffold on that crossbar helix stays continuous.

A bipartite matching pairs opposite scaffold directions across legal nearest
neighbors. It prefers width-wise pairs 0–1, 2–3 and so on. A narrow or
irregular core can also use a neighbor in the next slice. A return uses the first directed scaffold crossover site
allowed on both axes. Oblique stems reserve the 8 bp allowance plus
the larger of the two stem setbacks. The return search starts at the
later of the two projected slice stations, rounded into the stem.
At 90° the original placement retains its hinge one station before the
closest return. The staple attachment lies 3–6 bp farther into the stem
than its scaffold turn.

## Angular limits

Let α be the smaller of the two turns, R = ((S + 1) / 2 − d) P and
h = (d − 1) P + 1 nm. The larger turn sets the longest stem trim.
Both parities must fit. Comparing all square donors with their rounded
reference cuts gives at most 3 bp of relief on the more restrictive
parity of each arm. Allowing two search steps and one period-boundary
correction gives 6 bp total.

The minimum stem length in bp is bounded below by
10 + 2 round(R cot α / r) + max(1, round(h cot(α/2) / r) − 6).
This includes the 8 bp allowance and two bp for the terminal duplex.
For each crossbar arm, add the signed host station to the projected trim.
Before rounding, the sums are (R + h ± (D − h) cos α) / (r sin α).
The plus sign belongs to the smaller turn. Swap arms when θ crosses 90°.
The slider allows for independent rounding and a surviving duplex site.

For square sections the face catalog supplies the last legal reciprocal scaffold site for
each adjacent pair from each end. Compare it with the later projected
station of the two axes. Exclude partners consumed by the flanks.
Auto roll retains the outer range across possible registrations. The
slider rounds outward to tenths so the number box can reach finer angles.

## Phase and closure

Search the nine cuts around the projected midpoint. For each cut and each
stem attachment, measure the span s in nm between the donor O3′ and the
virtual O3′ implied by the acceptor phosphate in the final rigid frames.
Choose the attachment minimizing s + 0.1 (margin − 3). Rank the pair of
spans by max(s₁, s₂) + 0.3 (s₁ + s₂) + 0.045 |k + 0.5 − midpoint|.
These weights and the initial insert size max(3, ceil(s / 0.55) + 1) are
search heuristics. Neither guarantees reachability.

The solver articulates each poly-T insert with six rotations per nucleotide.
The duplex sugars and P atoms remain fixed. Retries target insert
contacts, retaining the best closed solution. Feature replay reconstructs
the paired cuts and stem turns, applies the recorded rotations, and checks
the terminal position and angle against the receiving port. The viewport
clash and piercing toggle is the whole-design check. A closed bridge can
still have contacts.

If an oblique Join cannot close a paired bridge or needs a residual insert
longer than 16 bases, a second search uses the same donor library. It ranks
candidate trim pairs by both strands' actual O3′ to virtual O3′ distances
and the available donor lengths. It preserves clean paired lanes. For
residual slices, project the registered staple ends onto the crossbar,
divide the axial mismatch by the projection of one lattice repeat (32 bp
square, 21 bp honeycomb), and round
to the nearest repeat. Advance a scaffold turn only when both of its
endpoints permit it and the new crossover is legal. Search 15 cuts around
the new midpoint. If a shifted cut would exceed 16 bases or leave the
crossbar, retain the original return schedule with the recovered paired
cuts. The 16-base limit and closure checks still apply.

On a flank turning at least 165°, a failed fit or a closed fit with
local contacts can trigger a second search. Query both phases again at
k − 6 and k − 4 bp while preserving the exact geometric residual. At a
5° beam angle the opposite flank turns 175°. Rank the final cuts by
angle-dependent axial displacement, scaffold and staple span per base,
phase rank and bridge lengths. Require the same arm margins and k − 6
through k + 17 trim envelope. Test up to 400 distinct options for a
clean fit before using the wider search.

When the initial oblique square route needs a 16-base insert, prefer
repeat-aligned returns if they reduce the maximum to 12 bases or less.
Retain the original route if the shorter alternative fails closure.

For oblique joins the residual solver can also improve a chemically
closed group with contacts. It keeps the best group, then tests up to
64 additional deterministic torsion seeds per affected insert with
both ports and all neighbors fixed. Accept a change only when the set
of clashing atom pairs and intersecting bonds and rings strictly shrinks.
This runs in Preview. Previously recorded joins replay unchanged.

Feature version 4 records
the retry, selected cuts, donors and rotations. Apply and replay reconstruct
them without fitting again. Versions 1–3 retain their original registration.

## Completing the scaffold

Apply records one Join operation including the exact beam angle, azimuth,
resolved roll, face registration and any lateral offset. Run **Seamed AutoScaffold** separately to
connect the remaining paths. The router preserves the stem returns and keeps
new crossovers out of the 16 bp interval on each side of each through-staple
port. It joins two-track loops through reciprocal seams, traces the resulting
strand and checks the same occupancy and routing constraints as the general
solver. Completing the scaffold can extend free ends.

Residual staples cross independently oriented lattice frames. Their inserts
are recorded as directed forced ligations. Each inserted bond contributes
to the forced junction fraction. Review this fraction, the realized paths
and the actual geometry before publishing an authored example.

## Routing staples after Join

Run **AutoStaple** after completing the scaffold. The command keeps the
fitted miter tails and residual inserts on their original connections. On
each available outer arm it retains at least one duplex segment beside the
port (8 bp on square, 7 bp on honeycomb) and prefers a major tick for the
nick. The remaining duplex participates in ordinary crossover placement.
A staple that passes from stem to crossbar and back can carry two inserts.
Its short middle section stays intact. A sufficiently long middle section
can also contribute a complete segment to crossover routing.

The stem and crossbar have separate crossover networks. Only recorded Join
connections span them, even when they were drawn in adjacent lattice cells.
Scaffold seam exclusions and minimum arm lengths still apply. Region
AutoStaple preserves unselected staples. Existing AutoStaple entries replay
their original routing policy. Run AutoStaple again to update a prior route.

### Standard and Thermodynamic nick placement

Select **Standard** or **Thermodynamic → Every repeat** to retain the ordinary crossover
density on a Corner or Join. The repeat is 32 bp on square and 21 bp on
honeycomb. **Alternate repeats** keeps one set of crossover pairs at
64 or 42 bp spacing. Pattern A and B select complementary sets.

Both methods reconnect adjacent free staple segments along each path
and choose nicks together. For each free path, the router first minimizes the
number of staples below the requested minimum, then their squared length
deficits. It next favors 7 bases of clearance on either side of a cut,
lengths within the merge limit, and lengths near the midpoint of the
preferred range (21–56 nt by default). Loops, skips, extensions and
junction inserts count toward the hard maximum. A short straight
fragment beside a bridge can extend its outer end if it fits within both
limits. Standard targets 21–60 nt on free paths. Existing protected
staples may exceed that range. Thermodynamic provides an explicit hard
maximum and [sequence scoring](staple_temperature.md#thermodynamic-nick-placement).
Thermodynamic also defaults to [aligning nearby nicks with exterior
overhang sites](staple_temperature.md#preserve-overhang-compatible-nicks).
Earlier recorded routes keep their original priorities on replay.

With consecutive 7 or 8 bp domains, meeting the length limits can require
shorter terminal domains. The balancing step can split an 8 bp domain
into 4 + 4 bp. It leaves at least 3 bases on each side of each new cut,
skips loop and deletion boundaries, and avoids the bond between the two
sites of a double scaffold crossover. The results count cuts with less
than 7 bases of clearance. Short or protected paths can prevent meeting
the preferred minimum. Alternate repeats change which paths are available
and may increase or decrease the number of short staples.

A short staple can also occur without any new nick. In a 129 bp
honeycomb Join, a staple that runs from bp 128 to 126, crosses, and
returns to 128 has only 6 nt. Both ends are at the bundle boundary.
Keeping that crossover leaves no room to lengthen the staple. The
results panel lists short staples separately from cuts near crossovers.

## First-pass angle coverage on the 8 × 8 test case

The test uses an unassigned square crossbar of 129 bp and an 81 bp stem
with adjacent ligation off. Attach the start end to the positive row face
at bp 64 with automatic roll (resolved to 0°). Test depths 1 through 4
before AutoScaffold.

| Beam angles tested | Cases | Closed joins | Closed joins with a clash or piercing |
| --- | ---: | ---: | ---: |
| 5°–35° and 145°–175° in 5° steps | 56 | 0 | — |
| 40°–140° in 5° steps | 84 | 84 | 0 |
| Fractional samples from 47.25° to 133.1° | 40 | 40 | 0 |

For the outer angles, 9 cases ran out of arm length, 24 lacked a complete
set of legal scaffold returns and 23 lacked a closed bridge in the search.
These are solver outcomes for this attachment and these lengths. Other
phases, footprints and intermediate angles can give different results.
The sweep screened occupied atoms and bonds. The native viewport reports
also confirmed the applied designs at 105° with depth 4 and 105.38° with
depth 2 in `tests/test_phase_join_angle.py`.

After the update, the slider excludes 54 of those 56 short-arm failures.
The two remaining inputs, 35° and 145° at depth 1, close on retry. Both
clear the contact screen. At 35° the original return schedule limits the
longest required span to 6.55 nm. Advancing the return would require
9.11 nm. The conservative slider limits for this centered attachment are
34.9°–145.1°, 35.6°–144.4°, 36.8°–143.2° and 36.9°–143.1° for depths 1–4.

## Long-arm repeat before the ranking update

The same 180 cases were repeated with whole 32 bp repeats added on each
crossbar arm and the stem. This preserved the attachment phase. The
crossbar ranged from 193 to 705 bp and the stem from 113 to 689 bp.
The most extreme turns used a centered pivot at bp 352. These lengths
are test inputs with extra stock, not minimum required lengths.

| Set | Cases | Closed on first search | Closed on retry | No clashes or piercings |
| --- | ---: | ---: | ---: | ---: |
| Previously unsolved grid cases | 56 | 42 | 14 | 42 |
| Previously solved grid cases | 84 | 84 | 0 | 83 |
| Fractional samples | 40 | 40 | 0 | 40 |
| Total | 180 | 166 | 14 | 165 |

The 14 retries included 11 clear cases. Depth 1 at 5° had 28 piercings,
depth 1 at 10° had one piercing and depth 2 at 175° had one clash.
The previously clear 45° depth 2 case had one clash on the longer input.
Use the viewport toggle after Apply. These counts cover one pivot phase
on unassigned 8 × 8 square sections before scaffold completion.


## Long-arm repeat with the two ranking changes

On the same 180 unassigned 8 × 8 cases, all 180 closed and 177 cleared
the full contact checks. All 165 previously clear joins stayed clear.
The 12 joins with residual insert findings cleared. Nine other joins
selected different paired transfers on retry. The remaining contacts
were on paired flanks at 15° depth 4 (4 clashes, 8 piercings), 165°
depth 1 (4 piercings) and 170° depth 3 (8 piercings). These three
already closed on the first pass. Native Apply and feature replay
matched the reviewed placements in 23 targeted checks. This panel
samples one pivot phase and does not quantify general design coverage.

## Continuous Join validation on December 14, 2026

[Explore the 609 cases](figures/phase-aware-join/coverage/explore.html) or
[open the configuration figure as a PDF](figures/phase-aware-join/coverage/join-coverage.pdf).
The [case table](figures/phase-aware-join/coverage/cases.csv) lists the final
screened inputs and maximum attachment error in nm for each design.

![Angle and phase sampling, depth and phase coverage on 8 × 8 bundles, and stem roll counts for each lattice.](figures/phase-aware-join/coverage/join-coverage.png)

All rows below are unassigned native bundles. The count is per joined
design. A pass requires closure of every backbone connection and zero
native proximity clashes or ring piercings across the joined design.
The screen uses the viewport threshold of 0.037 nm. It uses the unassigned
base templates before subsequent routing, assignment or simulation.

| Lattice | Sample | Clean / tested |
| --- | --- | ---: |
| Square | Long-arm 8 × 8 repeat with grid and fractional angles | 180 / 180 |
| Square | Four rolls, both ends, small, unequal and perforated sections | 128 / 128 |
| Square | 8 × 8, each depth at all 32 phases with varying angles | 128 / 128 |
| Honeycomb | Initial and mixed panels, including full depth, unequal sections and gaps | 62 / 62 |
| Honeycomb | 4 × 4, each half-layer depth at all 21 phases with varying angles | 84 / 84 |
| Honeycomb | 8 × 8 across 21 phases plus full and residual 10 × 10, 12 × 12 and 16 × 16 | 27 / 27 |

The square update changed 29 of the 436 results. These were screened
again, including the six previously contacting joins. The remaining
407 were outside the changed search or used identical cuts and fits.
The wider honeycomb panel initially had four contacting cases. The
clean versions at 5°, 175°, 5° and 13.5° used offsets of 2, 8, 1 and 1
bp respectively. The attachment on the crossbar stayed fixed. The production solver regenerated all
173 honeycomb cases with identical coordinate hashes. Seventeen targeted
honeycomb Preview and Apply checks also reproduced those coordinates
after reopening and replaying the feature.

These samples exercise both ends of the 5°–175° range, every lattice
phase, and fractional turns. They vary angle and footprint together.
They cannot establish a population-wide success probability, coverage of
all sequences or validity of every angle at every phase. Missing stock,
unmatched directions, infeasible returns and failed chemical closure
still prevent Apply. Use the contact toggle on the final design.
