# Square Corner numeric starting placements

Frozen copy of the preferred subunit archive produced in the November 28, 2026
Corner study (`.development-artifacts/corner-lookup/table-subunits-preferred`).
`scan.json` retains the original source identifiers, numeric atom identities and
historical provider digest; `numeric-clouds.npz` contains coordinates only.
These files are derived numeric data, not authored parts or construction histories.

The runtime uses exact endpoint/chemical/topology matching, with a rigid-fit
residual tolerance of 1e-6 nm. It never treats the historical provider digest as
current validation. Every newly assembled model receives the current whole-model
contact, ring, bond and bridge-angle screen before becoming checked output.
Original source/review journals remain in the study archive; the manifest's local
review paths are provenance references, not runtime dependencies. No donor folder
or private candidate-authoring command is used by the runtime.

The cache binds the table bytes and current numeric-provider code to the exact
geometry inputs. Results include source matches, input hashes, screening and any
repair events. Existing `corner_lookup_sources.py` sidecar contracts remain the
place for additional validation receipts, including oxDNA. This archive has **no
oxDNA validation** and runtime geometric screening must not be represented as
simulation qualification. Adding a future source requires qualification and a
new versioned archive; copying a trajectory into this directory does not qualify it.
