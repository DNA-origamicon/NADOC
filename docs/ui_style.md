# Web UI card titles and chevrons

The December 6, 2026 Option A rollout was reversed at the user's request,
except for the chevrons. The later card-header change below is separately authorized.
Preserve the previous card styles, body typography, spacing,
colors, selection treatments, fieldsets and nested panel formatting. The comparison
figure is a proposal, not an adopted card standard. Native VR controls are excluded.

Use the shared icon registry for web disclosure chevrons: 16px, right when closed
and down when open. Use `setDisclosureIcon(element, open)` or
`setDisclosureLabel(element, open, label)` from `ui/primitives/disclosure.js`.
String renderers use `disclosureMarkup(open)`. Existing rotating SVG controllers
retain their original rotation conventions. Menu, sidebar and sheet controls use
the corresponding directional registry icons.

`styles/disclosures.css` replaces native details markers with the same shape,
without overriding summary typography, padding or body styling. Do not add a
second marker. Preserve established labels, layout, controls and collapse state.
The desktop-to-VR job bridge recognizes the disclosure state attribute while
retaining its existing native presentation.

Reuse existing tokens, component classes and primitives for other UI styles;
do not globally restyle cards through the chevron stylesheet.

## Card headers

Subsequently authorized December 6: unify card title fonts and header backgrounds.
Titles use Inter, 13px, weight 700, white, normal tracking and the label's written
case, matching the right sidebar title controls. Headers use the existing left
sidebar card tint: rgba(177, 186, 196, 0.05), increasing to 0.09 on hover.
Use the `--card-title-*` and `--card-header-background*` tokens with shared
`.ox-card__header`, `.panel-section__header`, or `.panel-section > h2` styles.
This does not change card shells, padding, body typography, or native VR controls.

## Sidebar navigation

Each sidebar type has one open column per edge. Selecting it again moves the
existing column closest to the canvas (rightmost on the left edge, leftmost on
the right), preserving its width and live controls. Both edges render in normal
CSS row order; right-side insertion is handled by the controller, not `row-reverse`.
Verify screen coordinates as well as DOM order when changing this behavior.
Saved duplicate columns are
coalesced. New and existing parts start with only Feature Log on the left and
Visualization on the right, regardless of the prior saved layout. Additional
panels may be opened during the session. Native VR controls are unchanged.
