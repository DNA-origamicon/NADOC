"""Measured frame timings, separated by renderer, workload and actual device."""
import hashlib
import json
import math
import re
from statistics import median
from pathlib import Path
from backend.video import store


def device_key(value):
    value = str(value or '').lower()
    match = re.search(r'(?:nvidia\s+)?(?:geforce\s+)?(rtx\s+(?:a\d+|\d+(?:\s+super|\s+ti)?))', value)
    return re.sub(r'\s+', ' ', match.group(1)) if match else value.strip()


def workload(spec, backend=None):
    data = spec.model_dump() if hasattr(spec, 'model_dump') else dict(spec)
    data = {k:v for k,v in data.items() if k not in ('start_frame','frame_count','format','local_device')}
    appearance = dict(data.get('appearance', {}))
    renderer = backend or ('optix' if appearance.get('pathTracing', True) else 'raster')
    for k in ('pathTraceExportBackend','pathTracePreviewBackend','pathTraceInteractive'):
        appearance.pop(k, None)
    data['appearance'] = appearance
    data['render_backend'] = renderer
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':')).encode()).hexdigest(), renderer


def record_job(directory, *, destination=None):
    jd = Path(directory)
    job = json.loads((jd/'job.json').read_text())
    if job.get('calibration_eligible') is False or job.get('status') != 'completed' or not job.get('frame_timings'):
        return
    spec = json.loads((jd/'input.json').read_text())
    target = job.get('timing_target', job.get('execution_target', 'runpod'))
    device = job.get('render_device') if target == 'local' else job.get('gpu')
    if not device or device == 'unknown':
        return
    key, renderer = workload(spec, job.get('render_backend'))
    samples = {str(int(i)+spec.get('start_frame',0)):float(t) for i,t in job['frame_timings'].items()
               if str(i).isdigit() and isinstance(t,(int,float)) and math.isfinite(t) and 0 < t < 86400}
    if not samples:
        return
    row = {'id':job['id'], 'workload':key,'renderer':renderer,'device':device_key(device),
           'device_label':device,'target':target,'samples':samples,'created_at':job['created_at'],
           'family':family(spec,renderer)}
    if job.get('pipeline_frame_seconds', 0) > 0:
        row['pipeline_frame_seconds'] = job['pipeline_frame_seconds']
    store.write((destination or store.root().parent)/'.video_calibration'/f"{job['id']}-{target}.json", row)
    return row


def references(spec, local_device=None):
    key, renderer = workload(spec)
    rows = []
    for path in (store.root().parent/'.video_calibration').glob('*.json'):
        try:
            row = json.loads(path.read_text())
            if row['workload'] == key and row['renderer'] == renderer:
                rows.append(row)
        except (OSError, ValueError, KeyError):
            continue
    rows.sort(key=lambda r:r['created_at'])
    latest = {row['device']:row for row in rows}
    local = latest.get(device_key(local_device)) if local_device else None
    return latest, local


def comparison(row, local):
    if not row or not local:
        return None
    common = set(row['samples']) & set(local['samples'])
    if len(common) < 2:
        return None
    return median(local['samples'][i] for i in common)/median(row['samples'][i] for i in common)


def family(spec, renderer):
    data=spec.model_dump() if hasattr(spec,'model_dump') else spec
    settings=data.get('appearance',{})
    return [renderer,bool(data.get('em')),settings.get('pathTraceDenoise',True),settings.get('pathTraceAdaptive',False)]


def hardware_reference(spec, local_device):
    """Paired same-workload measurements give a provisional hardware ratio elsewhere."""
    _,renderer=workload(spec)
    groups={}
    for path in (store.root().parent/'.video_calibration').glob('*.json'):
        try:
            row=json.loads(path.read_text())
            if row.get('family')==family(spec,renderer):
                group=groups.setdefault(row['workload'],{})
                previous=group.get(row['device'])
                if previous is None or row['created_at'] > previous['created_at']:
                    group[row['device']]=row
        except (OSError,ValueError,KeyError):
            continue
    ratios={}
    measured_at={}
    for group in groups.values():
        local=group.get(device_key(local_device))
        if not local:continue
        for device,row in group.items():
            ratio=comparison(row,local)
            paired_at=min(row['created_at'],local['created_at'])
            if ratio and paired_at >= measured_at.get(device,0):
                ratios[device]=ratio
                measured_at[device]=paired_at
    return ratios


def calibrated_estimate(spec, rate, gpu, local_device=None):
    from backend.video.models import estimate
    refs, local = references(spec, local_device)
    key=device_key(gpu)
    row = refs.get(key)
    frame_seconds = median(row['samples'].values()) if row else None
    relative=comparison(row,local)
    reference=hardware_reference(spec,local_device) if local_device else {}
    projected=False
    if frame_seconds is None and reference.get(key):
        # One matching cloud/local render anchors absolute time; paired benchmarks
        # project it to other tested cards. Never invent ratios for untested GPUs.
        for source, measured in refs.items():
            if reference.get(source):
                anchor=median(measured['samples'].values())
                frame_seconds=anchor*reference[source]/reference[key]
                projected=True
                break
    result = estimate(spec, rate, gpu, frame_seconds)
    if row and row.get('pipeline_frame_seconds', 0) > 0:
        result = estimate(spec, rate, gpu, max(frame_seconds, row['pipeline_frame_seconds']))
    result.update(timing_statistic='median' if row or projected else 'reference',relative_speed=relative or reference.get(key),local_device=local_device,
                  relative_projected=relative is None and key in reference,
                  projected=projected,measured_frames=len(row['samples']) if row else 0,
                  comparison_basis='Ratio of median frame times for matching workload and overlapping frames' if relative else
                    'Projected from paired benchmarks with the same renderer and EM/denoise/adaptive modes; scene-dependent')
    if row:
        result['basis'] = f"Median measured on {row['device_label']} ({len(row['samples'])} frames); other animation frames may differ"
    elif projected:
        result['calibrated']=False
        result['planning_cost']=result['cost']*3
        result['basis']='Projected from your measured render and paired GPU benchmarks; not measured on this workload/GPU'
    live = live_reference(spec, gpu)
    if live:
        result = {**result, **estimate(spec, rate, gpu, live['seconds'])}
        result.update(calibrated=False, projected=True, timing_statistic='elapsed throughput',
                      measured_frames=live['frames'], reference_job_id=live['id'],
                      planning_cost=result['cost']*1.5,
                      basis='Observed throughput of matching streaming export, including preparation waits; setup allowance included. Partial-run throughput may change over the remaining animation.')
    return result


def live_reference(spec, gpu):
    """Use matching streaming throughput, including eligible partial runs."""
    key, renderer = workload(spec)
    candidates = []
    for path in store.root().glob('*/job.json'):
        try:
            job = json.loads(path.read_text())
            progress = job.get('progress') or {}
            count = progress.get('completed_frames', 0)
            if (job.get('status') not in ('rendering','checkpointing','completed') or
                    not progress.get('streaming') or count < 20 or
                    job.get('timing_target') != 'runpod' or device_key(job.get('gpu')) != device_key(gpu)):
                continue
            source = json.loads((path.parent/'input.json').read_text())
            if workload(source) != (key, renderer):
                continue
            seconds = job.get('pipeline_frame_seconds') or (progress['updated_at']-job['created_at'])/count
            if math.isfinite(seconds) and seconds > 0:
                candidates.append({'id':job['id'], 'frames':count, 'seconds':seconds, 'created_at':job['created_at']})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return max(candidates, key=lambda row:row['created_at']) if candidates else None
