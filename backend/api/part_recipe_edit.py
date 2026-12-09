"""Rebuild versioned part recipes and their recovery data before publication."""

from time import monotonic

from fastapi import HTTPException
from pydantic import ValidationError

from backend.api import state
from backend.api.part_proof_commands import dependencies, execute
from backend.core.design_diff import encode_child_diff
from backend.core.part_command_errors import CommandContractError
from backend.core.part_edit_identity import preserve_proof_identity
from backend.core.part_history_contract import assess_part_history
from backend.core.part_recipe_publication import preserve_document_state
from backend.core.part_overlay_commands import (
    KINDS as OVERLAY_KINDS,
    command_input,
    edit_entry,
    proof_version_supported,
)
from backend.core.part_history_proof import ProofBudgetExceeded, command_rows, root_design
from backend.core.part_verification_capture import CaptureLimit
from backend.core.validator import validate_design


def is_versioned(entry):
    children = entry.children if entry.feature_type == "routing-cluster" else [entry]
    return any(proof_version_supported(kind, params.get("_proof_version"))
               for kind, params in map(command_input, children))


def supports_recipe_edit(design, entry):
    """Keep recovery editors available until every row has an audited contract."""
    if (
        design.recipe_root is None
        or not is_versioned(entry)
        or design.feature_log_cursor != -1
        or design.feature_log_sub_cursor is not None
    ):
        return False
    try:
        return all(
            dependencies(kind, params).known
            for _, kind, params in command_rows(design, 4000)
        )
    except (ValueError, KeyError, TypeError):
        return False


class CommandReplayError(Exception):
    def __init__(self, feature_id, reason):
        self.feature_id = feature_id
        self.reason = str(reason)
        self.issue = reason.as_issue() if isinstance(reason, CommandContractError) else {
            "code": "command_failed", "detail": self.reason,
        }
        super().__init__(self.reason)


def without_commands(log, removed):
    retained = []
    for entry in log:
        if entry.feature_type == "routing-cluster":
            children = [c for c in entry.children if c.id not in removed]
            if children:
                retained.append(entry.model_copy(update={"children": children}))
        elif entry.id not in removed:
            retained.append(entry)
    return retained


def regenerate(source, log, checkpoint, *, identify_failures=False, attribute_failures=False,
               prefix=None, executor=None, entry_binder=None, use_cache=True, preserve_document=True):
    """Execute input commands only; replace every recovery snapshot and child diff."""

    executor = executor or execute
    from backend.api.part_recovery_budget import RecoveryBudget
    from backend.core.part_replay_cache import ReplayChain
    budget = prefix.budget if prefix is not None else RecoveryBudget()
    # Incremental rebuild (R1): continue the replay chain from the prefix, so
    # unchanged and geometry-independent commands reuse cached results.
    if use_cache and getattr(executor, "chain", None) is None:
        chain = (ReplayChain(position=prefix.position) if prefix is not None and prefix.position
                 else ReplayChain.for_design(source) if prefix is None else None)
        if chain is not None:
            executor = chain.wrap(executor)

    from backend.core.part_suppression import replay_input

    def run(entry, current, *, parent_suppressed=False):
        kind, arguments = replay_input(entry, parent_suppressed=parent_suppressed)
        try:
            return executor(kind, current, arguments)
        except (ValueError, HTTPException) as exc:
            if (isinstance(exc, CommandContractError) and exc.status == "unverified" and not attribute_failures) or not (
                identify_failures or attribute_failures
            ) or (
                isinstance(exc, HTTPException) and exc.status_code in {408, 413, 429}
            ):
                raise
            error = CommandReplayError(entry.id, exc)
            # Edit-time fine-routing removal decides from the exact input state.
            error.input_design, error.command = current, (kind, arguments)
            raise error from exc

    current = (
        prefix.design.model_copy(deep=True)
        if prefix is not None
        else root_design(source.recipe_root, input_sources=source.input_sources).copy_with(id=source.id)
    )
    rebuilt_log = list(prefix.log) if prefix is not None else []
    for entry in log[len(rebuilt_log) :]:
        checkpoint()
        if entry_binder is not None:
            entry = entry_binder(entry, current)
        if entry.feature_type in OVERLAY_KINDS:
            kind, arguments = replay_input(entry)
            current = run(entry, current).copy_with(id=source.id)
            if kind == "deformation":
                entry = entry.model_copy(
                    update={"op_snapshot": current.deformations[-1]}
                )
            rebuilt_log.append(entry)
            current = current.copy_with(feature_log=list(rebuilt_log))
            continue
        started = monotonic()
        before = current.copy_with(feature_log=list(rebuilt_log))
        pre, pre_size = "", 0
        detailed = len(log) <= 8
        if entry.feature_type == "routing-cluster":
            children = []
            for child in entry.children:
                checkpoint()
                if entry_binder is not None:
                    child = entry_binder(child, current)
                updated = run(child, current, parent_suppressed=entry.suppressed)
                a, r, m, size = encode_child_diff(current, updated) if detailed and budget.limit else ("", "", "", 0)
                budget.charge(a, r, m)
                children.append(
                    child.model_copy(
                        update={
                            "diff_added_b64": a,
                            "diff_removed_b64": r,
                            "diff_modified_b64": m,
                            "diff_size_bytes": size,
                        }
                    )
                )
                current = updated.copy_with(id=source.id)
            changes = {
                "children": children,
                "pre_state_gz_b64": pre,
                "pre_state_size_bytes": pre_size,
                "diffs_evicted": False,
            }
        else:
            current = run(entry, current).copy_with(id=source.id)
            changes = {
                "design_snapshot_gz_b64": pre,
                "snapshot_size_bytes": pre_size,
                "diff_added_b64": "",
                "diff_removed_ids": [],
                "diff_modified_b64": "",
                "pre_state_from_previous": False,
            }
        elapsed = monotonic() - started
        save = budget.checkpoint_due(elapsed, final=len(rebuilt_log) + 1 == len(log), detailed=detailed)
        if save:
            pre, pre_size = state.encode_design_snapshot(before)
            post, post_size = state.encode_design_snapshot(current)
            budget.charge(pre, post)
        else:
            post, post_size = "", 0
        if entry.feature_type == "routing-cluster":
            changes.update(pre_state_gz_b64=pre, pre_state_size_bytes=pre_size, diffs_evicted=not detailed or not save)
        else:
            changes.update(design_snapshot_gz_b64=pre, snapshot_size_bytes=pre_size)
        rebuilt_log.append(
            entry.model_copy(
                update={
                    **changes,
                    "post_state_gz_b64": post,
                    "post_state_size_bytes": post_size,
                    "evicted": not save,
                }
            )
        )
        budget.costs[entry.id] = elapsed
        rebuilt_log = budget.retain(rebuilt_log)
        current = current.copy_with(feature_log=list(rebuilt_log))
    if use_cache and getattr(executor, 'chain', None) is not None:
        executor.chain.remember(executor.executor, current)
    return (preserve_document_state(source, current) if preserve_document else current).copy_with(
        feature_log=rebuilt_log,
        feature_log_cursor=-1,
        feature_log_sub_cursor=None,
    )


def prepare_change(source, captured, index, checkpoint, *, params=None, sub_index=None,
                   cascade=False, executor=None, dependency_resolver=None, input_binder=None, targets=None):
    """Build an isolated candidate or cascade preview; never publish session state.

    The ordinary editor and bounded process jobs share exactly this evaluator.
    Recovery payloads are re-encoded from execution, never consumed as inputs.
    """
    executor = executor or execute
    dependency_resolver = dependency_resolver or dependencies
    if index < 0 or index >= len(source.feature_log):
        raise HTTPException(400, detail="Feature index out of range")
    if targets is not None:
        if params is not None or sub_index is not None or not targets:
            raise HTTPException(400, detail="Multi-delete requires feature targets only")
        index = min(target[0] for target in targets)
        for row, child in targets:
            if type(row) is not int or not 0 <= row < len(source.feature_log):
                raise HTTPException(400, detail="Feature index out of range")
            entry = source.feature_log[row]
            if child is not None and (type(child) is not int or entry.feature_type != "routing-cluster"
                                      or not 0 <= child < len(entry.children)):
                raise HTTPException(400, detail="Routing child index out of range")
    from backend.api.part_recipe_prefix import ReplayPrefix

    prefix = ReplayPrefix(source, index, sub_index=sub_index if params is not None else None)
    from backend.core.part_replay_cache import ReplayChain
    proof_executor = ReplayChain.for_design(captured).wrap(executor)
    from backend.api.part_sequence_edit_binding import SequenceEditBinding
    sequence_binding = SequenceEditBinding()

    def prove(kind, design, arguments):
        sequence_binding.observe(kind, design, arguments)
        return prefix.execute(proof_executor, kind, design, arguments)

    # A prior native execution can supply an exact prefix. Cold or invalidated
    # prefixes fall back to ordinary execution; saved snapshots never qualify.
    def resume_proof():
        restored = prefix.resume(proof_executor.chain, executor)
        if params is None and prefix.design is not None:
            # Deletion needs the edit boundary but no per-command input binding.
            # A separately executed exact tip can prove the source without
            # copying every intermediate suffix state. Complete authoring-state
            # comparison below remains mandatory; recovery bodies never qualify.
            tip = ReplayChain.for_design(captured).resume_before(
                executor, captured, len(captured.feature_log))
            if tip is not None and tip[0] == len(captured.feature_log):
                return tip[2], tip[1]
        return restored
    prove.resume_prefix = resume_proof
    proof = assess_part_history(
        captured,
        execute=prove,
        dependencies=dependency_resolver,
        checkpoint=checkpoint,
    )
    if proof["status"] not in {"verified", "reproduced_import"}:
        raise HTTPException(
            409, detail={"code": "recipe_not_reproducible", "assessment": proof}
        )
    # Original entries supply labels/provenance only. Recovery bytes are never decoded.
    log = list(source.feature_log)
    if index < 0 or index >= len(log):
        raise HTTPException(400, detail="Feature index out of range")
    entry = log[index]
    candidate = None
    if params is not None:
        if sub_index is not None:
            if entry.feature_type != "routing-cluster" or not 0 <= sub_index < len(
                entry.children
            ):
                raise HTTPException(400, detail="Routing child index out of range")
            child = entry.children[sub_index]
            children = list(entry.children)
            kind = command_input(child)[0]
            try:
                from backend.api.part_routing_edit_inputs import KINDS as ROUTING_EDIT_KINDS, normalize, bind_prefix
                changed = {**child.params, **params}
                if kind in ROUTING_EDIT_KINDS:
                    changed = (input_binder(kind, changed, prefix.child_design)
                               if input_binder is not None else
                               bind_prefix(kind, normalize(kind, child.params, params), prefix.child_design))
                elif input_binder is not None:
                    raise CommandContractError("Unsupported owned routing child",
                                               code="invalid_routing_input")
            except CommandContractError as exc:
                raise HTTPException(409, detail={**exc.as_issue(), "feature_id": child.id}) from exc
            children[sub_index] = child.model_copy(
                update={
                    "params": preserve_proof_identity(
                        child.params, changed, kind=kind
                    )
                }
            )
            log[index] = entry.model_copy(update={"children": children})
        elif entry.feature_type in OVERLAY_KINDS:
            try:
                if entry.feature_type == "cluster_op":
                    from backend.api.part_transform_inputs import edit_transform_entry

                    log[index] = edit_transform_entry(entry, params, prefix.design)
                else:
                    log[index] = edit_entry(entry, params, prefix=prefix.design)
            except CommandContractError as exc:
                raise HTTPException(409, detail={**exc.as_issue(), "feature_id": entry.id}) from exc
        elif entry.feature_type == "snapshot":
            if entry.op_kind in {"placement-poses", "nucleotide-transform", "nucleotide-transform-batch",
                                  "nucleotide-transform-delete"}:
                from backend.api.part_transform_inputs import edit_transform_entry

                try:
                    log[index] = edit_transform_entry(entry, params, prefix.design)
                except CommandContractError as exc:
                    raise HTTPException(409, detail={**exc.as_issue(), "feature_id": entry.id}) from exc
            else:
                log[index] = entry.model_copy(
                    update={
                        "params": preserve_proof_identity(
                            entry.params, {**entry.params, **params}, kind=entry.op_kind
                        )
                    }
                )
            if input_binder is not None:
                # Private owned-editor binding, after identity preservation and
                # original input proof. Untouched rows keep their saved receipts.
                bound = input_binder(entry.op_kind, log[index].params, prefix.design)
                log[index] = log[index].model_copy(update={"params": bound})
        else:
            raise HTTPException(
                400, detail="Use a child target to edit a routing command"
            )
        if entry.feature_type == "snapshot" and entry.op_kind == "sweep":
            from backend.core.sweep import SweepRequest

            normalized = SweepRequest.model_validate(log[index].params).model_dump(
                mode="json"
            )
            log[index] = log[index].model_copy(
                update={"params": preserve_proof_identity(entry.params, normalized)}
            )
    else:
        if targets is not None:
            targets = {command.id for row, child in targets
                       for command in ([log[row].children[child]] if child is not None else
                                       log[row].children if log[row].feature_type == "routing-cluster" else [log[row]])}
        elif sub_index is not None:
            if entry.feature_type != "routing-cluster" or not 0 <= sub_index < len(
                entry.children
            ):
                raise HTTPException(400, detail="Routing child index out of range")
            targets = {entry.children[sub_index].id}
        else:
            targets = (
                {c.id for c in entry.children}
                if entry.feature_type == "routing-cluster"
                else {entry.id}
            )
        removed, reasons, issues = set(targets), {}, {}
        # Conservative graph edges describe possible effects, not commands
        # that must be deleted. Replay survivors to resolve actual failures.
        # A failed builder may mutate its candidate; restart from the root
        # after removing that row, never continue from partially changed data.
        while True:
            checkpoint()
            try:
                candidate = regenerate(
                    source,
                    without_commands(log, removed),
                    checkpoint,
                    identify_failures=True,
                    prefix=prefix, executor=executor,
                )
                break
            except CommandReplayError as exc:
                removed.add(exc.feature_id)
                reasons[exc.feature_id] = exc.reason
                issues[exc.feature_id] = exc.issue
        if removed - targets and not cascade:
            return {
                "needs_cascade_decision": True,
                "target_index": index,
                "target_label": getattr(entry, "label", entry.feature_type),
                "dependents": [
                    {
                        "index": i,
                        "label": getattr(e, "label", e.feature_type),
                        "feature_ids": sorted(ids & (removed - targets)),
                        "reasons": {
                            fid: reasons[fid] for fid in ids & reasons.keys()
                        },
                        "issues": {
                            fid: issues[fid] for fid in ids & issues.keys()
                        },
                    }
                    for i, e in enumerate(log)
                    if (
                        ids := (
                            {c.id for c in e.children}
                            if e.feature_type == "routing-cluster"
                            else {e.id}
                        )
                    )
                    & (removed - targets)
                ],
            }
    auto_removed = []
    try:
        working_log = log
        while candidate is None:
            try:
                candidate = regenerate(source, working_log, checkpoint, prefix=prefix,
                                       executor=executor, attribute_failures=True,
                                       entry_binder=sequence_binding.bind if params is not None
                                       and getattr(entry, 'op_kind', None) == 'sweep' else None)
            except CommandReplayError as exc:
                # cadnano-style: an edit that leaves a fine-routing feature with no
                # strand at any of its positions removes that feature (reported);
                # every other failure still refuses and names the feature.
                removal = _fine_routing_removal(working_log, exc) if params is not None else None
                if removal is None:
                    raise
                auto_removed.append(removal)
                working_log = without_commands(working_log, {exc.feature_id})
        from backend.core.part_structure_gate import require_valid_structure
        require_valid_structure(candidate, checkpoint=checkpoint)
    except CommandReplayError as exc:
        raise HTTPException(409, detail={**exc.issue, "feature_id": exc.feature_id}) from exc
    except CommandContractError as exc:
        raise HTTPException(409, detail=exc.as_issue()) from exc
    except ValidationError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    except (HTTPException, ProofBudgetExceeded):
        raise
    except Exception as exc:
        raise HTTPException(
            409, detail={"code": "regeneration_failed", "message": str(exc)}
        ) from exc
    report = validate_design(candidate)
    report.auto_removed_features = auto_removed
    checkpoint()
    return candidate, report


def _fine_routing_removal(log, exc):
    """Report entry when the failing command is a Fine Routing child whose targets
    are all unoccupied (or gone) in the state just before it; otherwise None."""
    from backend.core.fine_routing_targets import describe, no_longer_applies

    design = getattr(exc, "input_design", None)
    command = getattr(exc, "command", None)
    if design is None or command is None:
        return None
    child = next((c for e in log if e.feature_type == "routing-cluster"
                  for c in e.children if c.id == exc.feature_id), None)
    if child is None:
        return None
    kind, params = command
    if not no_longer_applies(kind, params, design):
        return None
    return {"feature_id": exc.feature_id, "kind": kind, "label": child.label or describe(kind, params),
            "reason": exc.reason}


def change_recipe(index, *, params=None, sub_index=None, cascade=False,
                  expected_design_id=None, expected_revision=None, expected_feature_id=None,
                  complete_geometry=False, compact_geometry=False, input_binder=None, capture_source=None, targets=None):
    from backend.api.crud import _design_replace_response, _design_response_with_geometry
    from backend.api.part_history_verification import _slot
    from backend.api.part_source_bound_route import require_current
    from backend.api.part_publication_policy import resolve as publication_policy
    from backend.api.doc_context import get_current_doc
    from time import perf_counter
    timing, phase = {}, perf_counter()

    if not _slot.acquire(blocking=False):
        raise HTTPException(429, detail="A part history operation is already running")
    try:
        with state._lock:
            require_current()
            session = state._session()
            selected_source, selected_revision = session.design, session.revision
            session_identity = session.identity
            policy_generation = publication_policy(get_current_doc()).generation
            if ((expected_design_id is not None and (selected_source is None or selected_source.id != expected_design_id))
                    or (expected_revision is not None and selected_revision != expected_revision)):
                raise HTTPException(409, detail="The selected part or revision changed. Select the features again.")
            if complete_geometry:
                if (selected_source is None or selected_source.id != expected_design_id
                        or type(expected_revision) is not int or selected_revision != expected_revision
                        or not 0 <= index < len(selected_source.feature_log)
                        or selected_source.feature_log[index].id != expected_feature_id):
                    raise HTTPException(409, detail="The selected feature, part or revision changed. Reopen the editor.")
                state._assert_active_loadout_editable(selected_source)
                if selected_source.feature_log_cursor != -1 or selected_source.feature_log_sub_cursor is not None:
                    raise HTTPException(409, detail="Return to the latest feature before editing inputs.")
        source, captured, revision = (capture_source or state.capture_design_for_verification)()
        timing['capture_ms'] = (perf_counter() - phase) * 1000
        phase = perf_counter()
        if source is not selected_source or revision != selected_revision:
            raise HTTPException(409, detail="The part changed during recipe capture.")
        def checkpoint():
            # Stop stale work, not valid work that happens to take five seconds.
            if not state.verification_source_matches(get_current_doc(), source, revision,
                    expected_session_identity=session_identity,
                    expected_policy_generation=policy_generation):
                raise HTTPException(409, detail="The part changed during recipe regeneration.")

        prepared = prepare_change(source, captured, index, checkpoint,
                                  params=params, sub_index=sub_index, cascade=cascade, input_binder=input_binder, targets=targets)
        if isinstance(prepared, dict):
            return prepared
        candidate, report = prepared
        timing['replay_validation_ms'] = (perf_counter() - phase) * 1000
        phase = perf_counter()
        state.set_design(candidate, expected_revision=revision, expected_source=source,
            expected_session_identity=session_identity, expected_policy_generation=policy_generation)
        timing['commit_ms'] = (perf_counter() - phase) * 1000
        phase = perf_counter()
        response = (_design_response_with_geometry(candidate, report, embed_straight=True,
                    normalize_legacy=False, full_feature_log=True,
                    compact_deformed=compact_geometry) if complete_geometry else
                    _design_replace_response(source, candidate, report))
        timing['response_ms'] = (perf_counter() - phase) * 1000
        response['feature_edit_timing'] = timing
        removed = getattr(report, "auto_removed_features", [])
        if removed:
            response["removed_features"] = removed
            response["placement_warnings"] = [*response.get("placement_warnings", []),
                f"Removed {len(removed)} fine-routing feature(s) whose positions are no longer "
                "occupied by a strand: " + ", ".join(r["label"] for r in removed)]
        return response
    except ValidationError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    except (CaptureLimit, ProofBudgetExceeded) as exc:
        raise HTTPException(413, detail=str(exc)) from exc
    finally:
        _slot.release()
