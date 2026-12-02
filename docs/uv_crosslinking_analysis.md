# UV crosslinking analysis

The NAMD Visualizations card has one **UV crosslinking analysis** option. It
replaces the separate photoproduct-propensity and weld-pair controls. Colors are
applied to **native design positions**, without deforming the design to a mean or
trajectory frame. The shared flex-map color scale supplies palette and numeric
range controls, including representation changes and export of the active scale.

Selecting the option reveals **show interstrand**, **show intrastrand** (both
initially checked), and **Show T-T only** (initially unchecked). These filters act
locally on cached pairs; they do not start another trajectory pass. The scale is
the frame fraction, not a per-filter renormalization. Each base takes the maximum
opportunity of its visible incident pairs, avoiding summing competing partners as
if they were independent probabilities. Bases without a visible opportunity use
the zero color. The explanation lives in the option’s hover tooltip; candidate-pair details are
not displayed in this compact view.

## Scientific interpretation

The map uses an explicitly exploratory common **geometric opportunity** screen
for TT, TC, CT and CC: C5=C6 midpoint distance below 4.5 Å and circular deviation
of C5–C6–C6–C5 dihedral from 16.7436519° below 45°. A pair's opportunity is the
fraction of analyzed production frames satisfying both conditions. This extends
the existing geometric window, not the fitted T–T KIMMDY propensity, to other
pyrimidines. It is not a calibrated reaction probability, rate, UV yield, or
all-isomer predictor. Zero observed opportunity does not exclude photochemistry.

For T–T pairs only, the saved analysis retains the circular-angle KIMMDY score
**averaged over frames within the 6 Å screening cutoff**. This contact-conditioned
diagnostic is not the full-trajectory KIMMDY mean from
`scripts/analyze_kimmdy_design.py`. CT/TC/CC do not receive a fitted KIMMDY score.

By default all saved production frames are analyzed, without a frame or candidate
cap. The **⚙ gear** beside the option opens the same range popup used by the flex
map: Start, End (inclusive), and Interval. Numbers refer only to the concatenated
free-production frames; restrained equilibration is excluded. Applied settings
are held per job for the current panel session. Cancel/Escape discard drafts;
Apply cancels the previous request and analyzes or resumes the chosen selection.
The displayed frame fraction uses the number of selected, completed samples as
its denominator. Display filters still operate locally without another pass. Local minimum-image geometry
handles periodic boundaries. Saturated pyrimidine carbons with cross-residue
C5/C6 bonds are excluded from reactant screening. The analysis uses the saved
job snapshot and export-aware residue threading, including terminal extensions,
crossover inserts and loop copies; missing mapping fails explicitly.

## Persistence and interruption

`JOB/analysis/uv_crosslinking/<input-fingerprint>/analysis.sqlite` stores sites,
pair sufficient statistics, input provenance and the completed-frame cursor.
The cursor and pair updates commit in one SQLite transaction per frame. Turning
the view off cancels the worker; selecting it again starts at the first
uncommitted frame. A partially processed frame is safely repeated. Complete
caches load without parsing a PSF or reading DCD coordinates.

The cache uses SQLite WAL with `synchronous=NORMAL`: committed frames survive
worker cancellation and application crashes without a disk flush per frame.
Power loss can roll back recent cache transactions, but cannot separate the
cursor from its statistics; those frames are recomputed on resume. See the
[SQLite durability contract](https://www.sqlite.org/pragma.html#pragma_synchronous).

The fingerprint covers the algorithm schema, frozen design hash, ordered
topology/trajectory filenames, sizes and modification times, and a non-default
frame selection. Selecting the entire production range preserves the original
whole-trajectory cache identity. Different ranges/intervals cannot share cursors
or pair sums; progress polling follows the requested selection. Changing or growing
inputs starts a new cache namespace; it never mixes old results into a changed
trajectory. Moving an intact job preserves reusable results when file metadata
is preserved. No topology, design or molecular coordinates are written.

The established `photoproduct-likelihood` and `photoproduct-progress` HTTP paths
remain as transport compatibility names; their UI now serves the unified UV
analysis. The standalone legacy KIMMDY script and designed-weld analysis APIs
remain available for research workflows, but are not separate visualization
options.


## Coordinate-loading performance

For NAMD PSF/DCD jobs, a streaming PSF scan reads pyrimidine identities and bonds
without constructing a solvent-wide topology. It preserves the existing export
mapping and formed-C5/C6 exclusions. Only the raw atom prefix through the final
reactive C5/C6 atom is read. These unmodified float32 coordinates and box values
use the same bounded persistent raw-prefix cache and read-ahead infrastructure as
flex analysis. UV and flex may use different prefix widths and therefore separate
cache blocks. The shared per-job cache budget still applies.

The scientific geometry helpers, spatial cutoff, angular criterion, chemistry
labels and SQLite transaction semantics are unchanged. Existing compiled
MDAnalysis/NumPy geometry routines are retained. The full MDAnalysis reader is
available as an independent benchmark oracle and for other file formats.

The `photoproduct-likelihood` and `photoproduct-progress` routes accept optional
`start`, `end`, and `interval` queries. `photoproduct-frames` returns production
frame counts without launching analysis. Full-cache hits still avoid coordinate
loading; frame-count validation only reads fixed-layout DCD headers.

For Construct4 P1's final 200 frames, the cold full-reader reference measured
17.94 s versus 3.70 s with selective reads and 0.562 s with an existing compact
cache. Sites and every pair statistic matched exactly. See the
[bounded benchmark and validation report](performance/construct4_uv_2026-11-30.md).
