"""Stateless optical trajectory input. Progress exists only while a request runs."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal
from uuid import UUID

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.physics.em_limits import MAX_PARTICLES


def mount_strain(router, particle, shell_type, run_solver):
    class Frame(BaseModel):
        model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
        frame_index: int = Field(ge=0)
        particles: list[particle] = Field(min_length=1, max_length=MAX_PARTICLES)
        gauge_vector_nm: tuple[float, float, float]

    class Sweep(BaseModel):
        model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
        frames: list[Frame] = Field(min_length=1)
        shell: shell_type
        reference_nm: float | None = Field(default=None, gt=0)
        bin_pct: float = Field(gt=0)
        orientation: Literal['longitudinal','transverse','average','compare']
        start_nm: float = Field(ge=187.9, le=1937)
        stop_nm: float = Field(ge=187.9, le=1937)
        step_nm: float = Field(ge=.1)
        ratio_nm: tuple[float,float]

        @model_validator(mode='after')
        def check(self):
            if self.stop_nm<=self.start_nm or not all(self.start_nm<=w<=self.stop_nm for w in self.ratio_nm):
                raise ValueError('Both ratio wavelengths must lie within the increasing sweep range.')
            if self.ratio_nm[0] == self.ratio_nm[1]:
                raise ValueError('Select two distinct ratio wavelengths.')
            ids = [(p.id,p.diameter_nm) for p in self.frames[0].particles]
            last = -1
            for frame in self.frames:
                if frame.frame_index<=last or [(p.id,p.diameter_nm) for p in frame.particles]!=ids:
                    raise ValueError('Use increasing source frames with consistent particles.')
                last = frame.frame_index
            return self

    active = {}

    @router.get('/strain/{token}')
    def progress(token: UUID):
        path = active.get(token)
        try:
            return json.loads(path.read_text()) if path else {}
        except FileNotFoundError:
            return {}

    @router.post('/strain/{token}')
    async def compute(token: UUID, payload:Sweep, request:Request):
        if token in active:
            raise HTTPException(409, 'Strain sweep already running.')
        with TemporaryDirectory(prefix='nadoc-em-strain-') as directory:
            path = Path(directory)/'progress.json'
            active[token] = path
            try:
                return await run_solver(dict(analysis='strain', progress_path=str(path), **payload.model_dump()), request)
            finally:
                active.pop(token, None)
