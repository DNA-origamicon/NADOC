"""Read-only trajectory spectroscopy. Average cross sections, never coordinates."""
from collections import defaultdict
import numpy as np

from backend.physics.em_spectrum import fit_peak, spectrum

QUANTITIES = ('extinction_nm2', 'absorption_nm2', 'scattering_nm2')


def directions(vector, centers, orientation):
    """Right-handed rows E, k×E, k. Roll fixed by the most off-axis core."""
    axis = np.asarray(vector, dtype=float)
    length = np.linalg.norm(axis)
    if not np.isfinite(length) or length <= 0:
        raise ValueError('Gauge endpoints must have a finite, positive separation.')
    axis = axis / length
    delta = centers - centers.mean(axis=0)
    off = delta - np.outer(delta @ axis, axis)
    transverse = off[np.argmax(np.linalg.norm(off, axis=1))]
    if np.linalg.norm(transverse) < 1e-8:
        transverse = np.cross(np.eye(3)[np.argmin(abs(axis))], axis)
    transverse = transverse / np.linalg.norm(transverse)
    axes = [axis, transverse, np.cross(axis, transverse)]
    if orientation == 'average':
        # Octahedral quadrature with both transverse polarizations per direction.
        for i, k in enumerate(axes):
            for j, e in enumerate(axes):
                if i != j:
                    for sign in (-1, 1):
                        yield np.array([e, np.cross(sign*k, e), sign*k])
    else:
        e = axes[0 if orientation == 'longitudinal' else 1]
        yield np.array([e, np.cross(axes[2], e), axes[2]])


def linewidth(waves, extinction):
    """Width of the connected half-maximum interval, if both crossings exist."""
    i = int(np.argmax(extinction))
    half = extinction[i]/2
    def cross(step):
        j = i
        while 0 <= j+step < len(waves):
            if extinction[j+step] <= half:
                return waves[j] + (waves[j+step]-waves[j]) * (extinction[j]-half)/(extinction[j]-extinction[j+step])
            j += step
        return None
    left, right = cross(-1), cross(1)
    return float(right-left) if left is not None and right is not None else None


def describe(waves, values, ratio_nm):
    extinction = values[:, 0]
    fit = fit_peak([dict(wavelength_nm=w, extinction_nm2=e) for w, e in zip(waves, extinction)])
    a, b = np.interp(ratio_nm, waves, extinction)
    return dict(peak_nm=fit['center_nm'] if fit else None, fwhm_nm=linewidth(waves, extinction),
                ratio=float(a/b) if b > 0 else None)


def summarize(rows, waves, width, ratio_nm):
    """Nearest percentage-point bin, tied boundaries go to the upper bin."""
    groups = defaultdict(list)
    for row in rows:
        groups[int(np.floor(row['strain_pct']/width+.5))].append(row)
    bins = []
    for index, members in sorted(groups.items()):
        values = np.array([m['values'] for m in members])
        mean = values.mean(axis=0)
        peaks = [m['peak_nm'] for m in members if m['peak_nm'] is not None]
        bins.append(dict(center_pct=index*width, strain_pct=float(np.mean([m['strain_pct'] for m in members])),
                         count=len(members), mean=mean.tolist(),
                         sd=values.std(axis=0, ddof=1).tolist() if len(members)>1 else None,
                         resolved=len(peaks), peak_sd_nm=float(np.std(peaks, ddof=1)) if len(peaks)>1 else None,
                         **describe(waves, mean, ratio_nm)))
    reference_index = int(np.floor(rows[0]['strain_pct']/width+.5))
    reference = bins[sorted(groups).index(reference_index)]
    for b in bins:
        b['shift_nm'] = (b['peak_nm'] - reference['peak_nm']
                         if None not in (b['peak_nm'], reference['peak_nm']) else None)
    valid = [b for b in bins if b['peak_nm'] is not None]
    slope = None
    if len(valid) >= 2:
        x = np.array([b['strain_pct'] for b in valid])
        y = np.array([b['peak_nm'] for b in valid])
        slope = float(np.polyfit(x, y, 1)[0])
    return dict(bins=bins, reference_pct=reference['center_pct'], slope_nm_per_pct=slope,
                ensemble_mean=np.mean([r['values'] for r in rows], axis=0).tolist())


def strain_sweep(payload, progress=lambda *args: None):
    frames = payload['frames']
    ref = payload.get('reference_nm') or float(np.linalg.norm(frames[0]['gauge_vector_nm']))
    if not np.isfinite(ref) or ref <= 0:
        raise ValueError('Invalid reference length.')
    modes = ['longitudinal','transverse','average'] if payload['orientation']=='compare' else [payload['orientation']]
    results = {}
    total = len(frames)*sum(12 if mode=='average' else 1 for mode in modes)
    done = 0
    for mode in modes:
        rows = []
        for frame in frames:
            idx = frame['frame_index']
            positions = np.array([p['center_nm'] for p in frame['particles']])
            vector = frame['gauge_vector_nm']
            length = float(np.linalg.norm(vector))
            settings = {k:payload[k] for k in ('shell','start_nm','stop_nm','step_nm')}
            settings.update(particles=frame['particles'], polarization='parallel')
            values = []
            try:
                for basis in directions(vector, positions, mode):
                    progress(done, total, idx, mode)
                    result = spectrum(settings, basis_override=basis)
                    values.append([[sample[k] for k in QUANTITIES] for sample in result['samples']])
                    done += 1
            except ValueError as exc:
                raise ValueError(f'Frame {idx+1}, {mode}: {exc}') from exc
            waves = [sample['wavelength_nm'] for sample in result['samples']]
            avg = np.mean(values, axis=0)
            gaps = [float(np.linalg.norm(positions[j]-positions[i]) -
                          (p['diameter_nm']+q['diameter_nm'])/2)
                    for i,p in enumerate(frame['particles']) for j,q in enumerate(frame['particles']) if j>i]
            rows.append(dict(frame_index=idx, length_nm=length, strain_pct=100*(length-ref)/ref,
                             gap_nm=min(gaps) if gaps else None, pair_gaps_nm=gaps, values=avg.tolist(),
                             **describe(waves, avg, payload['ratio_nm'])))
        results[mode] = dict(frames=rows, **summarize(rows, waves, payload['bin_pct'], payload['ratio_nm']))
    return dict(modes=results, reference_nm=ref, wavelengths_nm=waves, quantities=QUANTITIES,
                solver=result['solver'], gap_warning=any(r['gap_nm'] is not None and r['gap_nm']<2 for r in rows))
