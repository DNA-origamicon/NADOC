# Phase-Aware Join

[Production algorithms and validation](methods/README.md) · [Seven-page methods figure](methods/phase-aware-join-methods.pdf)

## Curved crossbar and straight rail

[Annotated concept](curved-rail-concept.pdf) · [Sketch](curved-rail-concept.png)

Select **Phase-Aware Join** in a square-lattice part with two independent, unassigned bundles. Pick the Revolute or bent bundle first, then its inner or outer radial face. Clicking the surface sets the attachment bp. Select the end of the straight rail. Leave roll on Auto, use zero azimuth and set the depth to half the rail thickness in the tangent direction. For example, a 4 × 6 rail with six layers along the tangent uses depth 3.

The beam angle is measured from the forward tangent at the selected station. Both flanks share a single rigid rail pose. Each layer meets the rail at its own station, so its two local turns can sum to less or more than 180°. Expand the cut details for the actual bp positions, angles and signed curvature difference in nm⁻¹. The outer and inner layer angles depend on radius and available bp stations. If a layer misses the ring, move the beam angle toward 90° or increase the radius.

The current solver supports one planar, lattice-aligned Bend scoped to the host or one Revolute. A curved stem, an oblique bend plane and a residual core are outside this mode.

To add a second rail, extrude another independent beam with adjacent ligation off, choose the same rim and select an uncut station. Join preserves the earlier connections and rejects overlapping cuts. Its local clearance check covers the new rail and rim. Check spacing to other parts of the design separately. After joining the rails, Brace can connect their side faces while holding both rail poses fixed.

### Shallow departure

Choose the outer radial face, select a four-layer rail and set depth 2. Enable **Shallow departure** to target a 15° inner opening. For forward travel use a beam angle of 5–45°. For reverse travel use 135–175°, so 165° targets the same 15° opening in reverse. The two outermost ring layers split and each supplies one end to each half of the rail. Deeper layers stay continuous.

The solver translates the entire rigid rail along the tangent until the innermost rail axis has the nominal miter clearance at the chosen bp. It then fits the remaining axes at independent stations. Discrete cuts can shift the measured opening slightly. The **departure** is the acute angle between the duplex axes. The **turn** follows the incoming ring arm into the outgoing rail. Those arms approach from opposite directions, so a 15° opening on the returning side requires a 165° turn in the algebraic lookup.

For a reproducible example, use a 4 × 4 Revolute with a 320 nm radius and a 30° sweep, a separate 4 × 4 rail of 240 bp, the column− face at bp 256 and the rail start. The 15° target needs a sufficiently gentle bend. At a 49.33 nm radius the outer rail misses the ring in this configuration. Increase the radius or widen the opening.

### Lookup and replay

Drag samples the bent axes and proposes cuts without solving torsions. Full preview screens retained duplexes, transforms each discrete root into the common frame, and queries the existing paired algebraic table by both phases, parity, depth and local angle. The signed curvature enters through the actual relative pose and the two continuous trim residuals. Equivalent lanes reuse a transfer. Exact repeat queries can reuse cached solutions, with clearance checked against the current part.

Apply and replay use recorded per-layer offsets and transfer choices. Each articulated host tail follows the bend frame at its duplex root. The solver checks both directed attachments and measures the resulting O3′–P bonds after bending. Local contact findings are advisory. A closed junction alone does not establish mechanical performance.

## Straight crossbar

**Terminology draft for one end-to-side join.** A fixed crossbar receives the end of a moving stem. Each side of the join has a corner. The straight portions of these same bundles meet at the **residual interface**. The two corners and the residual interface share one stem pose.

[Explore depth and beam angle](explore-join.html) · [Two-page vector PDF](phase-aware-join.pdf) · [Anatomy SVG](join-anatomy.svg) · [Detail SVG](join-details.svg)

Open the HTML file locally to change the example. These diagrams describe ideal axes. They do not assert that any particular bases have been joined or that a routing has passed an atomistic screen.

![A longitudinal section and two transverse sections of an 8 by 8 square join at depth two](join-anatomy.svg)

## A. What the user selects

| Term | Meaning |
|---|---|
| **Crossbar** | Fixed bundle, called the **Side cluster** in Join. Increasing base-pair index defines its forward direction **x**. |
| **Side face** | Selected lateral face of the crossbar. Its outward normal **n** defines zero azimuth. The figures show this setting. |
| **Stem** | Moving bundle, called the **End cluster**. Its selected **end face** can be its start or its end. **s** points away from the junction along the stem in either case. |
| **Attachment** (b₀) | User-selected bp station on the crossbar. **O** is the point at that station on the centerline of the side face. The selected stem end is initially centered there. |
| **Left / right** | The arms extending toward decreasing / increasing crossbar bp, respectively. The left arm approaches along **+x** and the right along **−x**. These names follow the arms as the camera moves, even if an oblique angle places both anchors on the same side of O. |
| **[Azimuth](../../phase_join_residual.md#azimuth-around-the-crossbar)** | Right-handed turn of the join plane about **+x** through the registered face pivot. The selected ports stay fixed. |
| **Beam angle** β | Angle from **+x** to **s** in the rotated plane. At 90° and zero azimuth the stem is normal to the face. |
| **Roll** ρ | Rotation of the stem section around its oriented native axis after aiming the stem. It changes which helices lie on each flank. Record the selected end with the roll. |
| **Axial slide** | A translation of the stem along **s** after initial alignment. Define a positive slide as moving away from O. It changes the available terminal bp and phase on both sides together. |
| **Width** | Direction perpendicular to the join plane. Panel A shows one section at a single width position. Panel B shows the full cross-sections. |

## B. What depth assigns

A **slice** is one plane of helix centers. Sort crossbar slices inward from the side face and stem slices from left to right after applying roll. A **layer** is the depth unit in the Join control. Let **D** denote corner depth in layers and **k** the number of slices per corner. Under NADOC’s current convention, square uses k = D and honeycomb uses k = 2D. Honeycomb has staggered planes. Use measured positions and occupancies for each plane.

| Term | Meaning |
|---|---|
| **Split layer** | A crossbar layer whose central span is opened to receive the stem. Each participating axis supplies two retained **arms**, one on each side. |
| **Through layer** | A crossbar layer that continues straight across the junction. This describes its duplex axis. Its strands may still require local routing. |
| **Flank** | The outer k stem slices on one side. Count inward separately from the left and right edges. |
| **Stem core** | All stem slices between the flanks. These helices stay straight and terminate facing the crossbar. |
| **Corner** | One set of crossbar arms paired with its corresponding stem flank. Both corners use the same depth in this draft. |
| **Arrangement** | The assignment of specific arm axes to specific flank axes. For aligned square sections, the first split slice pairs with the outermost flank slice, then both advance inward. Check transverse registration and polarity for every pairing. |
| **Lane** | One matched crossbar arm and stem axis at one width position. Each lane can carry a scaffold connection and a staple connection. |

For a uniform rectangular section with **H** crossbar slices, **S** stem slices and **W** axes per slice, the through count is (H − k)W and the core count is (S − 2k)W. Each corner has kW lanes. The kW split crossbar axes supply **2kW arms**. These counts assume full matching across the width.

| Depth on an 8 × 8 square pair | Split axes | Through axes | Lanes per corner | Core ends | Ideal core span at 90° |
|---:|---:|---:|---:|---:|---:|
| 1 | 8 | 56 | 8 | 48 | 13.50 nm |
| **2** | **16** | **48** | **16** | **32** | **9.00 nm** |
| 3 | 24 | 40 | 24 | 16 | 4.50 nm |
| 4 | 32 | 32 | 32 | 0 | 0 nm |

A necessary count bound is k ≤ H and 2k ≤ S. If core ends remain, reserve at least one through slice for the residual interface. At full stem depth that interface disappears. The two corners still require a shared clearance check. These bounds do not establish width compatibility, usable lengths or chemical reach.

![Beam angle, two corner turns, ports at one miter, and a residual contact window facing the core ends](join-details.svg)

## C. Which angle enters the Corner lookup

Use a geometric traversal from each crossbar arm into the stem. Strand direction is assigned separately. With **s** = cos(β) **x** + sin(β) **n**, the turns are

- **Left turn** θL = β, from **+x** into **s**.
- **Right turn** θR = 180° − β, from **−x** into **s**.

Thus a 60° beam angle needs a 60° left turn and a 120° right turn. For each corner the **miter plane** is the ideal division between its two arms. Its normal bisects the incoming and outgoing travel vectors. The **miter angle** here is the tilt of that normal from incoming travel, θ/2. In this example the two tilts are 30° and 60°. The plane itself makes the complementary angle with the incoming axis.

**Corner direction** is the local direction of bending around an incoming arm. **Roll** orients the entire stem section. To reuse a Corner lookup, express both lanes in their own right-handed frames with proper rotations and preserve strand polarity. A spatial reflection would reverse DNA handedness.

## D. Where the miter and the strands meet

| Term | Meaning |
|---|---|
| **Ideal joint** J | Intersection of the two untrimmed, registered axes of a lane. In an exact miter, all joints on that side lie on its miter plane. |
| **Hinge and anchor** | Each corner has an outside support line parallel to the width. The **anchor** is a reference point on that line, shown in gold. In this aligned example it lies on the deepest split slice paired with the innermost flank slice. O stays fixed while the two anchors change with depth. |
| **Setback** | Distance along the incoming arm from the anchor station back to J. In an ideal corner it is d tan(θ/2), where d is the perpendicular distance from the outside support within that corner, in nm. The user controls D in layers. |
| **Cut indices** i, j | Last retained duplex bp at the crossbar and stem ends, respectively, in their own native indices. Each can move around the ideal joint during phase-aware trimming. |
| **Port** | One chemical endpoint with a position, local backbone orientation, strand role and 3′ or 5′ polarity. A cut duplex can expose both a scaffold and a staple port. |
| **Port phase** | Angular position of a backbone endpoint around its own helix, measured in the registered frame. A change of cut index changes both phase and axial reach. |
| **Bridge** | One directed 3′-to-5′ connection between compatible ports. Record scaffold and staple connections separately, including zero inserted nt for a direct link. The curves in D illustrate connectivity only. |
| **Seam** | The strand connections crossing one interface. On a corner, the **transition region** includes trimmed duplex tips and the bridges spanning the miter. The ideal plane alone has no thickness. |

### Coordinates used in the draft

For the aligned square example let p = 2.25 nm, with O at the origin and positive y along **n**. The stem's transverse direction toward the right is **q** = sin(β) **x** − cos(β) **n**. A stem axis at signed offset u along **q** intersects the crossbar axis at inward distance r from the selected face at

**J(u, r) = ((u − r cos β) / sin β, −r)**.

For the m-th paired slice counted from the exposed edge, starting at 1, r = (m − ½)p. The left and right offsets are uL = −(Sp/2 − r) and uR = +(Sp/2 − r). Set m = k for the two anchors. At depth 2 and β = 90°, they lie at **(−5.625, −3.375) nm** and **(+5.625, −3.375) nm**. These continuous positions generally fall between bp stations.

At the boundary between split and through slices, set r = kp. For each unturned stem axis, its projected position along the through window is **x(u) = (u − kp cos β) / sin β**. Adjacent positions are spaced by p / sin β. The ideal span of the core measured along the crossbar is **(S − 2k)p / sin β**. This is a geometric footprint. The length of the usable routing window also depends on the existing crossovers, nicks, phase and allowable edits.

## E. What the second solver would handle

The **residual interface** is the contact region between the **core ends** of the stem and the **through windows** of the crossbar. A core end is a terminal duplex. A through window is a local interval of a continuous crossbar axis that can potentially supply strand connections. Only the through helices accessible from the interface are candidates. A strand passing through a window has no free port until an existing nick or an allowed routing operation provides one.

At depth 2 and 90°, 32 core ends face the nearest of six through layers. That nearest layer has eight axes, each with an interval facing four core positions at −3.375, −1.125, +1.125 and +3.375 nm relative to O along the crossbar. Pairing 32 ends with 48 through axes would describe the wrong problem. The relevant choices are **which sites along a window** can accept directed connections and **how the remaining strand ends continue**.

For the proposed method, both corner lookups and the residual routing must agree on a single pose and the available sites. A candidate should report the two corner assignments, any locally changed strand paths, residual connections, open ends, and contacts across the combined interface. The draft leaves the number and topology of those straight connections open.

## F. Using the full-depth square T in NADOC

1. Create an 8 × 8 square crossbar. Extrude a separate 8 × 8 square stem and use **Make Cluster** to give it its own cluster. Turn off adjacent ligation for both operations. Start with straight, unassigned duplexes, one scaffold and one staple per helix. The reference case uses 129 bp for the crossbar and 81 bp for the stem.
2. Open **Tools → Join** and choose **Phase-Aware Join**. Select the crossbar, a side face, the stem and the stem end, in that order. Choose the attachment bp. Try bp 64 for the reference case. Leave at least 24 bp on each side of the attachment and use a stem of at least 33 bp. The actual cuts must also leave enough duplex for both bridges to close.
3. The tool uses a 90° beam angle and four layers per corner. It selects a common stem roll that preserves strand polarity at both corners. In the Full preview, blue marks the crossbar, orange marks the stem and green marks the transitions. Expand **Per-helix changes** to inspect the two cut indices for each pair.
4. **Apply join** records a single Join feature. Check contacts with the viewport clash and piercing toggle. Preview verifies chemical closure. It does not run a whole-design contact screen.

Four crossbar layers split into left and right arms. The other four continue straight through the junction. Each corner takes 32 stem helices and makes 32 scaffold and 32 staple connections. All 64 stem helices turn, leaving zero core ends for residual routing. The resulting 96 scaffold paths and 96 staple paths still need global routing for a finished design.

For this section the anchors sit at (±1.125, −7.875) nm relative to O. The solver registers the stem eight bp from the chosen end and retains the crossbar's fractional station offset. Each corner uses four depths and two strand polarities, giving 16 distinct sets of placement parameters across the join. The feature records the donor, both cuts and both sets of backbone torsions for each set. Replay reconstructs the tails and checks their terminal bonds without repeating the donor search.
