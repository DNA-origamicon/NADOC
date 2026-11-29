"""Portable provenance/validation sidecars for numeric Corner lookup archives.

These records describe evidence, never approve geometry or launch simulations.
oxDNA coordinates require a separately recorded atomistic conversion before they
can supply an atomistic lookup. Validation remains scoped to the tested subject.
"""
from hashlib import file_digest, sha256
import json
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

Digest = Annotated[str, Field(pattern=r'^[0-9a-f]{64}$')]
Text = Annotated[str, Field(min_length=1)]


class Record(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Artifact(Record):
    path: Text
    sha256: Digest

    def verify(self, root):
        root = Path(root).resolve()
        path = (root / self.path).resolve()
        if Path(self.path).is_absolute() or not path.is_relative_to(root):
            raise ValueError('Lookup evidence path must stay within its portable root')
        with path.open('rb') as stream:
            if file_digest(stream, 'sha256').hexdigest() != self.sha256:
                raise ValueError(f'Lookup evidence digest mismatch: {self.path}')
        return path


class Validation(Record):
    engine: Text
    engine_version: Text
    subject_sha256: Digest
    verdict: Literal['passed', 'failed', 'incomplete']
    protocol: Text
    scope: Text
    conditions: dict[str, object] = Field(min_length=1)
    criteria: dict[str, object] = Field(min_length=1)
    reviewer: Text
    # Date is descriptive; identity is bound to immutable inputs and outputs.
    recorded_at: Text
    evidence: dict[str, Artifact] = Field(min_length=1)

    @model_validator(mode='after')
    def require_oxdna_inputs(self):
        if self.engine.lower() == 'oxdna':
            required = {'topology', 'configuration', 'input', 'trajectory', 'report', 'mapping'}
            if not required <= self.evidence.keys():
                raise ValueError('oxDNA validation needs topology, configuration, input, trajectory, report and atomistic mapping evidence')
        return self


class PlacementSource(Record):
    template_id: Text
    subject_sha256: Digest
    origin: Literal['native-fit', 'ring-repair', 'oxdna-relaxed', 'external']
    representation: Literal['atomistic-nm-v1', 'oxdna-nucleotide-v1'] = 'atomistic-nm-v1'
    construction_sha256: Digest
    process: Artifact
    conversion: Artifact | None = None
    validations: list[Validation] = Field(default_factory=list)

    @model_validator(mode='after')
    def bind_validation(self):
        if any(v.subject_sha256 != self.subject_sha256 for v in self.validations):
            raise ValueError('Validation belongs to different placement coordinates or endpoints')
        if self.origin == 'oxdna-relaxed' and self.representation == 'atomistic-nm-v1' and self.conversion is None:
            raise ValueError('oxDNA-derived atomistic placements need a recorded conversion artifact')
        return self

    def validated_by(self, engine):
        records = [v for v in self.validations if v.engine.lower() == engine.lower()]
        # Conflicting or incomplete evidence is not silently hidden by one pass.
        return bool(records) and all(v.verdict == 'passed' for v in records)


class TableSource(Record):
    id: Text
    manifest: Artifact
    coordinates: Artifact
    placements: list[PlacementSource] = Field(min_length=1)


class Catalog(Record):
    schema_version: Literal['nadoc.corner-lookup-sources.v1'] = 'nadoc.corner-lookup-sources.v1'
    tables: list[TableSource] = Field(min_length=1)

    @model_validator(mode='after')
    def unique_ids(self):
        if len({t.id for t in self.tables}) != len(self.tables):
            raise ValueError('Duplicate lookup source table')
        for table in self.tables:
            if len({p.template_id for p in table.placements}) != len(table.placements):
                raise ValueError('Duplicate placement identity within lookup table')
        return self

    def candidates(self, *, engine=None):
        """Evidence-filtered identities only; exact matching/screening still required."""
        return [(table.id, placement.template_id) for table in self.tables for placement in table.placements
                if placement.representation == 'atomistic-nm-v1'
                and (engine is None or placement.validated_by(engine))]


def subject_digest(anchor_keys, anchors, fit_keys, xyz):
    """Bind validation to atom chemistry/identity, endpoints and full precision fit."""
    digest = sha256(json.dumps([anchor_keys, fit_keys], separators=(',', ':'), allow_nan=False).encode())
    for keys, points in ((anchor_keys, anchors), (fit_keys, xyz)):
        array = np.asarray(points, dtype='<f8')
        if array.shape != (len(keys), 3) or not np.isfinite(array).all():
            raise ValueError('Invalid placement coordinates')
        digest.update(str(array.shape).encode())
        digest.update(array.tobytes())
    return digest.hexdigest()


def table_subjects(manifest, coordinates):
    result = {}
    with np.load(coordinates, allow_pickle=False) as clouds:
        for case in manifest['cases']:
            for label, keys in case['numeric_atom_keys'].items():
                identity = f"{case['case']}-{label}"
                if identity in result:
                    raise ValueError('Duplicate archived template')
                result[identity] = subject_digest(keys['anchors'], clouds[identity+'-anchors'],
                                                 keys['fit'], clouds[identity+'-fit'])
    return result


def load_catalog(path, *, root):
    """Fail closed on stale coordinates, missing evidence or mismatched receipts."""
    catalog = Catalog.model_validate_json(Path(path).read_text())
    verified = {}
    def verify(artifact):
        key = artifact.path, artifact.sha256
        if key not in verified:
            verified[key] = artifact.verify(root)
        return verified[key]
    for table in catalog.tables:
        manifest = json.loads(verify(table.manifest).read_text())
        subjects = table_subjects(manifest, verify(table.coordinates))
        sources = {f"{case['case']}-{label}": case['source'] for case in manifest['cases']
                   for label in case['numeric_atom_keys']}
        if set(subjects) != {p.template_id for p in table.placements}:
            raise ValueError('Lookup source inventory differs from its numeric archive')
        for placement in table.placements:
            if subjects[placement.template_id] != placement.subject_sha256:
                raise ValueError('Lookup placement identity does not match its validation subject')
            source = sources[placement.template_id]
            if (placement.construction_sha256 != source['source_sha256']
                    or placement.process.path != source['review']
                    or placement.process.sha256 != manifest['provenance_inputs'].get(source['review'])):
                raise ValueError('Lookup construction/process differs from archived provenance')
            verify(placement.process)
            if placement.conversion:
                verify(placement.conversion)
            for record in placement.validations:
                for artifact in record.evidence.values():
                    verify(artifact)
    return catalog


def catalog_for_table(table_root, *, root, table_id):
    """Initialize existing reviewed donors with NO simulation validation claims."""
    table_root, root = Path(table_root).resolve(), Path(root).resolve()
    def artifact(path):
        path = Path(path).resolve()
        with path.open('rb') as stream:
            digest = file_digest(stream, 'sha256').hexdigest()
        return Artifact(path=str(path.relative_to(root)), sha256=digest)
    manifest_path, cloud_path = table_root/'scan.json', table_root/'numeric-clouds.npz'
    manifest = json.loads(manifest_path.read_text())
    subjects = table_subjects(manifest, cloud_path)
    placements = []
    artifacts = {}
    for case in manifest['cases']:
        source = case['source']
        review = source['review']
        if review not in artifacts:
            artifacts[review] = artifact(root/review)
            expected = manifest['provenance_inputs'].get(review)
            if artifacts[review].sha256 != expected:
                raise ValueError('Donor process differs from the compiled provenance')
        for label in case['numeric_atom_keys']:
            identity = f"{case['case']}-{label}"
            placements.append(PlacementSource(template_id=identity, subject_sha256=subjects[identity],
                origin='ring-repair', construction_sha256=source['source_sha256'], process=artifacts[review]))
    return Catalog(tables=[TableSource(id=table_id, manifest=artifact(manifest_path),
                                    coordinates=artifact(cloud_path), placements=placements)])
