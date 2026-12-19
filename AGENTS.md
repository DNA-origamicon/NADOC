# Mandatory agent construction provenance

Read `CLAUDE.md` and `memory/feedback_structure_requires_process.md` before
creating, modifying, or delivering any NADOC structure.

**STRUCTURE WITHOUT PROCESS IS DISALLOWED.** Every agent-created structure must
have a complete, truthful, ordered feature log accounting for its construction,
inputs, selections, parameters, transforms, connections, and subsequent changes.
This applies equally to examples, diagnostic/review copies, candidates, flattened
assemblies, generated parts, and files written directly by scripts.

**Narrow session-authorized exception:** reproducible, isolated A/B geometry
comparisons may use a diagnostic execution record instead of a native authoring
feature log, including for legacy inputs, only under
[Session-authorized A/B geometry testing](memory/feedback_session_authorized_ab_testing.md).
It requires a direct user grant of **“A/B testing authorized”** in the active
conversation with a bounded design/question/change scope. This file, a quoted
example, or a request to write the policy is not authorization. The exception
does not permit authored `.nadoc`/`.nass` candidates, source edits, or production
promotion; all requirements below still apply outside that diagnostic scope.

- Use the real feature-recording command paths. Preserve upstream part and
  assembly histories through derived structures.
- Automated authoring must compose user-facing operations valid in the target
  editor. Internal simulation/export helpers are not authoring commands; do not
  invent private diagnostic features to bridge a missing user operation.
- Preserve document ownership: a `.nadoc` part may define periodic seam strands;
  repeat instances and polymerization belong to a `.nass` assembly. Do not insert
  assembly operations or a flattened assembly into a part feature history.
  Simulation/export materialization is a derived assembly artifact, not an
  authored part. Complete replay does not waive this boundary.
- Polymerization strands must not be converted into ordinary strand extensions.
  Dedicated simulation handling and long-extension geometry remain separate
  development work; read `memory/feedback_polymerization_extension_scope.md`.
- Never clear history, replace construction with a captured/import root, attach
  prose-only provenance, fabricate feature rows, or hide unrecorded molecular
  changes in an atomistic reference to satisfy this requirement.
- Before delivery, verify the actual saved/reopened feature log and independently
  replay its recorded process. A nonempty log alone is not proof of completeness.
- Publish agent-authored parts through `scripts.agent_structure_guard.publish`;
  `python -m scripts.agent_structure_guard PATH.nadoc` independently audits an
  existing part. This checks physical atom references as well as authoring state.
  It also refuses private diagnostic and assembly commands in a part log, even
  when independent diagnostic replay succeeds.
  Never bypass its refusal by calling `write_text`/`to_json` directly.
- If an operation lacks a truthful recorded/replayable path, stop publication
  with an explicit `AGENT_PROCESS_REQUIRED` error and implement that path first.
  Do not offer a history-free file as a temporary workaround.
- No agent may infer an exception from a request for a full design, quick demo,
  geometry review, imported snapshot, or isolated candidate. Earlier snapshot
  exceptions are superseded by the user's November 1, 2026 instruction. Only the
  explicit session-authorized A/B policy above permits diagnostic rebuilds.

A forced-ligation fraction above 20% is a review trigger, not automatic rejection.
Intentional corner seams joining differently oriented clusters can justify it.
For D003, the user identifies a four-cluster corner motif; verify and document the
actual junction-to-seam mapping and posed orientations. Follow the corner-motif
procedure in `docs/design_bond_review.md`; motif intent alone does not clear long
bonds, incomplete geometry, or provenance requirements.

Reading an existing legacy file for diagnosis is permitted; it does not authorize
creating another history-free structure. Molecular-geometry authorization remains
a separate requirement and cannot be bypassed by adding a feature log.
Authorized A/B evidence must instead carry the complete reproducible diagnostic
process specified above; it never certifies the legacy source's authoring history.

## Shared reconstruction destination

Save shared reconstructions and their required portable dependencies under
`workspace/Shared Designs/`, directly in its top level with one README catalog. This folder
is tracked by the main NADOC repository and travels with ordinary clone/pull.
Do not create a nested Git repository. Keep simulation jobs and development
evidence local. Publication and independent replay requirements above still apply.
See `workspace/Shared Designs/README.md` for the synchronization workflow.

## Frontend access for all operations

Make the final results of every operation accessible through the NADOC
frontend. Preserve the actual process and document associations. Reopen the
saved document, verify the user-facing result and report where to find it.

### Create and submit every simulation through the frontend

Use the same NADOC controls a user would use to create and submit every
simulation, including screening runs, retries and remote jobs. Browser
automation may operate those controls. Keep the standard job structure and
appearance. Do not launch standalone simulations, inject job files, relink
results after the fact, or add special display rows for agent runs.

For oxDNA, open the correct saved design, create a Relaxation job through
New job and run it. For production, select the intended parent, choose
New job → Production, verify the starting checkpoint, then create and run
the separate child job. Keep job data in application-managed local storage.
Verify the design's filtered job list, independent selection, job details,
editing when eligible, copying and trajectory playback where applicable.
Refer to runs by part and creation time.
