"""Rank feasible registrations during preview. Replay uses only the recorded choice."""

from dataclasses import replace
from backend.core.phase_join import placements, construct
from backend.core.phase_join_residual import preferred_plan, register_returns
from backend.core.constants import HC_CROSSOVER_PERIOD
from backend.core.phase_join_retry import (
    BridgeSearchError,
    InsertLengthError,
    InsertClosureError,
)
from backend.core.phase_join_clearance import DuplexInterference
from backend.core.phase_join_recovery import residual_plans
from backend.core.phase_join_azimuth import (
    centered_offset,
    translated,
    shift_station,
    MAX_STATION_OFFSET_NM,
)


def _checked(design, body, plan):
    from backend.core.phase_join_clearance import screen
    from backend.core.phase_join_fit import engine

    # Do this once per actual registration, including every retry. Replay
    # already has its cuts and never enters this search.
    blocked, returns = screen(
        design, plan, body.attachment_bp, engine(bool(plan.hex_section))
    )
    if returns:
        raise DuplexInterference(plan, returns)
    return replace(plan, blocked=blocked, compact=not body.drag_preview)


def _attempt(design, body, seed, plan):
    plan = _checked(design, body, plan)
    records = placements(plan, body.attachment_bp)
    if body.drag_preview:
        from backend.core.phase_join_drag import drag_paths

        return (
            plan,
            records,
            None,
            drag_paths(design, plan, body.attachment_bp, records),
        )
    result, report = construct(design, body, seed, records, plan)
    return plan, records, result, report


def _fit(design, body, seed, plan):
    if not plan.hex_section:
        preferred = preferred_plan(plan, body.attachment_bp)
        if preferred.retry:
            try:
                return _attempt(design, body, seed, preferred)
            except ValueError:
                return _attempt(design, body, seed, plan)
    try:
        return _attempt(design, body, seed, plan)
    except BridgeSearchError:
        if plan.beam.angle == 90 and not plan.hex_section:
            raise
        return _attempt(design, body, seed, replace(plan, retry=True))


def _core_contacts(fit):
    """Screen both straight duplexes as well as the fitted through staples."""
    from types import SimpleNamespace
    import numpy as np
    from backend.core.phase_join_ik import surroundings
    from backend.core.phase_join_insert import rebuild
    from backend.core.phase_miter_fit import local_events
    from backend.core.topology_integrity import forced_edge

    plan, _, design, _ = fit
    x, site, edges = surroundings(design, plan)
    mobile = np.zeros(len(x), bool)
    core = {h.id for h in plan.core.values()}
    for (hid, _, _), idx in site.items():
        mobile[idx] = hid in core
    links = design.forced_ligations
    _, inserts = rebuild(design, links)
    coords = [x]
    start = len(x)
    for link in links:
        src, dst = forced_edge(link)
        chain = inserts[link.id]
        coords.append(chain)
        path = [site[src], *range(start, start + len(chain)), site[dst]]
        edges.extend(zip(path, path[1:]))
        start += len(chain)
    graph = SimpleNamespace(
        mov=np.r_[mobile, np.ones(start - len(x), bool)],
        edges=np.array(edges),
        last=np.array([], int),
        hi=np.array([], int),
    )
    return sum(
        map(len, local_events(graph, np.concatenate(coords), np.zeros(start, int)))
    )


def _primary(design, body, seed, plan, obstructions):
    if not plan.hex_section or not plan.core:
        return _fit(design, body, seed, plan)
    chosen = register_returns(plan, body.attachment_bp)
    # A grazing stem may clear the crossbar at another legal return in the
    # same repeat. Skip obstructed registrations before solving either flank.
    candidates = [chosen]
    if chosen is not plan:
        candidates.append(plan)
    if plan.beam.angle <= 15 or plan.beam.angle >= 165:
        candidates.extend(
            replace(plan, pivot=plan.pivot + k)
            for k in range(1, HC_CROSSOVER_PERIOD)
            if plan.pivot + k != chosen.pivot
        )
    best = None
    score = float("inf")
    error = None
    for candidate in candidates:
        try:
            trial = _fit(design, body, seed, candidate)
        except ValueError as exc:
            if isinstance(exc, DuplexInterference):
                obstructions.append((exc.plan, exc.stations))
            if error is None:
                error = exc
            continue
        if body.drag_preview or 15 < plan.beam.angle < 165:
            return trial
        cost = _core_contacts(trial)
        if cost == 0:
            return trial
        if best is None or cost < score:
            best, score = trial, cost
    if best is None:
        raise error
    return best


def _recover(design, body, seed, plan, error, obstructions):
    if (
        isinstance(error, (DuplexInterference, InsertLengthError))
        and plan.hex_section
        and plan.core
    ):
        blocked = obstructions if isinstance(error, DuplexInterference) else []
        for candidate in residual_plans(plan, body.attachment_bp, blocked):
            try:
                return _attempt(design, body, seed, candidate)
            except ValueError:
                continue
    elif not body.drag_preview:
        if isinstance(error, InsertClosureError):
            return _primary(design, body, seed, replace(plan, extend_closure=True), [])
        if isinstance(error, BridgeSearchError):
            return _primary(design, body, seed, replace(plan, expand_ports=True), [])
    raise error


def _at_registration(design, body, seed, plan):
    """Return the fitted pose and whether it needs contact refinement."""
    obstructions = []
    try:
        best = _primary(design, body, seed, plan, obstructions)
    except (BridgeSearchError, DuplexInterference, InsertClosureError) as failure:
        best = _recover(design, body, seed, plan, failure, obstructions)
    if body.drag_preview:
        return best, False

    from backend.core.phase_join_contacts import seam_findings
    from backend.core.phase_join_ik import solve
    from backend.core.phase_join_insert import fit

    selected, records, result, report = best
    lanes, inserts, score = seam_findings(result, selected)
    if not score:
        return best, False
    # A contacting result is advisory. Optional refinements may never
    # displace it with another defective result or prevent Apply.
    try:
        if lanes:
            trial = _attempt(design, body, seed, replace(selected, recut=lanes))
        elif inserts:
            steps = solve(result, selected, resume=True)
            trial = selected, records, fit(result, selected, steps), report
        else:
            return best, True
        if not seam_findings(trial[2], trial[0])[2]:
            return trial, False
    except ValueError:
        pass
    return best, True


def _lateral_fit(design, body, seed, plan, original):
    """Try the minimax center, then refine only near closed registrations."""
    center = centered_offset(plan, body.attachment_bp)
    tried = {0.0}
    anchors = []

    def try_offset(offset, *, refine=False):
        key = round(offset, 12)
        if key in tried:
            return None
        tried.add(key)
        try:
            trial, contacts = _at_registration(
                design, body, seed, translated(plan, offset)
            )
        except ValueError:
            return None
        if not contacts:
            return trial
        if not refine:
            anchors.append(offset)
        return None

    for offset in (center, center - 0.15, center + 0.15):
        if trial := try_offset(offset):
            return trial

    # Contact-free intervals can be narrow. Probe either side of a closed
    # fit, without recursively seeding new searches from the refinements.
    if original is not None:
        anchors.append(0.0)
    for step in (0.025, 0.01, 0.005, 0.05):
        for origin in anchors:
            for offset in (origin - step, origin + step):
                if trial := try_offset(offset, refine=True):
                    return trial
    return None


def search(design, body, seed, plan, *, allow_lateral=True):
    """Keep the original fit whenever possible. Never shift a drag preview."""
    if plan.depth == 0:
        from backend.core.phase_join_zero import construct, drag

        if body.drag_preview:
            return plan, [], None, drag(design, body, plan)
        result, report = construct(design, body, seed, plan)
        return plan, [], result, report
    if plan.curve:
        from backend.core.phase_join_curve import search as curved_search

        return curved_search(design, body, seed, plan)
    try:
        original, contacts = _at_registration(design, body, seed, plan)
    except (BridgeSearchError, DuplexInterference, InsertClosureError):
        if allow_lateral and not body.drag_preview and plan.azimuth:
            trial = _lateral_fit(design, body, seed, plan, None)
            if trial is not None:
                return trial
            # Last resort for a free skew stem. Keep the selected lattice
            # footprint and require a clean fit at the corrected station.
            if not plan.core:
                for fraction in (-0.5, 0.5, -1, 1):
                    shifted = shift_station(plan, fraction * MAX_STATION_OFFSET_NM)
                    try:
                        trial, contacts = _at_registration(design, body, seed, shifted)
                    except ValueError:
                        continue
                    if not contacts:
                        return trial
        raise
    # Shifted results must be clean. Retain the existing advisory behavior
    # for an original closed fit if all refinements fail.
    if allow_lateral and contacts and plan.azimuth:
        return _lateral_fit(design, body, seed, plan, original) or original
    return original
