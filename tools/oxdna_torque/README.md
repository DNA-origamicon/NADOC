# Tangential torque loading

New and edited Torque setups use tangential forces only. The native CPU/CUDA
controller updates direction at every force evaluation about the fixed axis line
`center + t * axis`. Protocol boundaries use existing staged execution.

For each site, `r = position - center` and `t = axis cross r`.
With **Maintain torque**, `F_i = requested_torque * t_i / sum(|t|²)`.
This preserves the commanded moment component about the axis. It does not
cancel net force or transverse moments for asymmetric/nonplanar selections.
Without Maintain torque, initial radial weights fix force magnitudes, while
force directions still follow the instantaneous tangent. Rotation ramp projects
the rotating-target spring force onto the current tangent, leaving axial and
radial motion free. On-axis sites receive zero force; a torque-driven selection
with no lever arm is rejected.

Saved fixtures record `force_law: tangential`. Old fixtures without this field
retain legacy physics for playback and metrics. No completed job is rewritten.
The native controller is nonconservative; reported internal energy is not work.

Cyan arrows reconstruct the actuator force at every saved frame, in pN, from
its recorded fixture, protocol phase and positions. They are anchored visually
at nucleotide backbone sites and rotate with display alignment. Lengths compare
magnitudes within each frame (longest 6 nm); zero forces have no arrow. Smooth
playback interpolates saved vectors, rather than evaluating new physical states.
They exclude internal DNA forces and anchor reaction forces.

## User workflow

Create a production job from a completed relaxation or production checkpoint in
the oxDNA wizard. Configure Torque on the prepared job, then use the ordinary
Run action. Settings are saved to that job; selecting a finished job restores its
recorded settings. Copy a finished job to change the loading protocol or control
mode. There is no separate torque queue action.

Anchors provide optional fixed grips; an unanchored job is permitted. Driven
sites have a separate cyan highlight, including before execution and after
completion. An empty driven selection highlights nothing. The Axis of Rotation
is independent of both selections: edit its position/rotation fields or select
its viewport arrow and use Tab to switch translation/rotation gizmos. Center on
Selection uses displayed positions, including relaxed geometry. The size slider
changes the arrow's appearance, not the physical loading geometry.

The popup protocol editor supports mechanical holds, ramps and sinusoidal
segments. The shared temperature editor supports holds and ramps. Active
protocols determine the duration and commands of native stages; saved inactive
drafts do not execute. Temperature ramps and mechanical sine segments are
discretized according to their update settings. Torque metrics Display opens a
popup with protocol annotation controls and export. Trajectory markers identify
the actual protocol channel and allow dragging the scrubber past annotations.

When the rotation axis is visible during setup, force arrows preview the first
nonzero protocol command using current geometry. These are relative direction
previews, not a new simulation measurement. Recorded playback vectors take
priority, including frames with zero applied force. View trajectory exposes the
frame interval and available/selected frame counts without loading data; Load
starts loading and becomes Cancel while pending. Load job chain defaults off.

## Mechanical calibration pilot (2026-11-29)

Five managed CUDA jobs on the local 168 bp six-helix bundle tested short loading
protocols. The design and trajectories remain local; this repository documents
the method and findings, not a portable reproduction package. The current
stiffness calculation is an analysis procedure, not an automatic optimizer or a
new stiffness metric in the application.

All pilots used average-sequence DNA2, 296 K, 0.5 M salt, Brownian/Andersen-like
thermostatting, diffusion coefficient 2.5, timestep 0.003 and Newtonian interval
53. They shared the recovered checkpoint of an earlier 55M-step Bussi run.
There were 252 anchored nucleotides (spring stiffness 20), 12 driven sites, a
transverse rotation axis and maintained tangential torque. Chhabra's reported
model, salt and thermostat family were matched; its exact timestep and collision
parameters were not recovered, so this is not an exact reproduction.

Three 2.2M-step +60 pN nm pilots failed the precision check. A 6.5M-step pilot
with 2M-step signed holds at ±240 pN nm gave an apparent persistence length of
5.88 µm, but retained substantial drift and fitting-window sensitivity. A new
seed with 4M-step signed holds gave the first stable pilot estimate:

| Quantity | Result |
| --- | --- |
| Complete protocol | 9.4M steps |
| Protocol | zero 0.5M; ramp to +240 over 0.1M; hold 4M; ramp to −240 over 0.2M; hold 4M; unload over 0.1M; zero 0.5M |
| Estimation window | Final 2M steps of each signed hold |
| Directional apparent persistence length | 6.42 µm |
| Conditional 95% interval | 5.74–7.38 µm, circular block bootstrap with 200k-step blocks |
| Bending rigidity EI | 26,238 pN nm² |
| Effective loaded samples | Approximately 41 and 46 |
| Late-window sensitivity | Approximately 6% in the point estimate |
| Previous Bussi signed-load estimate | 6.67 µm |

The estimator integrates axis-projected centerline curvature and the actual
bending moment over base-pair planes 41–147, excluding the grips. Signed-load
differences remove the unknown unloaded curvature; EI is the moment-integral
difference divided by the curvature-integral difference, and apparent Lp =
EI/(kBT). Pairing uses a base-site proximity proxy, not hydrogen-bond energy.

Retain reversal for short measurements: unloaded baseline and recovery averages
were still under-sampled. The confidence interval describes conditional sampling
precision, not uncertainty in the model, fixture or independent preparation.
Small-load linearity needs further validation. The shortest tested working full
protocol is 9.4M steps, not a proven minimum. The search cost 22.5M new steps,
excluding the reused 55M-step preparation and initial relaxation.

At the nominal oxDNA unit conversion of 3.03 ps, each 4M-step hold is 36.36 ns
and the full protocol is 85.45 ns. This is not a calibrated experimental clock.
Chhabra's 6HB-S directional moduli A1/A2 are 6.40/5.78 µm; these are two
directions, not a confidence interval. Its fluctuation persistence length is
5.43 µm, for a different and much longer design. The article/SI checked do not
give a numerical 95% interval for these tabulated results. A same-design,
same-settings comparison of computational cost at matched precision is still
required before claiming greater efficiency or better measurement quality.

References: [Chhabra et al., DOI 10.1021/acs.jctc.0c00661](https://arxiv.org/html/2006.15029v1),
[oxDNA units](https://dna.physics.ox.ac.uk/index.php/Model_introduction).
Local evidence: `.development-artifacts/6hb-stiffness-pilots-20261129/`.

## Legacy full-moment controller

The axis direction stays fixed in the initial fixture frame. This is a prescribed
moment vector, not an axis which follows the material's rotation. For centered
instantaneous driven positions r, solve

    I = sum((r dot r) identity - r outer r)
    I w = requested_torque * axis
    F_i = w cross r_i

This gives the minimum squared-force sum subject to zero resultant force and the
requested full moment vector. On nonplanar/deformed selections, individual forces
need not be purely tangent to the displayed axis. The application point of a pure
couple is immaterial, while the displayed axis remains the reference for twist and
reaction measurements. This controller models an active distributed actuator,
not a rigid clamp, passive motor, or constraint that prevents grip deformation.

At least three noncollinear driven sites are required. The driven group must fit
within half the periodic box in each direction; minimum-image coordinates are
referenced to its first particle. Degenerate groups stop the native run. CUDA
particle sorting must be disabled (normal NADOC force inputs already do this).
The native external potential is zero: this generally nonconservative controller
has no reported equilibrium potential. Internal energy is not actuator work;
work requires integrating measured torque and rotation.

## Installation

Use the NADOC-patched oxDNA source prepared by `scripts/build-oxdna.sh` (pinned
upstream revision 8028cf33b3cba12992b771156085fa54879f50cd, physics v3). Run:

```sh
just validate-safe .venv/bin/python tools/oxdna_torque/build.py \
  --source "$HOME/.local/share/nadoc/engines/oxdna/source" --arch 86
```

Set `--arch` for the installed GPU. The build snapshots the source and installs
into a new `tangential-drive-v2` directory; it refuses to overwrite an existing
installation and never changes `current`. For a different installation directory,
pass `--destination` and set `NADOC_OXDNA_TANGENTIAL_BIN` to its `bin/oxDNA` in the
backend environment. The job runner validates the binary/library receipts and
records the exact build receipt in each executed job. Missing engines fail with
an actionable error; historical fixed-direction jobs continue using the ordinary engine. Legacy
Maintain torque jobs use the preserved v1 engine and `NADOC_OXDNA_TORQUE_BIN`.

## Verification

`tests/test_oxdna_balanced_torque.py` checks force/moment constraints, deformed and
periodically wrapped coordinates, legacy defaults, protocol resume phases,
reconstructed metrics and missing-engine behavior. `kernel_probe.cu` includes and
executes the actual production CUDA external-force kernel; `validate_kernel.py`
compares it against an independent 6-by-3N constrained least-squares solve under
rotation, deformation, signed loads and periodic wrapping. Link the probe against
the built liboxdna_common and libtinyexpr. Managed CPU/CUDA execution and the
checkbox/save/reselect workflow are verified separately through the running app.

Engineering precedent: Abaqus [beam with end moment](https://docs.software.vt.edu/abaqusv2025/English/SIMACAEVERRefMap/simaver-c-beamfollow.htm)
contrasts follower and fixed-direction force couples. This implementation further
renormalizes the distributed forces to maintain the full prescribed moment vector
when the driven group changes shape.

Tangential verification: `tests/test_oxdna_tangential_drive.py` checks signed
loads, offset axes, deformed lever arms, rotation projection, resume phases and
force-vector display transport. `kernel_probe.cu --tangent` exercises the actual
CUDA branch; CPU particle lookup must use `_current_particle` because oxDNA
passes a copy of the absolute position to external forces.
