# Part opening — December 3, 2026

The under-five-second goal for **every** part below 16,000 bases is not yet met.
Fresh-launch initialization, rather than the small part's geometry calculation,
is the main remaining cost. Do not report the file-load dialog's shorter duration
as the user's complete wait: an early welcome click precedes that dialog.

## Changes

- Welcome starts editor fetching once its lightweight panel is mounted, alongside
  the authoritative file-list request. Vite warms the editor graph at server start;
  a low-priority development module preload fetches the entry without executing it.
- An explicit early part click starts canonical `/library/open-part` and
  `/design/geometry` requests through `shared/prepared_part.js`, using the same
  tab document identity, while the editor initializes. No topology is published
  to the frontend until both are ready and the ordinary file-open reset runs.
  Prepared data is consumed once without opening the server document a second time.
- Entry-module input buffering retains shortcuts/menu clicks even before the
  asynchronous welcome module arrives. Early file/menu/keyboard actions remain
  exclusive through handoff, including
  when editor initialization finishes before the server response. Errors surface
  without retrying the open mutation.
- Ordinary part imports and opens apply topology and matching geometry together.
  Recovery serialization waits until after paint. Feature-history backfill,
  validation, saved positions, identity reconciliation and native geometry remain
  intact; no scientific calculation or molecular data was changed.
- The welcome-to-runtime text styling handoff replaces the old observer. Mutation
  batches scan inserted subtrees and repeated style updates once.

## Measurements and acceptance

Local headless Chromium, Vite source modules, fresh browser context for each part,
serialized tests. Time starts at an immediate welcome-row click and ends at the
existing first-uncovered-render diagnostic. Latest strict run (before the follow-up early-input buffering fix):

| Existing input | Displayed bases | Click to visible render | Five-second budget |
| --- | ---: | ---: | --- |
| `2hb_1xT` | 94 | 4.66 s | Pass |
| `18hb` | 14,172 | 4.92 s | Pass |
| `Hinge` | 13,999 | 6.80 s | **Fail** |
| `corner_test` | 6,276 | 5.40 s | **Fail** |
| `18hb2` | 15,504 | 5.71 s | **Fail** |

Earlier iterations ranged around 4.4–5.0 s for the small part and 4.6–6.8 s for
larger examples; timings remain load-sensitive. An already-initialized editor
imported the small part in about 0.6 s. Its separate fresh-Python geometry profile
was 0.54 s including imports. These observations agree with the user's report
that the long delay occurs mainly after a fresh launch.

The browser harness reads the existing source bytes and substitutes the ordinary
import endpoint at the file-read boundary. It exercises welcome, reset, scene
publication, camera fit and real render completion, while suppressing saves.
It verifies unchanged source bytes and no page errors. It excludes workspace
identity migration and linked simulation-data access, and does not certify all
possible designs, GPU drivers, backend loads or uncached special geometry.
The benchmark intentionally retains its failing five-second assertions.

Reproduce with the local inputs present:

```bash
NADOC_HISTORY_E2E_CONFIG=playwright.part-load.config.js \
  scripts/validation_guard.sh .venv/bin/python scripts/run_deformation_history_e2e.py
```

The dedicated config and spec use the isolated launcher, which inventories and
removes its workspace, project stores, browser profile, Vite/Numba caches and test
output even after failures. The spec skips outside that launcher or when a local
input is absent. No diagnostic structure is authored or published.

The real-workspace welcome/handoff check still passes at 1.58 s, below its
two-second budget, with one listing request and stable row identity/position.

Focused validation: 117 unit tests passed across prepared requests, early-click
exclusivity, atomic geometry publication, failure/cancellation behavior, file I/O,
and appearance handoff. All five browser inputs rendered with unchanged source
bytes and no page errors; three failed only their time budget. The full smoke run passed 26 checks, skipped two experimental checks, and
exposed an early Ctrl+K race. The deterministic delayed-welcome regression now
passes after adding entry-module input buffering; all six affected command-palette
smoke checks pass in two repeated runs. Main.js task delta
is one wiring-line replacement, net zero lines. Installed desktop packages were
not rebuilt or modified.

Production build passes (1,717 modules; existing large-chunk warning). Owned
browser roots, reports/traces, credentials, scratch designs, build output and
temporary tool cache were removed and their absence verified.
