---
name: project-session-recovery
description: Backend restart/disconnect resilience + planned multi-document support; Phase 1 shipped 2026-05-23
metadata: 
  node_type: memory
  type: project
  originSessionId: d4ba1455-c6ab-4945-b1f6-7a6068c94aad
---

# Editor lifecycle resilience + multi-document (session recovery)

## Topic navigation and current boundaries

Reorganized October 17, 2026. Read the retained contracts here, then only the
matching detail below. Dated results and old handoffs are not new verification
or authorization; current user instructions and `CLAUDE.md` take precedence.

## External repair versus recovered sessions — 2026-12-12

The December 9 Plasmonic repair published a verified 14-command file while a
shared recovery owner retained the older revision. A fresh server restored that
owner; opening the file joined it, and later autosave reported branch divergence.
The shared owner is authoritative over per-window caches, not external saved
files. Startup now compares both: exact saved ancestors adopt the newer file;
conflicting unsaved edits remain preserved and are refused before editing.
An observed save cursor plus exact revision-content verification preserves
intentional unsaved Undo. Invalid cursor files grant no such exception.
Live reopening also refuses an unobserved conflicting saved revision instead of
silently joining the stale owner. Ordinary shared editing, new loadouts and Undo
remain supported. Regression coverage is in `test_shared_part_cache.py`,
`test_shared_part_sessions.py`, and `test_part_session_recovery.py`.

User explicitly chose the saved Plasmonic version and discarded recent attachment
edits. All four live handles and their persisted recovery owner were restored to
14 commands. Actual browser reopening and File → Save passed (HTTP 200, saved
badge, no page errors); construction and molecular state remained unchanged.
Compact evidence and the preserved original owner bytes are local under
`.development-artifacts/plasmonic-save-recovery/`.

## File Settings — 2026-11-13

`File → Settings…` adds browser-local autosave enablement and save-delay controls,
shared by part and assembly workspace write-back in `app/lifecycle.js`. Session
recovery remains independent. Pending writes check autosave again before starting;
explicit File Save remains available. Full preference scope and persistence are
recorded in [application settings](../docs/settings.md). This does not introduce
recovery retention/version-backup controls or alter simulation workflow.

## Close-session display lifecycle — 2026-10-08

- Desktop `api.closeSession()` sends `docHeaders()` on DELETE `/design`; omitting
  the header cleared the default slot while retaining the active tab's document.
- `api/document_request_scope.js` retires this tab's `/design` responses on
  `nadoc:document-reset`. Pending GETs abort; saves/mutations are not interrupted,
  but their late responses cannot restore the closed document. Geometry calls
  from delayed callbacks skip the empty welcome screen. Browser cancellation
  does not forcibly interrupt the backend's synchronous geometry computation.
- Readiness visibility and refresh follow the actual welcome-screen visibility
  through `shared/welcome_visibility.js`: suppress the widget and stop polling
  until the editor opens, including reloads with a retained design object.
- Regression coverage: `client_session_close.test.js`, readiness controller and
  visibility tests, and the smoke Close Session case (delayed geometry, cancellation,
  document-scoped deletion, readiness polling interval and reload).

Plan file: `~/.claude/plans/we-need-to-better-elegant-cerf.md`. Two phases.
Direction chosen by user: resilience now, true multi-document later; **silent
server-side recovery** on restart; eventually **each editor owns its document**.

<a id="phase-1--shipped-2026-05-23-single-document-resilient"></a>
- [Phase 1 — SHIPPED 2026-05-23 (single-document, resilient)](details/project_session_recovery/01-phase-1--shipped-2026-05-23-single-document-resilient.md#phase-1--shipped-2026-05-23-single-document-resilient)

<a id="phase-2--shipped-2026-05-23-multi-document-backend"></a>
- [Phase 2 — SHIPPED 2026-05-23 (multi-document backend)](details/project_session_recovery/01-phase-1--shipped-2026-05-23-single-document-resilient.md#phase-2--shipped-2026-05-23-multi-document-backend)

<a id="follow-up-fix-2026-05-23--cross-contamination-between-open-files"></a>
- [Follow-up fix 2026-05-23 — cross-contamination between open files](details/project_session_recovery/01-phase-1--shipped-2026-05-23-single-document-resilient.md#follow-up-fix-2026-05-23--cross-contamination-between-open-files)

<a id="follow-up-fix-2026-05-24--part-editors-clobbered-each-other"></a>
- [Follow-up fix 2026-05-24 — part editors clobbered each other](details/project_session_recovery/02-follow-up-fix-2026-05-24--part-editors-clobbered-each-other.md#follow-up-fix-2026-05-24--part-editors-clobbered-each-other)

<a id="follow-up-fix-2026-05-27--surface--atomistic-reps-broken-missing-docheaders"></a>
- [Follow-up fix 2026-05-27 — surface + atomistic reps broken (missing docHeaders)](details/project_session_recovery/02-follow-up-fix-2026-05-24--part-editors-clobbered-each-other.md#follow-up-fix-2026-05-27--surface--atomistic-reps-broken-missing-docheaders)
