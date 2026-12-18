# CanDo for assembled parts

Run a new Coarse or Fine job to use the updated mesh. Previously saved job
results keep the geometry and solver settings from when they were computed.

## Choosing a reference

Under **CanDo → Advanced**, **Internal stress** controls the load case.

- **Applied loads only** treats the saved geometry as the unloaded reference.
  With no applied field the static displacement is zero by definition. Select
  anchors and a field to evaluate a response. The field applies a distributed
  force to the duplex nodes. It is not a point torque.
- **Include prestress** adds the usual square-lattice register twist and
  loop/skip loads. This is useful for assessing the relaxation of a routed
  structure. A sparse network of unconstrained helices can produce very large
  displacements outside the validity of the linear approximation.
- **Automatic** chooses applied loads only for a miter, sweep or revolute
  design with neither staple crossovers nor loop/skip marks. Other designs
  retain the prestress calculation. Autorefine uses prestress.

**Display shape** controls whether to use a static solution or a sampled
298 K conformation. Automatic uses static for applied loads only and a sample
for prestress jobs with RMSF enabled. Choose **Static** to inspect a clamped
response. The RMSF calculation uses free-free modes even for anchored jobs.
A thermal sample does not preserve the static anchor constraints. Large
fluctuations relative to the part dimensions indicate that the harmonic model
cannot reliably predict a conformation. Check staple routing and connections.

## Mechanical assumptions

For posed parts the native CanDo mesh samples the authored world-space axes.
Fitted joins connect matching duplex roots once per pair of strands. Each is
approximated as a beam along the chord between roots. Empty miter cuts have
no through beam. A closed revolute gets a closing element only for a realized
backbone continuation. Inserted corner links use compliant springs. The mesh
does not add missing staples, infer bonds from proximity or change the part.

These approximations support a small-load comparison about the design.
They do not establish the energy required to form a sweep, steric clearance
under load, or the torque capacity of a folded structure. The standard CanDo
bend calibration on straight bundles does not validate these junctions.
