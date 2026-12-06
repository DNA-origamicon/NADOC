# Cloud video startup audit — December 5, 2026

Scope: code review of worker startup, scene preparation, runtime freezing and
native-package recovery. No cloud rental, production render, molecular edits or
new molecular documents. Historical cloud mismatch is not independently reproduced
by this audit.

## Findings and changes

1. **Historical 241 versus 7 meshes:** project records identify the extra 234
   meshes as helix-axis cylinders reappearing after a design rebuild. The current
   `design_renderer.js` stores `_axisArrowsVisible` and reapplies it after building
   each controller. `photo_mode.js` suppresses axes before activating lighting.
   The existing regression is a source-contract test, not a repeated-start GPU
   image comparison. The December 1 project record reports prior real capture
   agreement; the November 30 cloud trials remain historical evidence.
2. **Readiness could accept an unrelated server.** The worker previously polled
   `/docs` and the UI URL without checking whether its own processes survived.
   It now checks both ports are free before spawning, checks child exit/spawn
   errors around readiness requests, and bounds each request. This prevents the
   ordinary occupied-port case from loading the frozen document into an existing
   application's API. There remains a narrow bind race between releasing the
   port probes and child binding; these checks are not cryptographic service
   identity verification.
3. **Native recovery silently defaulted a missing offset to zero.** A package
   prepared for a suffix could be mirrored onto the wrong outer frame indices.
   Recovery now requires a readable explicit integer offset and a package frame
   count equal to the remaining outer frame count. Invalid records fail before
   native resume or frame mirroring. Older incomplete records need investigation;
   they are deliberately not guessed or rewritten.
4. **Native recovery selected the first resumable directory.** More than one
   eligible retained package now fails explicitly instead of depending on
   filesystem enumeration order. Ordinary single-package recovery is unchanged.

Both cloud and backend-local exports use `worker.mjs`. Both renderer branches
share document/representation preparation. `prepareVideoView` waits for document
load readiness and matching design ID, awaits representation selection and tracked
geometry, and checks the final menu selection. Cloud retries verify frozen input
and runtime hashes. Existing frozen archives deliberately retain their old code;
these fixes apply to newly frozen exports, not retroactively to historical jobs.

## Remaining fidelity and judgment questions

- The exported spec captures document, animation, Appearance, camera,
  representation, global coloring and EM options. It does not capture the full
  transient editor view: hidden staples, strand isolation, representation size
  sliders and other display-only controls are examples. Fresh workers use their
  defaults. Decide whether exports promise the exact visible editor state or a
  documented canonical view. Exact-view semantics require an explicit versioned
  display-state contract applied before representation construction, with tests
  for each supported control. A partial field grab would hide the remaining gaps.
- Document serialization is not a portable dependency closure. Assembly export
  is explicitly rejected; cloud trajectories have a restricted portable package.
  External part references/assets need their own coverage before claiming every
  part is portable. This audit did not inventory every reference type.
- Input/runtime hashes establish identical inputs, not identical rendered scene
  contents. There is no per-frame stable content receipt used to gate recovery
  against a freshly prepared scene. Mesh counts alone miss changes in geometry,
  visibility, materials, transforms and optical fields. A future receipt should
  hash the actual export payload, excluding random object IDs, and compare the
  same frame/time across repeated starts. Starting-scene summaries alone would
  miss animation-driven changes. Such a receipt must be versioned before using
  it to reject existing checkpoints.
- Local trajectory snapshots are rebuilt from source jobs on a later attempt;
  large trajectories are linked, not content-frozen. If source jobs advance or
  change, resumed local preparation is not guaranteed identical. Cloud compact
  packages are hash-checked. Decide whether local exports must reject running
  simulations or retain immutable dependency snapshots across attempts.
- Runtime archives freeze application code, but fresh cloud installation still
  includes system packages and renderer setup. Input/runtime identity is not a
  guarantee of byte-identical pixels across GPU/driver/runtime environments.

## Verification

Focused frontend run: 32 tests passed across worker view, design renderer and
initial startup tests. After adding child-process failure coverage, all 3 startup
tests passed again, including a real localhost port collision. The sandbox blocks
socket binding; that focused rerun used approved external execution. Existing
axis coverage is a source check. Worker JavaScript syntax was checked.
The focused backend runtime-packaging regression passed (1 test), including
the new worker helper in the frozen archive.
No full app flow or cloud rendering was run; no visual-determinism claim is made.
