/** EM panel layout and contextual controls; no solver or document state. */
export const EM_PANEL_HTML = `<header><strong>EM analysis</strong><button data-close aria-label="Close EM analysis">×</button></header>
      <label class="em-spectra-toggle"><input type="checkbox" data-spectra>Show spectra</label>
      <button data-strain>Strain spectroscopy…</button>
      <div class="em-actions em-run"><button data-run title="Uses the current particle positions, including hidden gold.">Calculate 520 nm map</button></div>
      <div class="em-actions em-secondary"><button data-clear>Clear field</button><button data-cancel disabled>Cancel</button></div>
      <div data-progress-region><progress data-progress aria-label="EM calculation progress" max="1" value="0"></progress><p data-progress-label role="status" aria-live="polite">Ready to calculate.</p></div>
      <details data-details><summary>Details</summary><p data-status>Ready to calculate.</p></details>
      <button data-bare-retry hidden>Calculate without DNA coating</button>
      <section class="em-section"><h3>Optical field</h3>
      <label title="Plane wave in water (n = 1.333) on coupled, full-wave gold spheres. Range 187.9–1937 nm, supported by the bundled Johnson–Christy optical constants.">Wavelength (nm)<input data-wavelength type="number" min="187.9" max="1937" step="any" value="520"></label>
      <label>Solver<select data-solver><option value="multipole">Multipole Maxwell · optimized</option><option value="multipole_reference">Multipole Maxwell · reference</option></select></label>
      <label title="Optical coverage is independent of explicitly modeled conjugates. These shell settings apply to every particle.">DNA coating<select data-shell><option value="ssdna_wlc">ssDNA shell · length-based</option><option value="manual">Shell · specified thickness</option><option value="none">Bare spheres</option></select><span class="em-hint" data-shell-estimate></span></label>
      <label title="The length-based shell uses worm-like-chain RMS size with 0.59 nm per nucleotide as an effective radial-size proxy, not a calibrated optical thickness.">Conjugated oligo length (nt)<input data-oligo-length type="number" min="1" max="200" step="1" value="20"></label>
      <label title="Persistence length depends on salt and sequence; 2.5 nm is a poly-T pure-water literature value.">ssDNA persistence length (nm)<input data-persistence type="number" min="0.1" max="10" step="0.1" value="2.5"></label>
      <label title="Radial dielectric shell thickness around every gold particle. Overlapping shells are rejected.">Shell thickness (nm)<input data-thickness type="number" min="0" max="100" step="0.1" value="2.5"></label>
      <label title="Shell n = 1.7 is an adjustable literature starting point, not universal for hydrated DNA.">Shell refractive index<input data-shell-index type="number" min="1" max="2.5" step="0.01" value="1.7"></label>
      <label>Polarization<select data-polarization><option value="parallel">Along first particle pair</option><option value="perpendicular">Across first particle pair</option></select></label>
      </section>
      <section class="em-section"><h3>Sampling</h3>
      <label>Strategy<select data-sampling><option value="field_adaptive">Adaptive · field and hotspots</option><option value="adaptive">Adaptive · near surfaces</option><option value="uniform">Uniform grid</option></select></label>
      <label title="Maximum base sample spacing in every direction; adaptive refinement adds detail near each particle and gap. Work grows with assembly size. A 1% multipole probe check does not certify grid convergence; compare sampling resolutions before interpreting a peak.">Quality<select data-resolution><option value="25">Preview · ≤4 nm spacing</option><option value="33" selected>Standard · ≤2 nm spacing</option><option value="49">Fine · ≤1 nm spacing</option></select></label>
      </section>
      <section class="em-section"><h3>Display</h3>
      <label title="Mode: Smooth 3D glow interpolates between field samples into a continuous additive glow. Log color scale: |E_total|² / |E_incident|². Point density indicates sampling effort, not field strength; use color for intensity. Slice axes follow the particle pair; XY contains the pair and E.">Mode<select data-mode><option value="volume">3D field cloud</option><option value="smooth">Smooth 3D glow</option><option value="xy">XY slice</option><option value="xz">XZ slice</option><option value="yz">YZ slice</option></select></label>
      <label class="em-range"><span>Sampling dot size<output data-dot-size-value>3 px</output></span><input data-dot-size type="range" min="1" max="12" step="0.5" value="3"></label>
      <label title="Visible EM is included in Appearance image and video exports. Glow and surface illumination are illustrative, not emitted optical power. Illumination combines samples into at most eight lights per field; no additional shadows.">Lighting<select data-lighting><option value="off">Plain samples</option><option value="glow">Glowing samples</option><option value="illuminate">Glow + surface illumination</option></select></label>
      <label>Slice position<input data-slice type="range" min="0" max="1" step="0.02" value="0.5"></label>
      <label title="Adjust intensity color bounds and colormap in the viewport legend. Color bounds do not change the intensity cutoff.">Intensity cutoff<input data-minimum type="number" min="0" max="1000" step="0.5" value="3"></label>
      </section>
      <section class="em-section" data-em-reflections><h3>Native OptiX reflections</h3>
      <label title="How Native OptiX renders EM glow reflected in gold and other glossy surfaces. The voxel grid samples the field on a regular grid and prepares changing fields (trajectories) much faster. Tetrahedra render every adaptive sample cell exactly but are slower. The camera-view glow is identical either way.">Reflection volume<select data-reflection-volume><option value="voxel">Voxel grid · standard</option><option value="tetra">Tetrahedra · exact, slower</option></select></label>
      <label title="Voxels along the longest field axis. Higher follows the exact field more closely and uses more memory.">Voxel resolution<select data-reflection-voxel-dim><option value="128">128 · fast</option><option value="256">256 · standard</option><option value="384">384 · fine</option></select></label>
      </section>
      <div class="em-actions em-footer"><button data-download disabled title="Download the calculated field with its inputs (JSON).">Download field</button></div>`

const MODEL_SCOPE='Bulk Johnson–Christy gold in water. Optional full-coverage dielectric DNA shells include fields within the shell; origami bodies and substrates are excluded. Overlapping shells are rejected; compression and interpenetration require another dielectric geometry model. This is a static snapshot, not a trajectory average or fluorescence prediction. Diameters 5–100 nm; positive metal gaps only. Below 2 nm the classical model excludes nonlocal response, tunneling and charge transfer. Metal interiors are masked. A 1% multipole probe check does not certify grid convergence; compare resolutions before interpreting a peak.'

/** Fill long-form tooltips; layout and labels live in EM_PANEL_HTML. */
export function setSolverHint(panel, warnings) {
  const solver=panel.querySelector('[data-solver]')
  const hint=[...new Set(warnings.filter(Boolean)),MODEL_SCOPE].join('\n\n')
  solver.title=solver.closest('label').title=hint
  solver.setAttribute('aria-description',hint)
}

export function updateEMPanel(panel) {
  const model=panel.querySelector('[data-shell]').value, mode=panel.querySelector('[data-mode]').value
  for(const [key,visible] of Object.entries({'oligo-length':model==='ssdna_wlc',persistence:model==='ssdna_wlc',
    thickness:model==='manual','shell-index':model!=='none','dot-size':mode!=='smooth',slice:!['smooth','volume'].includes(mode),
    'reflection-voxel-dim':panel.querySelector('[data-reflection-volume]').value==='voxel'})){
    const input=panel.querySelector(`[data-${key}]`);input.disabled=!visible;input.closest('label').hidden=!visible
  }
  panel.querySelector('[data-shell-estimate]').hidden=model==='none'
  panel.querySelector('[data-run]').textContent=`Calculate ${panel.querySelector('[data-wavelength]').value} nm map`
}
