---
name: Review every new UI against NADOC style
description: Mandatory visual review of colors, typography, spacing, controls and visibility before delivering new UI.
type: feedback
status: active
authority: canonical
---

# Review every new UI against NADOC style

## Chevron-only standard — December 6, 2026

The user rejected the applied Option A styling and requested restoring everything
except the chevrons. Preserve existing card borders, gradients, colors, spacing,
typography, fieldsets, nested panels and selection treatments. Only shared SVG
chevrons and native disclosure markers remain standardized. See
[the chevron reference](../docs/ui_style.md). Native VR controls remain unchanged.
Do not reapply the broader Option A proposal.

Subsequent explicit authorization: unify card title fonts with right-sidebar
white 13px bold titles and apply the left-sidebar gray header tint. Shared card
header tokens/styles implement this narrow change; preserve other card styling.
See `docs/ui_style.md` for the adopted header values.

User instruction, November 25, 2026: every new UI must be reviewed for proper
coloring, font, spacing, visibility, and overall match with existing NADOC style.
Apply this to buttons, number/text boxes, dialogs, and all other new surfaces;
do not wait for the user to request a styling correction.

Reuse the shared tokens in `frontend/src/styles/tokens.css`, component classes
in `components.css`, and established UI primitives. Avoid bespoke hardcoded
palettes and unstyled browser controls. Review primary/secondary/destructive
buttons, readable input values and labels, focus/hover/disabled/error states,
consistent typography and spacing, alignment, contrast, and viewport fit.

Inspect the rendered UI in every host where it appears (including 3D and cadnano
for shared dialogs), at normal viewing size and a constrained viewport. A unit
test pass alone does not establish visual consistency or visibility. Correct
mismatches before delivery and report any unverified visual boundary explicitly.

## Explicit standards clarification — December 4, 2026

All NADOC buttons and popups must conform to the existing templates/standards,
including popup placement, borders, font family/size/weight/color, and dropdown
menu backgrounds and text. This applies to settings gears and small presentation
controls just as much as primary tools; browser defaults are not a substitute.

- Use `ui/primitives/button.js` and the shared icon registry for action/icon
  buttons; use the established size and variant classes rather than custom colors.
- Use `ui/primitives/modal.js` for centered modal settings, with its shared
  header, close button, body, footer, backdrop, and viewport limits. For floating
  CAD tools use `ui/tool_popup.js`; for anchored popovers reuse the relevant
  placement helper and its viewport clamping. Choose the existing interaction
  template before implementing placement; do not invent offsets or modal chrome.
- Use `styles/tokens.css` and `styles/components.css` for borders, radii, shadows,
  spacing and typography. Use `.input`/`.select` and their size variants. Style
  dropdown options as well as the closed select: readable theme foreground and
  background, never an accidental light browser menu in the dark NADOC UI.
- Scope feature-specific layout CSS narrowly; do not override shared components
  globally to fix one popup. User-selected illustration/arrow colors are content
  preferences, separate from UI chrome and its theme tokens.
- Inspect the actual popup open in the app at normal and constrained sizes:
  placement, clipping, borders, labels, buttons, focus, and dropdown coloring.
  Verify Escape/close behavior and focus return to the invoking control.
