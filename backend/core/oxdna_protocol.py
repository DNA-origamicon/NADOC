"""
oxDNA relaxation protocol — stage specs + per-stage input-file generation.

Implements the **standard oxDNA DNA-origami relaxation protocol**
(https://lorenzo-rovigatti.github.io/oxDNA/relaxation.html) as a fixed 3-stage
pipeline that walks a freshly-built (ideal B-DNA) origami toward a physically
relaxed coarse-grained configuration so a subsequent finer-grained (NAMD) run is
less likely to melt at startup:

  Stage 1 — mc       : Monte Carlo relaxation with the modified (capped) backbone
                       potential.  Removes issues needing only small nucleotide
                       displacements.  CPU only (oxDNA MC has no CUDA backend).
                       Standard keys: sim_type=MC, ensemble=NVT,
                       delta_translation=0.1, delta_rotation=0.1,
                       max_backbone_force=5, max_backbone_force_far=10,
                       steps 10²–10⁴.
  Stage 2 — md_relax : MD relaxation, still with the capped backbone potential, to
                       resolve larger-scale displacements.  CUDA-preferred.
                       Standard keys: sim_type=MD, dt=0.002, thermostat=bussi,
                       bussi_tau=1000, newtonian_steps=53, max_backbone_force=5/10,
                       steps ~1e6 (more for highly-stressed structures).
  Stage 3 — equil    : Short unbiased MD with the *standard* backbone potential
                       (force cap removed) — the transition to normal dynamics
                       before handing the relaxed structure onward.

Each stage continues from the previous stage's ``last_conf.dat`` (stage 1 starts
from the design's ``conf.dat``).  Input-file generation lives here (pure
functions → unit-testable); the runner (``oxdna_runner.py``) writes the files
and spawns oxDNA.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
import math

from backend.core.oxdna_job import OXDNA_SEED_MAX, OxdnaStageStatus


# ── Stage spec ────────────────────────────────────────────────────────────────


@dataclass
class OxdnaStageSpec:
    name: str  # "1_mc_relax" / "2_md_relax" / "3_equil"
    kind: str  # "mc" / "md_relax" / "equil"
    sim_type: str  # "MC" / "MD"
    steps: int
    backend: str  # "CPU" / "CUDA"
    temperature: str = "296K"
    max_backbone_force: float | None = None  # None → standard FENE (equil)
    max_backbone_force_far: float | None = None
    salt_concentration: float = 0.5
    device: str = "0"  # CUDA device index
    # Explicit engine RNG seed.  Historically NADOC omitted this and oxDNA drew from
    # /dev/urandom, which made runs independent but left no reproducibility record.
    # A copied job assigns a fresh base seed and derives one distinct stream per stage.
    seed: int | None = None
    # Monte Carlo keys (sim_type == MC)
    ensemble: str = "NVT"
    delta_translation: float = 0.1
    delta_rotation: float = 0.1
    # Molecular dynamics keys (sim_type == MD)
    dt: float = 0.002
    thermostat: str = "bussi"
    # John/Brownian require diffusion; Langevin accepts diffusion OR friction.
    sequence_dependent: bool = False
    diff_coeff: float | None = None
    gamma_trans: float | None = None
    refresh_vel: bool = True
    bussi_tau: int = 1000
    newtonian_steps: int = 53
    # Mutual-trap external forces holding designed WC pairs together (relax aid).
    external_forces: bool = False
    # External-forces filename in the job dir; None → the default "forces.txt"
    # (mutual traps).  A field stage points this at its own field_forces_N.txt.
    forces_file: str | None = None
    # True when the forces file uses ABSOLUTE-coordinate forces (repulsion_plane /
    # trap anchors).  Those are incompatible with oxDNA's COM diffusion-fix, which
    # periodically recenters coordinates by a box vector — shifting the structure
    # into the wall (a catastrophic spurious repulsion).  Renders fix_diffusion=false.
    absolute_forces: bool = False
    # Electric-field record (field stages only): {'dir':[x,y,z], 'force_oxdna':f}.
    efield: dict | None = None
    # Composed-run record (consolidated production): {'field':{...}|None,
    # 'wall':{...}|None, 'n_anchored':int} — what external elements this run carried.
    forces_meta: dict | None = None
    # Health gate (checked after the stage).
    min_bp_retained: float = 0.0
    # ── upstream DNANM hybrid (protein present) ─────────────────────────────────
    # interaction_type override (e.g. "DNANM"); None → "DNA2".
    interaction: str | None = None
    # ANM parameter-file name in the job dir (the protein spring network); emitted
    # as `parfile = <name>` only for hybrid stages.
    parfile: str | None = None
    gold_file: str | None = None
    peg_parameters: dict | None = None
    # ── Output-cadence overrides (benchmark trials) ─────────────────────────────
    # None → derive from `steps` as usual (~100 trajectory + energy samples).  A
    # short THROUGHPUT trial sets print_conf_interval high (no intermediate frames)
    # so the wall-time reflects COMPUTE, not trajectory I/O — otherwise frame writes
    # (identical on CPU and CUDA) dominate a 2k-step trial and HIDE CUDA's speedup,
    # making the sweep mis-recommend CPU.
    print_conf_interval_override: int | None = None
    print_energy_every_override: int | None = None

    protocol: dict | None = None
    thermal_ramp: dict | None = None

    def to_status(self) -> OxdnaStageStatus:
        return OxdnaStageStatus(name=self.name, kind=self.kind, steps=self.steps)


# ── Standard defaults (oxDNA origami relaxation docs) ─────────────────────────
AVERAGE_SEQUENCE_FILE = "oxDNA2_average_sequence_parameters.txt"
AVERAGE_SEQUENCE_PATH = Path(__file__).resolve().parents[1] / "data/oxdna" / AVERAGE_SEQUENCE_FILE

# GPU default is user-authorized; further convergence and sampling checks are required,
# especially for fixed gold/strep/DNA. See TD-OXDNA-PHYSICS in the tech-debt ledger.
DEFAULT_MC_STEPS: int = 1_000  # 10²–10⁴ per docs
DEFAULT_MD_RELAX_STEPS: int = 1_000_000  # ~1e6 per docs
DEFAULT_EQUIL_STEPS: int = 100_000  # short unbiased settle

# The equil stage keeps a LARGE backbone-force cap rather than removing it entirely.
# A bare-FENE equil aborts at config load if the relax left even ONE backbone bond
# past oxDNA's FENE cliff (~1.006 units) — the velocity refresh on the first step can
# tip a borderline bond over.  A cap this high is transparent to a healthy bond (its
# FENE force near equilibrium is << 50, so the cap never engages and the equil is
# physically identical to the uncapped one), but it replaces the divergence with a
# finite linear spring for a residual over-stretched bond, so the stage runs instead
# of crashing.  This is the robustness half of the equil-readiness fix; the runner's
# escalate-and-retry is the quality half (it tries to remove the over-stretch first).
DEFAULT_EQUIL_BACKBONE_FORCE: float = 50.0
DEFAULT_EQUIL_BACKBONE_FORCE_FAR: float = 100.0


def constrain_fixed_core_stages(specs: list[OxdnaStageSpec]) -> None:
    """Preserve the fixed-gold model on either backend, including edited jobs."""
    for spec in specs:
        spec.absolute_forces = True
        spec.external_forces = True
        if spec.sim_type == "MD":
            spec.dt = min(spec.dt, 0.0001)


def assign_stage_seeds(
    specs: list[OxdnaStageSpec], base_seed: int
) -> list[OxdnaStageSpec]:
    """Return specs with distinct, reproducible RNG streams derived from one job seed."""
    return [
        replace(spec, seed=((int(base_seed) - 1 + index) % OXDNA_SEED_MAX) + 1)
        for index, spec in enumerate(specs)
    ]


def build_relaxation_stages(
    *,
    mc_steps: int = DEFAULT_MC_STEPS,
    md_relax_steps: int = DEFAULT_MD_RELAX_STEPS,
    equil_steps: int = DEFAULT_EQUIL_STEPS,
    backend: str = "CUDA",
    device: str = "0",
    salt_concentration: float = 0.5,
    min_bp_retained: float = 0.50,
    surface_present: bool = False,
    protein: bool = False,
) -> list[OxdnaStageSpec]:
    """Return the ordered 3-stage standard relaxation spec list.

    ``min_bp_retained`` is the base-pair-retention gate for the MD stages.  It is
    a *catastrophic-melt* detector, not a quality bar: relaxation inherently frays
    the lattice (especially ends), so the default is lenient (0.50) and the exact
    retention % is surfaced per stage as a health readout regardless.

    ``backend`` selects the runtime for the MD stages (2,3).  Stage 1 (MC) is
    always CPU — oxDNA's Monte Carlo backend is CPU-only — and the CUDA-built
    oxDNA binary runs the CPU backend fine.
    """
    # Upstream DNANM interaction + the protein ANM parameter file on every hybrid
    # stage. The protein traps (conjugation /
    # anchors) are ABSOLUTE-coordinate forces → fix_diffusion off, and they persist
    # through equil (in equil_forces.txt) so proteins don't drift off during the
    # unbiased settle.  The bp-retention metric IS hybrid-aware (read_configuration's
    # protein-lead offset), but the gate stays lenient (0) for protein jobs until the
    # threshold is validated against DNANM's HBList — the % is still recorded for
    # the health readout.
    parfile = "anm.par" if protein else None
    relax_interaction = "DNANM" if protein else None
    equil_interaction = "DNANM" if protein else None
    abs_forces = surface_present or protein
    equil_external = surface_present or protein
    equil_gate = 0.0 if protein else min_bp_retained
    md_gate = 0.0 if protein else min_bp_retained

    return [
        OxdnaStageSpec(
            name="1_mc_relax",
            kind="mc",
            sim_type="MC",
            steps=mc_steps,
            backend="CPU",
            max_backbone_force=5.0,
            max_backbone_force_far=10.0,
            external_forces=True,  # mutual traps pull designed pairs together
            absolute_forces=abs_forces,  # + surface/anchors/protein → fix_diffusion off
            salt_concentration=salt_concentration,
            device=device,
            min_bp_retained=0.0,  # MC clears clashes; no bp gate yet
            interaction=relax_interaction,
            parfile=parfile,
        ),
        OxdnaStageSpec(
            name="2_md_relax",
            kind="md_relax",
            sim_type="MD",
            steps=md_relax_steps,
            backend=backend,
            dt=0.002,
            max_backbone_force=5.0,
            max_backbone_force_far=10.0,
            external_forces=True,  # hold pairs while the backbone relaxes
            absolute_forces=abs_forces,
            salt_concentration=salt_concentration,
            device=device,
            min_bp_retained=md_gate,
            interaction=relax_interaction,
            parfile=parfile,
        ),
        OxdnaStageSpec(
            name="3_equil",
            kind="equil",
            sim_type="MD",
            steps=equil_steps,
            backend=backend,
            dt=0.003,
            # Large cap (not None): standard FENE for healthy bonds, but never a fatal
            # divergence on a residual over-stretched bond (see DEFAULT_EQUIL_BACKBONE_FORCE).
            max_backbone_force=DEFAULT_EQUIL_BACKBONE_FORCE,
            max_backbone_force_far=DEFAULT_EQUIL_BACKBONE_FORCE_FAR,
            # Unbiased (DNA mutual traps dropped: confirm the pairs self-sustain), but a
            # hard surface / anchors / protein tethers must persist so the structure
            # equilibrates while still bound — those live in equil_forces.txt.
            external_forces=equil_external,
            forces_file="equil_forces.txt" if equil_external else None,
            absolute_forces=abs_forces,
            salt_concentration=salt_concentration,
            device=device,
            min_bp_retained=equil_gate,
            interaction=equil_interaction,
            parfile=parfile,
        ),
    ]


# ── Escalation schedule (retry a stuck relax harder) ──────────────────────────
# When md_relax finishes but leaves a backbone bond past oxDNA's FENE cliff, the
# structure isn't equil-ready.  Re-running the SAME parameters lands in the same
# plateau (the over-stretch is a stable strained state, not slow convergence), so a
# retry must ESCALATE: more steps (give it time), a smaller timestep (stability under
# the stronger pull), and a HIGHER force cap (the cap is why an over-stretched bond
# stays put — raising it lets the backbone spring pull the bond back within FENE
# range instead of holding it stretched).  Keyed by attempt number (1-based).
_RELAX_ESCALATION: dict[int, dict] = {
    1: {"steps_mult": 3, "dt": 0.001, "cap": 20.0},
    2: {"steps_mult": 6, "dt": 0.001, "cap": 50.0},
    3: {"steps_mult": 10, "dt": 0.001, "cap": 100.0},
}
MAX_RELAX_RETRIES: int = 3

_STAGE_OVERRIDE_FIELDS = {
    "backend", "steps", "temperature", "salt_concentration", "device", "ensemble",
    "delta_translation", "delta_rotation", "dt", "thermostat", "bussi_tau",
    "newtonian_steps", "max_backbone_force", "max_backbone_force_far",
    "external_forces", "min_bp_retained", "diff_coeff", "refresh_vel", "sequence_dependent",
}
_STAGE_OVERRIDE_ALIASES = {
    "print_conf_interval": "print_conf_interval_override",
    "print_energy_every": "print_energy_every_override",
}


def apply_stage_overrides(
    specs: list[OxdnaStageSpec], overrides: dict[str, dict] | None
) -> list[OxdnaStageSpec]:
    """Apply wizard-authored, per-stage overrides to a relaxation plan.

    File identities, stage roles and interaction topology are intentionally immutable;
    only directives represented as editable cells in the wizard are accepted.
    """
    if not overrides:
        return specs
    known = {spec.name for spec in specs}
    unknown_stages = set(overrides) - known
    if unknown_stages:
        raise ValueError(f"unknown oxDNA stage override(s): {', '.join(sorted(unknown_stages))}")
    result = []
    for spec in specs:
        changes = {}
        for key, value in (overrides.get(spec.name) or {}).items():
            target = _STAGE_OVERRIDE_ALIASES.get(key, key)
            if target not in _STAGE_OVERRIDE_FIELDS and key not in _STAGE_OVERRIDE_ALIASES:
                raise ValueError(f"{key!r} is not an editable oxDNA stage parameter")
            current = getattr(spec, target)
            if value is None:
                if target not in {"max_backbone_force", "max_backbone_force_far", "diff_coeff"}:
                    raise ValueError(f"{target} cannot be unset")
            elif isinstance(current, bool):
                if not isinstance(value, bool) and value not in ("true", "false"):
                    raise ValueError(f"{target} must be true or false")
                value = value is True or value == "true"
            elif (isinstance(current, int) and not isinstance(current, bool)) or target in _STAGE_OVERRIDE_ALIASES.values():
                if float(value) != int(value):
                    raise ValueError(f"{target} must be an integer")
                value = int(value)
            elif isinstance(current, float) or target in {"diff_coeff", "max_backbone_force", "max_backbone_force_far"}:
                value = float(value)
            elif current is not None:
                value = str(value)
            changes[target] = value
        updated = replace(spec, **changes)
        validate_stage_spec(updated)
        result.append(updated)
    return result


def validate_stage_spec(spec: OxdnaStageSpec) -> None:
    """Reject invalid physical settings before a native engine or remote job starts."""
    if spec.backend not in {"CPU", "CUDA"}:
        raise ValueError(f"invalid backend override for {spec.name}: {spec.backend!r}")
    if spec.sim_type == "MC" and spec.backend != "CPU":
        raise ValueError("Monte Carlo stages require CPU")
    if spec.steps < 1 or not math.isfinite(spec.salt_concentration) or spec.salt_concentration <= 0 or not 0 <= spec.min_bp_retained <= 1:
        raise ValueError(f"invalid override values for {spec.name}")
    for cadence in (spec.print_conf_interval_override, spec.print_energy_every_override):
        if cadence is not None and (not isinstance(cadence, int) or cadence < 1):
            raise ValueError("Output intervals must be positive integers")
    for cap in (spec.max_backbone_force, spec.max_backbone_force_far):
        if cap is not None and (not math.isfinite(cap) or cap <= 0):
            raise ValueError("Force caps must be positive or unset")
    if spec.sim_type == "MD":
        if not math.isfinite(spec.dt) or spec.dt <= 0 or spec.newtonian_steps < 1:
            raise ValueError("MD timestep and thermostat update interval must be positive")
        if spec.thermostat not in {"bussi", "john", "brownian", "langevin", "no"}:
            raise ValueError(f"Unsupported thermostat: {spec.thermostat}")
        if spec.thermostat == "bussi" and spec.bussi_tau <= 0:
            raise ValueError("Bussi tau must be positive")
        if spec.gamma_trans is not None:
            if spec.thermostat != "langevin" or spec.diff_coeff is not None:
                raise ValueError("Langevin requires exactly one of gamma_trans and diff_coeff")
            if not math.isfinite(spec.gamma_trans) or spec.gamma_trans <= 0:
                raise ValueError("Langevin friction gamma_trans must be positive")
        elif spec.thermostat in {"john", "brownian", "langevin"}:
            if spec.diff_coeff is None or not math.isfinite(spec.diff_coeff) or spec.diff_coeff <= 0:
                raise ValueError("An explicit positive diffusion coefficient is required")


def escalate_md_relax_spec(base: OxdnaStageSpec, attempt: int) -> OxdnaStageSpec:
    """Return a more aggressive copy of an md_relax spec for retry *attempt* (1-based).

    *base* must be the ORIGINAL (un-escalated) md_relax spec so escalation does not
    compound across retries — the caller keeps a pristine copy and re-derives each
    attempt from it.  Longer + smaller dt + stronger backbone-force cap (see
    ``_RELAX_ESCALATION``)."""
    e = _RELAX_ESCALATION.get(attempt, _RELAX_ESCALATION[max(_RELAX_ESCALATION)])
    return replace(
        base,
        steps=int(base.steps * e["steps_mult"]),
        dt=min(base.dt, e["dt"]),
        max_backbone_force=e["cap"],
        max_backbone_force_far=e["cap"] * 2.0,
    )


# ── Input-file generation ─────────────────────────────────────────────────────


def render_stage_input(
    spec: OxdnaStageSpec,
    topology_name: str,
    conf_name: str,
    forces_name: str | None = None,
    parfile_name: str | None = None,
    sequence_parameters_name: str | None = None,
) -> str:
    """Render the oxDNA input-file text for *spec*.

    ``conf_name`` is the starting configuration (the design's conf.dat for stage
    1, or the previous stage's last_conf.dat for later stages).  ``forces_name``
    is the mutual-trap external-forces file, referenced only when
    ``spec.external_forces`` is set.  Output files are emitted into the stage's
    own working directory: trajectory.dat / energy.dat / last_conf.dat.

    ``print_energy_every`` is sized to ~100 energy samples over the stage so the
    runner can derive live progress from the energy.dat line count.
    """
    validate_stage_spec(spec)
    print_energy_every = spec.print_energy_every_override or max(1, spec.steps // 100)
    conf_interval = spec.print_conf_interval_override or print_conf_interval(spec)
    is_md = spec.sim_type == "MD"

    lines: list[str] = []

    # ── Backend ────────────────────────────────────────────────────────────────
    lines.append(f"backend = {spec.backend}")
    if spec.backend == "CUDA":
        lines.append("backend_precision = mixed")
        lines.append("CUDA_list = verlet")
        lines.append(f"CUDA_device = {spec.device}")
        lines.append("use_edge = true")

    # ── Simulation ──────────────────────────────────────────────────────────────
    lines.append("")
    lines.append(f"sim_type = {spec.sim_type}")
    if spec.seed is not None:
        lines.append(f"seed = {spec.seed}")
    lines.append(f"steps = {spec.steps}")
    lines.append("restart_step_counter = true")
    lines.append("verlet_skin = 0.20")
    lines.append(f"T = {spec.temperature}")

    if is_md:
        lines.append(f"dt = {spec.dt}")
        lines.append(f"thermostat = {spec.thermostat}")
        if spec.thermostat == "bussi":
            lines.append(f"bussi_tau = {spec.bussi_tau}")
        if spec.thermostat == "langevin" and spec.gamma_trans is not None:
            lines.append(f"gamma_trans = {spec.gamma_trans}")
        elif spec.thermostat in {"john", "brownian", "langevin"}:
            lines.append(f"diff_coeff = {spec.diff_coeff}")
        lines.append(f"newtonian_steps = {spec.newtonian_steps}")
        lines.append(f"refresh_vel = {str(spec.refresh_vel).lower()}")
    else:  # Monte Carlo
        lines.append(f"ensemble = {spec.ensemble}")
        lines.append(f"delta_translation = {spec.delta_translation}")
        lines.append(f"delta_rotation = {spec.delta_rotation}")
        # Retained for DNANM MC compatibility.
        if spec.parfile:
            lines.append("refresh_vel = true")

    # ── Interaction ─────────────────────────────────────────────────────────────
    # Hybrid protein+DNA runs use upstream DNANM plus a protein spring network.
    lines.append("")
    interaction = spec.interaction or "DNA2"
    lines.append(f"interaction_type = {interaction}")
    if interaction in ("DNA2", "DNA2GOLD", "CpdDNA2"):
        # Pinned CUDA DNA2 omits the average-strength overrides in its initializer.
        # Upstream's equal-strength file reproduces the average model on both backends.
        lines.append("use_average_seq = false")
        parameters = Path(sequence_parameters_name or AVERAGE_SEQUENCE_PATH)
        if spec.sequence_dependent:
            parameters = parameters.with_name("oxDNA2_sequence_dependent_parameters.txt")
        lines.append(f"seq_dep_file = {parameters}")
    if interaction == "DNA2GOLD":
        if spec.backend != "CUDA" or spec.sim_type != "MD" or not spec.gold_file or spec.refresh_vel or spec.thermostat not in ("langevin", "no"):
            raise ValueError("Mobile gold requires GPU MD and its persistent core model")
        lines.extend([f"gold_file = {spec.gold_file}", "CUDA_sort_every = 0", "CUDA_avoid_cpu_calculations = true", "configuration_print_energy = false", "print_initial_energy = false", "no_stdout_energy = true"])
    if spec.peg_parameters:
        if interaction != "DNA2PEG":
            raise ValueError("PEG parameters require the DNA2PEG interaction")
        for key in ("peg_bond_length", "peg_bond_k", "peg_sigma", "peg_dna_sigma", "peg_epsilon"):
            lines.append(f"{key} = {float(spec.peg_parameters[key]):.12g}")
    parfile = parfile_name or spec.parfile
    if parfile:
        lines.append(f"parfile = {parfile}")
    lines.append(f"salt_concentration = {spec.salt_concentration}")

    # ── Mutual-trap external forces (hold designed pairs during relaxation) ──────
    if spec.external_forces and forces_name:
        lines.append("")
        lines.append("external_forces = true")
        lines.append(f"external_forces_file = {forces_name}")
        # Absolute-position forces (hard surface / anchor traps) need the COM
        # diffusion-fix OFF — otherwise oxDNA recenters coordinates mid-run and the
        # wall/traps (fixed in absolute space) suddenly cut through the structure.
        if spec.absolute_forces:
            lines.append("fix_diffusion = false")

    # ── Relaxation force caps (modified backbone potential) ─────────────────────
    if spec.max_backbone_force is not None:
        lines.append("")
        lines.append(f"max_backbone_force = {spec.max_backbone_force}")
    if spec.max_backbone_force_far is not None:
        lines.append(f"max_backbone_force_far = {spec.max_backbone_force_far}")

    # ── Files ───────────────────────────────────────────────────────────────────
    lines.append("")
    lines.append(f"topology = {topology_name}")
    lines.append(f"conf_file = {conf_name}")
    lines.append("trajectory_file = trajectory.dat")
    lines.append("energy_file = energy.dat")
    lines.append("lastconf_file = last_conf.dat")

    # ── Output cadence ──────────────────────────────────────────────────────────
    lines.append("")
    lines.append("time_scale = linear")
    lines.append(f"print_conf_interval = {conf_interval}")
    lines.append(f"print_energy_every = {print_energy_every}")
    # Raise oxDNA's I/O-rate safety valve.  Its default (max_io = 1 MB/s) aborts a
    # run that writes too fast — harmless for the small designs the protocol was
    # tuned on, but a large imported structure writes ~MB-scale trajectory frames
    # and trips it mid-stage (the run "fails" with the structure perfectly healthy).
    # 1000 MB/s still catches a genuine runaway while never false-aborting.
    lines.append("max_io = 1000.0")

    return "\n".join(lines) + "\n"


DEFAULT_PRODUCTION_STEPS: int = 5_000_000

# Steps between trajectory frames for a user-launched production run.  oxDNA ships no
# single "default" — its examples span 1 to 1e8 — so this follows the origami-relevant
# one, ``examples/NEW_RELAX_PROCEDURE/input_relax`` (print_conf_interval = 10000).
# Unlike the legacy steps//100 rule this is ABSOLUTE, so a longer run yields a longer
# trajectory instead of a coarser one; the submit card surfaces the resulting frame
# count + disk cost before launch.
DEFAULT_STEPS_PER_FRAME: int = 10_000


def hybridize_stage(spec: OxdnaStageSpec, *, protein: bool) -> OxdnaStageSpec:
    """Apply upstream oxDNA's DNANM contract to an MD sampling stage.

    Production, field, surface, and consolidated run builders are intentionally
    generic.  A job that contains proteins must retain DNANM + its spring network
    after relaxation; silently reverting to DNA2 mis-parses the hybrid topology.
    """
    if not protein:
        return spec
    return replace(
        spec,
        interaction="DNANM",
        parfile="anm.par",
    )


def build_production_stage(
    *,
    name: str = "4_production",
    steps: int = DEFAULT_PRODUCTION_STEPS,
    backend: str = "CUDA",
    device: str = "0",
    salt_concentration: float = 0.5,
    steps_per_frame: int | None = None,
) -> OxdnaStageSpec:
    """Return an unbiased MD production stage (standard backbone potential, no
    traps, no force cap) — the real dynamics run, appended after relaxation passes.
    No base-pair gate: production is sampling, the structure is free to evolve.

    ``name`` is unique per run (``4_production``, ``5_production``, …) so repeated
    "Start Production" clicks each get their own stage dir and continue from the
    previous run's ``last_conf.dat`` instead of overwriting it."""
    return OxdnaStageSpec(
        name=name,
        kind="production",
        sim_type="MD",
        steps=steps,
        backend=backend,
        dt=0.005,
        max_backbone_force=None,
        max_backbone_force_far=None,
        external_forces=False,
        salt_concentration=salt_concentration,
        device=device,
        min_bp_retained=0.0,
        print_conf_interval_override=steps_per_frame,
    )


DEFAULT_FIELD_STEPS: int = 2_000_000


def build_field_stage(
    *,
    name: str,
    field_oxdna: float,
    field_dir: list[float],
    forces_file: str,
    steps: int = DEFAULT_FIELD_STEPS,
    backend: str = "CUDA",
    device: str = "0",
    salt_concentration: float = 0.5,
) -> OxdnaStageSpec:
    """An electric-field MD stage: unbiased dynamics (standard FENE, no force cap)
    plus the field/anchor external-forces file ``forces_file`` — a uniform per-
    nucleotide ``string`` force + anchor ``trap``s, written by
    ``oxdna_interface.write_field_forces``.

    No base-pair gate: the field deliberately deflects the structure (and the
    deflected end may fray), so retention is a readout, not a pass/fail gate.
    Continues from the previous (relaxed) stage's ``last_conf.dat`` like a
    production run."""
    return OxdnaStageSpec(
        name=name,
        kind="field",
        sim_type="MD",
        steps=steps,
        backend=backend,
        dt=0.005,
        max_backbone_force=None,
        max_backbone_force_far=None,
        external_forces=True,
        forces_file=forces_file,
        absolute_forces=True,  # anchor traps are absolute → fix_diffusion off
        efield={"dir": list(field_dir), "force_oxdna": float(field_oxdna)},
        salt_concentration=salt_concentration,
        device=device,
        min_bp_retained=0.0,
    )


def build_run_stage(
    *,
    name: str,
    steps: int = DEFAULT_PRODUCTION_STEPS,
    external_forces: bool = False,
    forces_file: str | None = None,
    efield: dict | None = None,
    forces_meta: dict | None = None,
    absolute_forces: bool = False,
    backend: str = "CUDA",
    device: str = "0",
    salt_concentration: float = 0.5,
    steps_per_frame: int | None = None,
) -> OxdnaStageSpec:
    """A consolidated production MD stage that may carry any combination of external
    elements (uniform field, hard-surface repulsion plane, anchor traps) via
    ``forces_file`` — written by ``oxdna_interface.write_run_forces``.

    Kind is ``"production"`` so the trajectory pools into the flexibility map / RMSD
    like any production run.  ``efield`` is set when a field element is present (so
    the display's anchor-alignment frame still resolves); ``forces_meta`` records the
    full set of enabled elements.  No base-pair gate — production is sampling, and a
    field/surface deliberately deforms the structure."""
    return OxdnaStageSpec(
        name=name,
        kind="production",
        sim_type="MD",
        steps=steps,
        backend=backend,
        dt=0.005,
        max_backbone_force=None,
        max_backbone_force_far=None,
        external_forces=external_forces,
        forces_file=forces_file,
        efield=efield,
        forces_meta=forces_meta,
        absolute_forces=absolute_forces,
        salt_concentration=salt_concentration,
        device=device,
        min_bp_retained=0.0,
        print_conf_interval_override=steps_per_frame,
    )


def build_surface_deposition_stages(
    *,
    backend: str = "CUDA",
    device: str = "0",
    salt_concentration: float = 0.5,
    approach_steps: int = 1_000_000,
    settle_steps: int = 500_000,
    equil_steps: int = 250_000,
    steps_per_frame: int = DEFAULT_STEPS_PER_FRAME,
) -> list[OxdnaStageSpec]:
    """Safe surface deposition: gentle approach, contact restraint, then equilibration."""
    common = dict(
        sim_type="MD", backend=backend, device=device,
        salt_concentration=salt_concentration, external_forces=True,
        absolute_forces=True, dt=0.002, max_backbone_force=5.0,
        max_backbone_force_far=10.0, min_bp_retained=0.0,
        print_conf_interval_override=steps_per_frame,
    )
    gentle_steps = max(1_000, approach_steps // 4)
    full_steps = max(1_000, approach_steps - gentle_steps)
    return [
        OxdnaStageSpec(
            name="1_surface_gentle", kind="deposition_gentle",
            steps=gentle_steps, forces_file="deposition_gentle_forces.txt",
            forces_meta={"surface_deposition": "gentle"}, **common,
        ),
        OxdnaStageSpec(
            name="2_surface_approach", kind="deposition_approach",
            steps=full_steps, forces_file="deposition_approach_forces.txt",
            forces_meta={"surface_deposition": "approach"}, **common,
        ),
        OxdnaStageSpec(
            name="3_surface_settle", kind="deposition_settle",
            steps=settle_steps, forces_file="deposition_settle_forces.txt",
            forces_meta={
                "surface_deposition": "settle",
                "materialize_contact_traps": True,
                "anchor_stiff": 2.0,
            },
            **common,
        ),
        OxdnaStageSpec(
            name="4_surface_equil", kind="deposition_equil",
            steps=equil_steps, forces_file="deposition_settle_forces.txt",
            forces_meta={"surface_deposition": "equil"}, **common,
        ),
    ]


def expected_energy_lines(spec: OxdnaStageSpec) -> int:
    """How many energy.dat lines a completed stage should produce (~progress denom)."""
    print_energy_every = spec.print_energy_every_override or max(1, spec.steps // 100)
    return max(1, spec.steps // print_energy_every)


def print_conf_interval(spec: OxdnaStageSpec) -> int:
    """Steps between trajectory / last_conf writes — i.e. how often the relaxed
    display gets a fresh frame.  Mirrors ``render_stage_input`` EXACTLY — including
    ``print_conf_interval_override`` (what a user-set "steps per frame" lands in), so
    the disk forecast and the progress ETA describe the frames oxDNA will really write.
    Absent an override it falls back to the legacy ~100 frames/stage rule.
    Used by the progress endpoint to estimate time to the next frame update."""
    return spec.print_conf_interval_override or max(1, spec.steps // 100)
