"""Derive a new part from a selection by slicing and independently replaying history.

The static command contracts serialize most authoring commands through the
part-topology barrier, so they cannot say which rows a selection needs (two
separate extrusions are both barrier writers). This module therefore:

1. resolves the selection to whole helices and the entities that live only on
   them, refusing selections whose strands/crossovers/clusters cross the boundary;
2. proposes a row subset from *replayed* per-command effects (never saved diffs);
3. accepts the subset only after an independent replay reproduces every selected
   entity, creates nothing else, and matches native per-nucleotide geometry.

Two context differences are reported, never hidden: a helix registered in a
lattice frame owned by an excluded feature, and count-derived cluster names.
Both are allowed only when the geometry check passes. Everything else must match.

Executors and geometry are injected; this module never touches sessions or files.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import pairwise

from backend.core.base_keys import XB_HELIX, parse_base_key
from backend.core.feature_dependencies import (
    _id_map,
    _object_refs,
    snapshot_delta,
    snapshot_removed,
)
from backend.core.part_command_errors import CommandContractError

MAX_SELECTION_REFS = 20_000
MAX_COMMANDS = 4_000
GEOMETRY_TOLERANCE_NM = 1e-6
MAX_REPORTED_CUTS = 200
_UNSUPPORTED_KINDS = {"part_group", "protein", "nanoparticle"}
# Non-id authoring fields scanned for references to selected ids. Collections
# in _ID_COLLECTIONS are handled by the id-level effect delta.
_SCANNED_FIELDS = (
    "deformations", "nucleotide_transforms", "overhang_bindings", "connection_versions",
    "duplexes", "nanoparticles", "nanoparticle_conjugations", "nanoparticle_connection_versions",
    "staple_groups", "crossover_constraints", "group_organization",
)


class SelectionExtractError(CommandContractError):
    """The selection cannot become a verified standalone part; nothing is written."""

    def __init__(self, detail, *, code="selection_extract_refused", entities=None, features=None, cuts=None):
        super().__init__(detail, code=code)
        self.entities = sorted(entities or [])[:50]
        self.features = list(features or [])[:50]
        self.cuts = list(cuts or [])[:MAX_REPORTED_CUTS]
        self.cut_count = len(cuts or [])

    def as_issue(self):
        issue = super().as_issue()
        if self.entities:
            issue["entities"] = self.entities
        if self.features:
            issue["features"] = self.features
        if self.cut_count:
            issue["cuts"] = self.cuts
            issue["cut_count"] = self.cut_count
        return issue


@dataclass(frozen=True)
class SelectionScope:
    helix_ids: frozenset
    target_ids: frozenset
    notes: tuple = ()


@dataclass
class CommandEffect:
    command_id: str
    kind: str
    label: str
    touched: set = field(default_factory=set)
    added: set = field(default_factory=set)
    mentions: set = field(default_factory=set)


# ── selection → helices ───────────────────────────────────────────────────────

def _strand_helices(strand):
    return {d.helix_id for d in strand.domains or [] if getattr(d, "helix_id", None)}


def _key_helices(design, key):
    parsed = parse_base_key(key)
    if parsed is None:
        raise SelectionExtractError(f"Unrecognized base reference {key!r}", code="invalid_selection")
    if parsed.helix_id == XB_HELIX:
        for item in [*design.crossovers, *design.forced_ligations]:
            if item.id == parsed.crossover_id:
                return _object_refs(item, design)
        raise SelectionExtractError("Selected crossover base no longer exists", code="stale_selection")
    if parsed.helix_id.startswith("__ext_"):
        identity = parsed.helix_id[len("__ext_"):]
        extension = next((x for x in design.extensions if x.id == identity), None)
        strand = next((s for s in design.strands if extension and s.id == extension.strand_id), None)
        if strand is None:
            raise SelectionExtractError("Selected extension no longer exists", code="stale_selection")
        return _strand_helices(strand)
    if parsed.helix_id.startswith("__lnk__"):
        raise SelectionExtractError("Overhang-connection linker bases cannot seed a new part yet; "
                                    "select the connected strands or clusters instead",
                                    code="unsupported_selection")
    return {parsed.helix_id}


def resolve_selection_helices(design, refs):
    """Map canonical selection refs to the whole helices the new part will own."""
    if type(refs) is not list or not refs:
        raise SelectionExtractError("Select at least one cluster, strand, domain or base", code="empty_selection")
    if len(refs) > MAX_SELECTION_REFS:
        raise SelectionExtractError("Selection exceeds its bounded size", code="selection_limit")
    strands = {s.id: s for s in design.strands}
    helices = {h.id for h in design.helices}
    out = set()
    for ref in refs:
        if type(ref) is not dict or type(ref.get("kind")) is not str:
            raise SelectionExtractError("Invalid selection reference", code="invalid_selection")
        kind = ref["kind"]
        if kind in _UNSUPPORTED_KINDS:
            raise SelectionExtractError(f"'{kind}' selections cannot seed a new part yet", code="unsupported_selection")
        if kind == "cluster":
            cluster = next((c for c in design.cluster_transforms if c.id == ref.get("id")), None)
            if cluster is None:
                raise SelectionExtractError("Selected cluster no longer exists", code="stale_selection")
            out.update(cluster.helix_ids or [])
            for dom in cluster.domain_ids or []:
                strand = strands.get(dom.strand_id)
                if strand and 0 <= dom.domain_index < len(strand.domains):
                    out.add(strand.domains[dom.domain_index].helix_id)
            for key in cluster.base_ids or []:
                out.update(_key_helices(design, key))
        elif kind == "strand":
            if ref.get("id") not in strands:
                raise SelectionExtractError("Selected strand no longer exists", code="stale_selection")
            out.update(_strand_helices(strands[ref["id"]]))
        elif kind == "domain":
            strand = strands.get(ref.get("strandId", ref.get("strand_id")))
            index = ref.get("domainIndex", ref.get("domain_index"))
            if strand is None or type(index) is not int or not 0 <= index < len(strand.domains):
                raise SelectionExtractError("Selected domain no longer exists", code="stale_selection")
            out.add(strand.domains[index].helix_id)
        elif kind in ("base", "end"):
            out.update(_key_helices(design, ref.get("key")))
        elif kind == "bond":
            out.update(_key_helices(design, ref.get("fromKey")))
            out.update(_key_helices(design, ref.get("toKey")))
        elif kind == "crossover":
            collection = design.forced_ligations if ref.get("subtype") == "forced_ligation" else design.crossovers
            item = next((x for x in collection if x.id == ref.get("id")), None)
            if item is None:
                raise SelectionExtractError("Selected crossover no longer exists", code="stale_selection")
            out.update(_object_refs(item, design))
        elif kind == "overhang":
            item = next((x for x in design.overhangs if x.id == ref.get("id")), None)
            if item is None:
                raise SelectionExtractError("Selected overhang no longer exists", code="stale_selection")
            out.update(h for h in (item.helix_id, getattr(item, "unpaired_source_helix_id", None)) if h)
            if item.strand_id in strands:
                out.update(_strand_helices(strands[item.strand_id]))
        elif kind == "extension":
            item = next((x for x in design.extensions if x.id == ref.get("id")), None)
            if item is None or item.strand_id not in strands:
                raise SelectionExtractError("Selected extension no longer exists", code="stale_selection")
            out.update(_strand_helices(strands[item.strand_id]))
        else:
            raise SelectionExtractError(f"Unsupported selection kind {kind!r}", code="unsupported_selection")
    out &= helices
    if not out:
        raise SelectionExtractError("The selection does not include any helix", code="empty_selection")
    return frozenset(out)


# ── helices → entity scope ────────────────────────────────────────────────────

def _refs(item, design):
    refs = set(_object_refs(item, design))
    if item.__class__.__name__ == "ClusterRigidTransform":
        refs.update(item.helix_ids or [])
        for key in item.base_ids or []:
            parsed = parse_base_key(key)
            if parsed is not None and parsed.helix_id != XB_HELIX:
                refs.add(parsed.helix_id)
    return refs


def _identity_pose(cluster):
    return (list(cluster.translation) == [0.0, 0.0, 0.0]
            and list(cluster.rotation) == [0.0, 0.0, 0.0, 1.0])


def selection_scope(design, helix_ids):
    """Return every id-bearing entity that lives only on ``helix_ids``.

    Refuse items that reference both selected and unselected entities: a part
    cannot contain half a strand, crossover or posed cluster.
    """
    items = _id_map(design)
    selected = set(helix_ids)
    candidates = {iid: _refs(item, design) - {iid} for iid, item in items.items()
                  if iid not in selected}
    # Greatest fixpoint: mutually referencing records (a strand and its own
    # overhang) stay together unless one of them reaches an unselected entity.
    allowed = selected | {iid for iid, refs in candidates.items() if refs}
    changed = True
    while changed:
        changed = False
        for iid in [i for i in allowed if i in candidates]:
            if not candidates[iid] <= allowed:
                allowed.discard(iid)
                changed = True
    # Keep only records connected to the selected helices.
    inside = set(selected)
    changed = True
    while changed:
        changed = False
        for iid in [i for i in allowed if i not in inside]:
            if candidates[iid] & inside:
                inside.add(iid)
                changed = True
    notes = []
    boundary = {iid: refs for iid, refs in candidates.items() if iid not in inside and refs & inside}
    for iid in list(boundary):
        item = items[iid]
        # An unposed grouping that merely lists other helices too owns no
        # geometry for the selection; it is excluded and reported.
        if item.__class__.__name__ == "ClusterRigidTransform" and _identity_pose(item):
            notes.append(f"Cluster '{item.name}' spans helices outside the selection and was not included")
            del boundary[iid]
    if boundary:
        raise SelectionExtractError(
            "This selection needs to be nicked or cut to move to its own file.",
            code="selection_needs_cut", entities=boundary,
            cuts=boundary_cuts(design, items, boundary, helix_ids))
    return SelectionScope(helix_ids=frozenset(helix_ids), target_ids=frozenset(inside), notes=tuple(notes))


def _side(helix_id, bp):
    return {"helix_id": helix_id, "bp": bp}


def boundary_cuts(design, items, boundary, helix_ids):
    """Describe where the selection would have to be cut, without changing anything.

    Strand junctions are the authoritative cut sites: each adjacent domain pair
    whose helices fall on opposite sides of the selection. Crossover or
    forced-ligation records realized by one of those junctions are not repeated.
    Posed clusters and any other boundary-crossing record are listed as-is.
    """
    inside = set(helix_ids)
    cuts, sites = [], set()
    for iid in sorted(boundary):
        item = items[iid]
        if item.__class__.__name__ != "Strand":
            continue
        domains = item.domains or []
        for a, b in pairwise(domains):
            if (a.helix_id in inside) == (b.helix_id in inside):
                continue
            sites.add(frozenset({(a.helix_id, a.end_bp), (b.helix_id, b.start_bp)}))
            cuts.append({"kind": "strand_junction", "strand_id": iid,
                         "from": _side(a.helix_id, a.end_bp), "to": _side(b.helix_id, b.start_bp),
                         "leaves_selection": a.helix_id in inside})
    for iid in sorted(boundary):
        item = items[iid]
        name = item.__class__.__name__
        if name == "Strand":
            if not any(c.get("strand_id") == iid for c in cuts):
                cuts.append({"kind": "other", "id": iid, "type": "Strand"})
        elif name == "Crossover":
            ends = ((item.half_a.helix_id, item.half_a.index), (item.half_b.helix_id, item.half_b.index))
            if frozenset(ends) not in sites:
                cuts.append({"kind": "crossover", "id": iid, "from": _side(*ends[0]), "to": _side(*ends[1])})
        elif name == "ForcedLigation":
            ends = ((item.three_prime_helix_id, item.three_prime_bp), (item.five_prime_helix_id, item.five_prime_bp))
            if frozenset(ends) not in sites:
                cuts.append({"kind": "forced_ligation", "id": iid, "from": _side(*ends[0]), "to": _side(*ends[1])})
        elif name == "ClusterRigidTransform":
            cuts.append({"kind": "cluster", "id": iid, "name": item.name})
        else:
            cuts.append({"kind": "other", "id": iid, "type": name})
    return cuts


# ── replayed effects → candidate rows ─────────────────────────────────────────

def _string_leaves(value, out):
    if isinstance(value, str):
        out.add(value)
    elif isinstance(value, dict):
        for item in value.values():
            _string_leaves(item, out)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _string_leaves(item, out)
    return out


def _field_json(design, name):
    value = getattr(design, name, None)
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, list):
        return [v.model_dump(mode="json") if hasattr(v, "model_dump") else v for v in value]
    return value


def command_effects(design, *, execute, root_design, command_rows, checkpoint=lambda: None):
    """Replay the saved inputs once, recording which ids each command touched."""
    labels = {}
    for entry in design.feature_log:
        for child in (entry.children if entry.feature_type == "routing-cluster" else None) or [entry]:
            labels[child.id] = str(getattr(child, "label", None) or getattr(child, "op_kind", None) or child.feature_type)
    current = root_design(design.recipe_root, input_sources=design.input_sources)
    effects = []
    for command_id, kind, params in command_rows(design, MAX_COMMANDS):
        checkpoint()
        updated = execute(kind, current, params)
        added, modified = snapshot_delta(current, updated)
        effect = CommandEffect(command_id, kind, labels.get(command_id, kind)[:256],
                               touched=added | modified | snapshot_removed(current, updated), added=added)
        for name in _SCANNED_FIELDS:
            before, after = _field_json(current, name), _field_json(updated, name)
            if before != after:
                _string_leaves(before, effect.mentions)
                _string_leaves(after, effect.mentions)
        effects.append(effect)
        current = updated
    return effects, current


def relevant_commands(effects, scope):
    target = scope.target_ids
    return [e for e in effects if e.touched & target or e.mentions & target]


# ── verification ──────────────────────────────────────────────────────────────

def _comparable(item, ignore):
    return item.model_dump(mode="json", exclude=ignore)


def compare_extraction(source, result, scope, effects, *, geometry):
    """Accept only exact reproduction of the selection (with reported context notes)."""
    src, out = _id_map(source), _id_map(result)
    target = set(scope.target_ids)
    extras = set(out) - target
    if extras:
        creators = [{"id": e.command_id, "label": e.label} for e in effects if e.added & extras]
        raise SelectionExtractError(
            "Retained features also create entities outside the selection. "
            "A feature cannot be split; select everything it created or edit the source first.",
            code="selection_feature_overlap", entities=extras, features=creators)
    missing = target - set(out)
    if missing:
        raise SelectionExtractError("Replaying the retained features did not recreate the selection",
                                    code="selection_replay_incomplete", entities=missing)
    notes, mismatched = [], set()
    for iid in sorted(target):
        a, b = src[iid], out[iid]
        if a == b:
            continue
        kind = a.__class__.__name__
        if kind == "Helix" and _comparable(a, {"lattice_frame_id"}) == _comparable(b, {"lattice_frame_id"}):
            notes.append(f"Helix {iid} was registered to lattice frame {a.lattice_frame_id!r} owned by an "
                         "unselected feature; it uses the new part's default frame (geometry verified identical)")
            continue
        if kind == "ClusterRigidTransform" and _comparable(a, {"name"}) == _comparable(b, {"name"}):
            notes.append(f"Cluster '{a.name}' is named '{b.name}' in the new part (count-derived default name)")
            continue
        mismatched.add(iid)
    if mismatched:
        raise SelectionExtractError(
            "The selection depends on excluded features: replaying only its own history changes it",
            code="selection_hidden_dependency", entities=mismatched)
    before, after = geometry(source, scope.helix_ids), geometry(result, scope.helix_ids)
    if before.keys() != after.keys():
        raise SelectionExtractError("Nucleotide sets differ after replay", code="selection_geometry_mismatch",
                                    entities=set(map(str, before.keys() ^ after.keys())))
    worst = 0.0
    for key, pos in before.items():
        other = after[key]
        worst = max(worst, max(abs(x - y) for x, y in zip(pos, other)))
    if worst > GEOMETRY_TOLERANCE_NM:
        raise SelectionExtractError(
            f"Selected geometry moves by up to {worst:.4g} nm without excluded features "
            "(for example a lattice frame placed by another cluster)", code="selection_geometry_mismatch")
    return notes


def nucleotide_positions(geometry_for_design):
    """Adapter: key Full-view nucleotides of selected helices by stable identity."""
    def positions(design, helix_ids):
        out = {}
        for nuc in geometry_for_design(design):
            if nuc.get("helix_id") not in helix_ids:
                continue
            key = (nuc["helix_id"], nuc["bp_index"], str(nuc["direction"]), nuc.get("copy_k"),
                   nuc.get("strand_id"))
            out[key] = tuple(nuc["backbone_position"]) + tuple(nuc["base_position"])
        return out
    return positions


def extraction_plan(source, refs, *, execute, root_design, command_rows, geometry, checkpoint=lambda: None):
    """Return (scope, effects, retained, excluded) for a source at its history end."""
    if source.recipe_root is None or source.recipe_root.kind != "empty":
        raise SelectionExtractError("Only parts built from native features (not an imported snapshot) "
                                    "can be split by selection", code="unsupported_root")
    if source.feature_log_cursor != -1 or source.feature_log_sub_cursor is not None:
        raise SelectionExtractError("Move the feature-history marker to the end before saving a selection",
                                    code="historical_cursor")
    helix_ids = resolve_selection_helices(source, refs)
    scope = selection_scope(source, helix_ids)
    effects, replayed = command_effects(source, execute=execute, root_design=root_design,
                                        command_rows=command_rows, checkpoint=checkpoint)
    if _id_map(replayed).keys() != _id_map(source).keys():
        raise SelectionExtractError("The open part does not reproduce from its own history",
                                    code="source_not_reproducible")
    retained = relevant_commands(effects, scope)
    if not retained:
        raise SelectionExtractError("No recorded feature produced the selection", code="selection_without_process")
    retained_ids = {e.command_id for e in retained}
    excluded = [e for e in effects if e.command_id not in retained_ids]
    return scope, effects, retained, excluded
