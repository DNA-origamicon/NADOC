# Brace

**Tools → Brace** adds one straight beam between two existing side faces in a part. For separate beams, pick the fixed cluster first. The second cluster rotates and translates to meet the new beam. A connected miter keeps both arms fixed. One **Apply Brace** records the beam and both joins together. One **Undo** removes the entire operation.

[Attachment sites and angles](01-attachments.png) · [Shared register and footprint](02-paired-joins.png) · [Phase-Aware Join](../phase-aware-join/README.md)

## Using the tool

1. Start with native, unrouted beams with adjacent ligation off and no assigned sequences. Use **H · Separate** for independent beams or **A · Corner** for two arms of a miter. The icons show the hosts in blue and the new brace in gold. The A icon shows a right angle at the lower left. The existing corner determines the actual angle. If only one style is available, Brace selects it automatically. Otherwise, select a style to filter the list or pick a cluster first. Hover over the first cluster for the same highlight as Join. Select the cluster, its side, the second cluster and its side, using the viewport or the lists. Selected clusters appear as cylinders. A face click sets the station along the host. **Center** resets each attachment independently.
2. Selecting the second face starts the preview immediately. Brace uses the footprint with fewer occupied sites. Face 1 wins ties. Holes and lattice parity are preserved. Use **Change faces** to revisit a selection.
3. For an H, enter the absolute bp position on each host under **Attachment locations**. The **Fixed** and **Moving** fields are independent. Use the two angle sliders or enter degrees. Each angle runs from the increasing bp axis of its own host into the brace. Both default to 90°. **Brace length** is the total number of bp before end cuts. **Auto** estimates it from the original face spacing and the depth allowances. Enter a whole number to lock the length while adjusting angles. For an A, enter the distance along each arm under **Offsets from apex**. Both fields count bp away from the apex. For a corner at bp 160, an offset of 80 bp on each arm places the attachments at bp 80 and 240. The angles and length follow from those positions and appear in the preview.
4. Set **Depth (layers)** separately for each attachment. Depth counts the layers used by each flank of that join. Enter positive whole layers on square lattices. On honeycomb (HC), use increments of 0.5 layer, one projected plane per step. Clear either field to let **Auto** choose the deepest compatible fit for that end. The preview lists the two resulting depths in row order. **Center** changes the location only.
5. For an H, **Brace + moving** rolls both around the brace axis relative to the fixed cluster. **Moving only** rolls the second cluster about that same axis relative to the brace. Both selectors offer Auto and quarter-turns. A disabled option marked **polarity** would bring like ends together. **No fit** indicates an unavailable registration. Change faces or edit the footprint to try a different set of ports.
6. Optionally choose **Edit cross-section**. The popup switches to the lattice while the 3D view stays available. Click to toggle a site or drag to paint. Press Tab on the lattice to switch to box selection. Drag right for fully enclosed sites and left for touching sites. Scroll to zoom, middle-drag to pan and use **Fit** to recenter. **Clear** empties the lattice. **Restore Face** loads the original default. **Discard** restores the section from before you opened the editor. **Done** keeps the edits and requests a complete fit.
7. During painting, blue cylinders show the hosts and gold cylinders show the current footprint. A partially painted section can temporarily lack compatible ports. The display uses the last registered frame while you finish drawing. A complete fit for the current inputs and part revision is required before **Apply Brace** becomes available.

**H** connects two independent beams. **A** connects the two rigid arms of an existing Phase-Aware Miter. NADOC represents the arms as separate selectable clusters. Brace checks their existing directed miter connections to identify the shared apex. An angled pair without those connections is still H.

When a scaffold or staple would become circular, Brace keeps the apex and both new joins intact. It opens each closed path once at the midpoint of the longest retained brace domain on that path. For odd lengths the two pieces differ by one bp. The feature records both terminal positions and the direction. A midpoint that overlaps a fitted tail is rejected.

### Reading the limits

- Leave **24 bp on both sides** of each attachment across the whole host section. On a straight 161 bp beam numbered 0–160, the available locations start at 24 and end at 136. On a miter, the shortest occupied arm sets the limit near the apex. Hover over either field for its range.
- A **red location or offset** identifies the attachment that needs attention. For a fractional or out-of-range entry, the status shows the whole-bp interval. For a cut reaching the apex, increase the highlighted offset. Both fields turn red when the two offsets together leave too little room for the joins or midpoint nick.
- The **H angle sliders** use the same [angular limits as Join](../../phase_join_residual.md#angular-limits). Red ends of the track mark angles outside the estimated range. Hover over a slider to read the limits. Moving an attachment near one end can narrow just one side of the range. Entering an unsupported angle shows the available interval and disables Apply. Move the highlighted location toward the middle or choose an angle inside the interval.
- Each slider uses its own host and the painted brace section. The fixed side tests the start of the brace, and the moving side tests its end. The estimate accounts for the selected depth, roll, available stock and square-lattice return sites or staggered honeycomb planes. Auto uses the preview's resolved depth and stock length. These limits check one end at a time. The complete fit still has to place both cuts on the same beam without overlap.
- **A** derives the angles and length from the existing apex and the two offsets. A numeric offset can lie within its own range and still fail the combined fit.

### When the depth leaves an inner core

A shallow join can leave part of the brace cross-section outside both flanks. Phase-Aware Join routes these inner strands and connects the remaining staples. The preview lists **Forced staple links** for each end when present. These counts refer to staple connections. The [bond review](../../design_bond_review.md) counts every realized backbone edge, including edges through inserted bases. A shallow fit can exceed the 20% review threshold even with all measured edges within the distance limit. Review flagged designs before publication.

## Editing and removing a brace

Every new brace owns a separate cluster containing only the new beam. It takes the first unused numbered name, just like Extrude. If Cluster 1 and Cluster 2 exist, the brace becomes Cluster 3. The feature log still calls the operation **Brace**. Renaming the new cluster leaves both hosts alone. Replaying older version 1 and 2 features preserves their original **Brace** cluster name.

In the feature log, select the pencil on the Brace row. The tool restores both original face selections, the painted section, and the attachment settings from the part as it was immediately before that feature. Change the controls or use **Change faces**, then choose **Update Brace**. The updated preview includes later operations replayed against the replacement. The Brace keeps its feature ID. Cancel leaves the original history untouched.

**Delete** removes the Brace and replays the surviving features. Normal dependency checks apply if later work needs the brace. **Revert to before** removes the Brace and every later feature. Both restore the prior host geometry. **Undo** reverses either action.

## Geometry and replay

| Symbol | Meaning |
| --- | --- |
| Fᵢ, bᵢ | Side face and attachment station on host i |
| Oᵢ, zᵢ | World position of the face center at bᵢ and increasing host bp direction |
| L, u | Clear distance along the brace and unit direction from the fixed end toward the second end |
| θ₁, θ₂ | Angles from z₁ to u and from z₂ to −u |
| S, ρ | Painted lattice footprint and shared world roll |
| Dᵢ, Pᵢ | Corner depth and registered hinge at each end |
| pᵢ, r | Distance in bp from each stock end to its pivot and axial rise per bp |
| k, N | Number of rises between pivots and total stock length before trimming |

[Registration](../../../backend/core/brace.py) tries compatible depths and quarter-turns for both ends. The first end uses the start of the new beam, the second uses its end. Both use the same world orientation and compatible polarity.

### H with a moving second cluster

Let R₁ map the fixed cluster into world coordinates, and let Q₁ and Q₂ be the rotations from the stock to each local Join frame. The common rotation B and the required rotation R₂ of the moving cluster satisfy

    B = R₁ Q₁
    R₂ = B Q₂ᵀ
    u = B (0, 0, 1)
    P₂ = P₁ + (N − 1 − p₁ − p₂) r u

For a local hinge h₂ and the second cluster’s existing pivot c₂, its translation is P₂ − c₂ − R₂(h₂ − c₂). This accounts for the chosen side, station, lateral registration and angle on each end. A 20 bp increase in stock length moves that cluster 20 rises down the brace when the selected registrations stay unchanged. Version 2 records the new transform together with the stock transform and both joins. Version 1 histories retain their original two fixed poses.

The roll selectors use the positive brace axis from the first join to the second. A manual near turn t₁ sets the first Join roll to t₁. A manual far turn t₂ sets the second Join roll to −t₂ modulo four because its rotation is transposed in R₂. Auto chooses the compatible reference pair before manual overrides. Changing one selector therefore leaves the other end’s relative roll unchanged. Both requested turns and the resulting local rolls are recorded and checked during replay.

Each end uses the same square or honeycomb port checks as Phase-Aware Join, including core returns. These checks exclude 5′–5′ and 3′–3′ contacts. A successful screen is provisional. The complete fit must also preserve directed 3′ to 5′ links, strand classes, disjoint cuts and any existing apex. No manual roll is silently substituted.

### A with a fixed apex

The selected inward-facing sites must share compatible Join planes. For aligned hinges the solver sets

    d = (P₂ − P₁) · u
    k = round(d / r)
    N = 1 + p₁ + k + p₂
    ε = (d − kr) / 2

Advancing each pivot by ε toward the opposite pivot gives one integer register. Each end receives its signed axial correction in the existing phase-aware corner lookup. The end-2 station counted inward by j maps to N − 1 − j. No host transform changes.

[Track composition](../../../backend/core/brace_tracks.py) intersects the retained intervals, preserves directed edges, checks that cuts do not overlap and opens any cycles. The [feature](../../../backend/api/part_brace.py) records the original sites, painted cells, lookup digest, fitted transfers, pose, cuts, roll, routing choices and nicks. Apply and independent replay reconstruct the selected registrations without repeating the search.

## Current scope

Square and honeycomb side faces require compatible registrations. Independent clusters may start in different planes. The existing Join limits require at least 24 bp on each side of an attachment, 33 bp of stock and angles from 5° through 175°. The solver can reject asymmetric footprints, incompatible polarity, insufficient duplex or overlapping cuts. It works on straight hosts and on the arms of one native miter. Terminal faces, arbitrary curved or skew hosts, a second brace on an already braced arm and pre-routed parts are outside this version. A successful preview establishes the fitted topology and pose. Whole-model atom contacts and ring piercing require separate checks.

## Reproduction

- [Backend cases](../../../tests/test_brace.py) exercise two independent extrusions, an existing miter, unequal oblique beams, honeycomb, stale inputs, native preview agreement, apex stability and independent feature replay. Run `just test-focused tests/test_brace.py`.
- [Browser cases](../../../frontend/e2e/brace.spec.js) use a 4 × 4 square section. H uses 161 bp hosts offset by 20 rows, at stations 80 and 80. A starts with a 321 bp beam mitered at 160 through 90°, at stations 80 and 240. The Join baseline uses the H stock and one end-to-side join. The H and A history tests use 2 × 2 square and honeycomb sections and exercise Edit, Revert, Undo and Delete from the feature log. Honeycomb tests use sides `hc-6` and `hc-0` for H and the inward `hc-6` sides for A. They paint and restore a cell, apply with depths 1 and 0.5, then edit to 0.5 and Auto.
- For three warm trials after the first interaction run `NADOC_BRACE_REPEATS=4 just validate-safe frontend/node_modules/.bin/playwright test --config frontend/playwright.config.js e2e/brace.spec.js --workers=1 --trace=off`. Use an isolated NADOC_WORKSPACE for these part editor tests. The suite uses one Undo between repetitions. With the repeat variable unset, the test drives the visible controls, checks the 16 → 15 → 16 cylinder count in the popup workflow and captures browser screenshots. In timing mode it dispatches DOM actions on the same page, discards one warm-up, and includes two animation frames after Apply becomes available or the tool closes. The current warm trials begin at the last face choice and use the default footprint. A repeat must have the expected feature in the active part.

## Honeycomb depth and timing checks

On 15 December 2026 the 4 × 4 HC cases used a first depth of 2 and a second depth of Auto, which resolved to 2. The Phase-Aware Join control used depth 2 on the same H hosts, from `hc-6` to the start of the second beam. Each trial called the live preview, complete preview and Apply routes separately with native geometry enabled. Apply returned the same compact geometry as the complete preview.

| Backend median | Live cylinders or Join drag | Complete preview | Apply |
| --- | ---: | ---: | ---: |
| Phase-Aware Join | 29.3 ms | 370 ms | 531 ms |
| Brace H | 17.7 ms | 931 ms | 826 ms |
| Brace A | 18.6 ms | 799 ms | 771 ms |

After one warm-up at bp 80, six trials used bp 77, 78, 79, 81, 82 and 83 on the first host. The second H station matched the first. The second A station was 320 minus the first. Each trial reopened the original recorded source in an isolated editor session. The order of the three tools rotated across trials. Varying the stations prevents repeated Apply calls from reusing an identical displayed result. A simulation was active during these checks.

Live feedback and Apply were within the approximate 2× Join target. The complete fit before Apply took 2.51× Join for H and 2.16× for A. These timings exclude browser rendering and HTTP. Shallow depths that require extra staple routing can have different costs.

## Moving the second cluster during an H edit

On 15 December 2026 the provisional H preview took a median **12.43 ms** with length set to 172 bp and **14.02 ms** with Auto. Phase-Aware Join took **27.20 ms** in the same backend test. The H test paired Side 3 with Side 2 and kept the moving angle at 110°. Each series used the same 4 × 4 hosts, one discarded 90° request and seven angle changes from 75° to 81°.

These times cover the preview route only. Brace returns the rigid cylinder placement during motion. Join also fits partial backbone paths. Neither timing includes browser drawing, a complete two-end fit or Apply.

## Initial performance measurements before moving-cluster controls

Compare live feedback during an edit with [Join's drag preview](../../phase_join_residual.md#moving-and-settling-the-beam-angle). Compare Apply completion with Apply completion. The goal for each is roughly twice the corresponding Phase-Aware Join median. These are development targets, with no authoring time limit.

Join draws provisional axes locally and requests a lightweight fit during motion. The first Brace prototype waited 100 ms after a station edit and requested the complete fit. Current H edits request a provisional rigid pose and settle to a full fit. The measurements below predate that change. The browser trials below measure readiness to commit, so they cannot establish live feedback latency.

Direct timings of the preview route on the same 4 × 4 examples on 15 December 2026 exclude HTTP transport, UI delays and rendering. The first call per series was excluded. Drag used stations 77 through 83, and full fits used the stations above.

| Backend operation | Warm samples | Median |
| --- | ---: | ---: |
| Phase-Aware Join drag | 7 | 28.87 ms |
| Phase-Aware Join full | 3 | 374.94 ms |
| Brace H full | 3 | 781.94 ms |
| Brace A full | 3 | 781.50 ms |

The corresponding provisional backend target is about 58 ms. Visible live feedback still needs an input-to-first-updated-frame measurement for both tools.

## Full browser workflow

The 15 December 2026 trials used headless desktop Chromium with software WebGL, a 0.6 device scale factor and one worker. Each row below reports the three warm samples in milliseconds after discarding one initial trial. The preview starts at the last face choice for Join and the Preview action for Brace. Apply starts with the first press. Measurements include any refit that occurs in that interval, including after a save acknowledgement. The committed feature and case must match the request.

| Operation | Preview samples (ms) | Apply samples (ms) | Preview median (s) | Apply median (s) |
| --- | --- | --- | ---: | ---: |
| Phase-Aware Join, earlier run | 9,069 / 9,905 / 5,916 | 3,197 / 2,860 / 2,868 | 9.069 | 2.868 |
| Phase-Aware Join, final run | 9,271 / 22,924 / 24,541 | 3,071 / 2,878 / 3,123 | 22.924 | 3.071 |
| Brace H | 12,942 / 5,091 / 12,584 | 3,377 / 4,299 / 4,086 | 12.584 | 4.086 |
| Brace A | 5,123 / 5,241 / 3,483 | 4,768 / 3,698 / 3,770 | 5.123 | 3.770 |

Both Apply medians were under twice the faster observed Join Apply median (5.736 s). The browser timings include frame scheduling and possibly repeated fits. The test did not attribute the delay to individual stages. The large variability in Join timings, shared workstation load and small sample sizes limit the comparison. The H run logged a transient SQLite display-cache write lock. Geometry remained available. Neither final Brace run needed reconfirmation. The earlier Join run used a pointer-driven first interaction before timing the same three DOM trials. The final run used a DOM warm-up and waited for a stable enabled button after any revision refresh.

The H fixture used two 90° joins, 145 bp of stock and no nicks. The A fixture used 45° and 135° joins, 131 bp of stock and 16 midpoint nicks.
