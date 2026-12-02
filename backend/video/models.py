"""Immutable video inputs and conservative, explicitly provisional cost estimates."""
import hashlib
import json
import math
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Camera(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    position: tuple[float, float, float]
    target: tuple[float, float, float]
    up: tuple[float, float, float]
    fov: float = Field(gt=0, lt=180)


class VideoSpec(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    document: dict
    animation: dict
    appearance: dict
    em: dict | None = None
    overlay: dict = Field(default_factory=dict)
    initial_camera: Camera | None = None
    representation: Literal['full', 'beads', 'cylinders', 'vdw', 'ballstick', 'stick', 'surface', 'surface-detail', 'hull-prism'] = 'full'
    coloring_mode: str = 'strand'
    width: int = Field(default=1920, ge=64, le=7680)
    height: int = Field(default=1080, ge=64, le=4320)
    fps: int = Field(default=30, ge=1, le=60)
    start_frame: int = Field(default=0, ge=0)
    frame_count: int = Field(ge=1, le=18000)
    format: Literal['mp4', 'webm'] = 'mp4'
    local_device: str | None = Field(default=None, max_length=512)
    # Local backend jobs read simulation dependencies from this machine through an
    # isolated read-only snapshot; cloud jobs must remain fully portable.
    execution: Literal['cloud', 'local'] = 'cloud'
    # 'session': browser OptiX/raster frame session (raster and browser-only effects).
    # 'dedicated': headless graphics package rendered by the compiled native
    # renderer (Native OptiX; local backend jobs and RunPod pods alike).
    renderer: Literal['session', 'dedicated'] = 'session'
    # The exporting browser's EM analysis settings (display/native options); the
    # headless worker profile is seeded with them. Never document state.
    em_settings: dict | None = None
    # The exporting browser's EM colormap (legend bounds + palette), seeded into
    # the headless worker so trajectory EM renders with the user's colors.
    em_colors: dict | None = None

    @model_validator(mode='after')
    def supported(self):
        if self.width % 2 or self.height % 2:
            raise ValueError('Video dimensions must be even')
        if not self.animation.get('keyframes'):
            raise ValueError('Select an animation with keyframes')
        if self.document.get('instances'):
            raise ValueError('Assembly video export requires packaging referenced parts; this version cannot safely transfer them yet')
        if self.renderer == 'dedicated':
            if self.appearance.get('pathTracing') is False or self.appearance.get('pathTraceExportBackend') != 'optix':
                raise ValueError('The dedicated renderer requires GPU path tracing with Native OptiX')
        for kf in self.animation['keyframes']:
            if self.execution == 'cloud' and (kf.get('trajectory_job_id') or kf.get('feature_log_index') is not None):
                raise ValueError('Cloud export of trajectory or feature animation requires its portable dependencies; use local export for this animation')
            if self.em and any(kf.get(key) for key in ('joint_values', 'binding_states', 'configuration_id')):
                raise ValueError('EM for changing particle configurations needs per-frame optical evaluation; use local export for this animation')
        duration = sum(float(k.get('transition_duration_s', 0)) + float(k.get('hold_duration_s', 0)) for k in self.animation['keyframes'])
        if self.start_frame + self.frame_count > math.ceil(duration * self.fps):
            raise ValueError('Frame range exceeds animation duration')
        samples = self.appearance.get('pathTraceSamples', 16)
        if not isinstance(samples, (int, float)) or not math.isfinite(samples) or not 1 <= samples <= 4096:
            raise ValueError('Invalid tracing sample count')
        for name in ('em_settings', 'em_colors'):
            if getattr(self, name) is not None and len(json.dumps(getattr(self, name))) > 16384:
                raise ValueError('EM settings are too large')
        if self.em:
            from backend.api.routes_em_analysis import EMRequest
            EMRequest.model_validate(self.em)
        return self

    def fingerprint(self):
        return hashlib.sha256(json.dumps(self.model_dump(), sort_keys=True, separators=(',', ':')).encode()).hexdigest()

    def calibration_key(self):
        # Session-renderer keys stay byte-identical to records made before the
        # renderer field existed; the dedicated renderer is a different workload.
        data = self.model_dump(exclude={'start_frame', 'frame_count', 'format', 'local_device', 'execution',
                                        *(() if self.renderer == 'dedicated' else ('renderer',)),
                                        *(() if self.em_settings else ('em_settings',)),
                                        *(() if self.em_colors else ('em_colors',))})
        return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def estimate(spec, rate, gpu, measured=None):
    """One 4090 pilot is a reference, not a calibration across cards or scenes."""
    pixels = spec.width * spec.height
    seconds = 116.62 * pixels / (1920 * 1080) * float(spec.appearance.get('pathTraceSamples', 16)) / 16
    calibrated = measured is not None and measured > 0
    if calibrated:
        seconds = measured
    elif not spec.em:
        # No no-EM cloud baseline: do not invent a speedup.
        seconds = max(seconds, 1)
    reference = 'Measured reference from matching workload/GPU' if calibrated else 'Provisional 4090 / Smooth EM pilot reference; scene and GPU scaling uncalibrated'
    hours = (300 + seconds * spec.frame_count) / 3600
    storage = pixels * 4 * spec.frame_count + 2_000_000_000
    disk_rate = max(.05, (max(60, math.ceil(storage/1e9)+20))*.00025)
    return {'frame_seconds': seconds, 'hours': hours, 'cost': hours * (rate + disk_rate),
            'planning_cost': hours * (rate + disk_rate) * (1.5 if calibrated else 3),
            'calibrated': calibrated, 'basis': reference, 'gpu': gpu,
            'storage_bytes': storage, 'disk_allowance_per_hour': disk_rate}
