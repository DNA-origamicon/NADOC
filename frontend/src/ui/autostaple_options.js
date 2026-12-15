import './autostaple_options.css'
import './cluster_folding_panel.css'
import { createModal } from './primitives/modal.js'
import { createButton } from './primitives/button.js'
import { el } from './primitives/dom.js'
import { foldingPlan, foldingPlanText } from './cluster_folding_order.js'

const field = (label, input) => el('label', { className: 'autostaple-field', children: [el('span', { text: label }), input] })
const select = (label, choices) => el('select', { className: 'select', attrs: { 'aria-label': label }, children:
  choices.map(([value, text]) => el('option', { attrs: { value }, text })) })

export function chooseAutostapleMethod() {
  return new Promise(resolve => {
    let choice = null
    const input = select('Method', [['standard', 'Standard'], ['experimental', 'Thermodynamic']])
    const help = el('p', { className: 'tool-help' })
    const describe = () => {
      help.textContent = input.value === 'standard'
        ? 'Balance staple lengths toward 21–60 nt while preserving fitted bridges.'
        : 'Refine nick positions using scaffold sequence. Unknown stretches use length-based routing.'
    }
    input.addEventListener('change', describe)
    describe()
    const modal = createModal({ title: 'Autostaple method', body: el('div', { children: [field('Method', input), help] }), actions: [
      createButton({ label: 'Cancel', onClick: () => modal.close() }),
      createButton({ label: 'OK', variant: 'primary', onClick: () => { choice = input.value; modal.close() } }),
    ], onClose: () => resolve(choice) })
    modal.root.classList.add('autostaple-options')
    modal.root.setAttribute('aria-label', 'Autostaple method')
    modal.open()
  })
}

export function chooseExperimentalAutostaple({ design, regional }) {
  return new Promise(resolve => {
    let choice = null
    const hc = design.lattice_type === 'HONEYCOMB'
    const shaped = design.helices?.some(h => h.phase_miter) || design.feature_log?.some(entry =>
      !entry.suppressed && ['corner', 'cluster-join'].includes(entry.op_kind))
    const balanced = !hc || shaped
    const period = hc ? 21 : 32
    const repeatLabel = hc ? 'HC crossover repeat' : 'Square crossover repeat'
    const repeat = select(repeatLabel, [
      [String(period), `${period} bp · every repeat`],
      [String(2 * period), `${2 * period} bp · alternate repeats`],
    ])
    repeat.value = String(balanced ? period : 2 * period)
    const pattern = select('Pattern', [['0', 'A'], ['1', 'B']])
    const minimum = el('input', { className: 'input', attrs: { type: 'number', required: true, min: 7, max: 200, step: 1, value: 21, 'aria-label': 'Minimum staple length' } })
    const maximum = el('input', { className: 'input', attrs: { type: 'number', required: true, min: 21, max: 300, step: 1, value: 56, 'aria-label': 'Staple merge limit' } })
    const cap = el('input', { className: 'input', attrs: { type: 'number', required: true, min: 21, max: 300, step: 1, value: 60, 'aria-label': 'Maximum staple length' } })
    const error = el('p', { attrs: { role: 'alert' } })
    const preserve = el('input', { className: 'checkbox', attrs: { type: 'checkbox', checked: true, 'aria-label': 'Preserve overhang-compatible nicks' } })
    const folding = select('Folding-order routing', [['default', 'Default routing'], ['ordered', 'Use cluster folding order']])
    const gap = el('input', { className: 'input', attrs: { type: 'number', required: true, min: 0.1, max: 20, step: 0.1, value: 2, 'aria-label': 'Temperature gap' } })
    const apply = createButton({ label: 'Apply', variant: 'primary', onClick: () => {
      if (folding.value === 'ordered' && !gap.checkValidity()) { error.textContent = 'Enter a temperature gap from 0.1 to 20 °C.'; return }
      if (!cap.checkValidity()) { error.textContent = 'Enter a whole maximum length between 21 and 300 nt.'; return }
      if (!minimum.checkValidity() || !maximum.checkValidity() || Number(minimum.value) > Number(maximum.value)) {
        error.textContent = 'Enter whole nucleotide counts; minimum must be between 7 and the merge limit (21–300 nt).'
        return
      }
      choice = { crossover_repeat_bp: Number(repeat.value), pattern: Number(pattern.value),
        preserve_overhang_nicks: preserve.checked, min_length: Number(minimum.value), max_merged_length: Number(maximum.value), max_staple_length: Number(cap.value) }
      if (folding.value === 'ordered') Object.assign(choice, { folding_order: true, temperature_gap_c: Number(gap.value) })
      modal.close()
    } })
    const canOrder = !regional && foldingPlan(design).stages.length >= 2
    const updateFolding = () => {
      gap.disabled = folding.value !== 'ordered'
      apply.disabled = !['SQUARE', 'HONEYCOMB'].includes(design.lattice_type) || (folding.value === 'ordered' && !canOrder)
      pattern.disabled = Number(repeat.value) === period && folding.value !== 'ordered'
    }
    folding.addEventListener('change', updateFolding)
    updateFolding()
    repeat.addEventListener('change', updateFolding)
    const body = el('div', { children: [
      el('p', { text: regional ? 'Scope: selected region, expanded to every touching staple.' : 'Scope: entire structure.' }),
      field(repeatLabel, repeat), field('Pattern', pattern),
      el('p', { className: 'tool-help', text: `Every repeat keeps the usual crossover density. Alternate repeats use ${2 * period} bp spacing, with pattern A or B selecting the retained pairs.` }),
      field('Minimum staple length (nt)', minimum), field('Staple merge limit (nt)', maximum),
      field('Maximum staple length (nt)', cap),
      el('label', { className: 'autostaple-toggle', children: [preserve, el('span', { text: 'Preserve overhang-compatible nicks' })] }),
      el('p', { className: 'tool-help', text: `Move nearby nicks up to ${hc ? 3 : 4} bp so both ends face the same vacant exterior cell. No overhangs are added.` }),
      el('p', { className: 'tool-help', text: 'Nicks favor higher folding probabilities at 50 °C. Unknown sequences use length-based routing. Fitted bridges stay intact.' }),
      el('p', { className: 'tool-help', text: 'The maximum includes loops, skips, extensions and junction inserts. A protected staple above this limit prevents routing.' }),
      field('Folding-order routing', folding),
      el('p', { className: 'folding-plan', text: foldingPlanText(design) }),
      el('p', { className: 'tool-help', text: `Ordering requires the entire part and two or more assigned stages. The first uses ${2 * period} bp spacing and later stages use ${period} bp. Other sites follow the selection above. All stages must meet the requested median Tfold gap.` }),
      field('Temperature gap (°C)', gap),
      el('p', { className: 'tool-help', text: 'Estimates use 10 mM free Mg²⁺ and 200 nM staple. Median separation does not guarantee cooperative folding order; temperature ranges can overlap.' }),
      error,
    ] })
    const modal = createModal({ title: 'Thermodynamic autostaple', body, actions: [
      createButton({ label: 'Cancel', onClick: () => modal.close() }), apply,
    ], onClose: () => resolve(choice) })
    modal.root.classList.add('autostaple-options')
    modal.root.setAttribute('aria-label', 'Thermodynamic autostaple')
    modal.open()
  })
}

export function showExperimentalAutostapleReport(report) {
  const nicks = report.nick_report
  const thermal = nicks?.thermodynamics
  const alignment = nicks?.overhang_alignment
  const short = Object.entries(report.staple_lengths ?? {}).reduce(
    (sum, [length, count]) => sum + (Number(length) < report.min_length ? count : 0), 0)
  const distribution = (title, values) => el('div', { children: [el('h3', { text: title }),
    el('p', { text: Object.entries(values ?? {}).map(([nt, count]) => `${nt} nt: ${count}`).join(' · ') || 'No staples' })] })
  const modal = createModal({ title: 'Thermodynamic autostaple results', body: el('div', { children: [
    el('p', { text: `${report.crossover_repeat_bp} bp repeat · ${[21, 32].includes(report.crossover_repeat_bp) && !report.folding_result ? 'every repeat' : 'pattern ' + (report.pattern === 0 ? 'A' : 'B')}` }),
    nicks ? el('p', { text: `Balanced paths received ${nicks.placed_nicks} nicks. ${nicks.tight_nicks} of those cuts have less than 7 bp of clearance.` }) : null,
    alignment ? el('p', { text: `Overhang-compatible nicks on balanced paths · ${alignment.aligned_nicks} aligned · ${alignment.moved_nicks} moved up to ${alignment.radius_bp} bp` }) : null,
    nicks ? el('p', { text: short
      ? `${short} ${short === 1 ? 'staple is' : 'staples are'} below the preferred ${report.min_length} nt minimum. Crossovers and bridges can limit where nicks can move.`
      : `All routed staples meet the ${report.min_length} nt minimum.` }) : null,
    thermal ? el('p', { text: `Nick optimization at ${thermal.temperature_c} °C scored ${thermal.scored_staples} staples. ${thermal.fallback_staples} used length-based routing because sequence or pairing information was unavailable.` }) : null,
    thermal?.paired_nt ? el('p', { className: 'tool-help', text: `Log probability per paired base on scored stretches went from ${(-thermal.initial_cost / thermal.paired_nt).toPrecision(4)} to ${(-(thermal.final_cost + (alignment?.cost_change ?? 0)) / thermal.paired_nt).toPrecision(4)}. Higher is better. Fixed staples are excluded.` }) : null,
    report.folding_result ? foldingResult(report.folding_result) : null,
    distribution('Staple lengths', report.staple_lengths), distribution('Binding-domain spans', report.domain_lengths),
    el('p', { className: 'tool-help', text: 'Domain spans are lattice bp spans; insertions, deletions and unpaired domains can change hybridized lengths. Results cover the routed scope, including protected staples.' }),
  ] }), actions: [createButton({ label: 'Close', onClick: () => modal.close() })] })
  modal.root.classList.add('autostaple-options')
  modal.root.setAttribute('aria-label', 'Thermodynamic autostaple results')
  modal.open()
}

function foldingResult(result) {
  return el('section', { children: [
    el('h3', { text: `Folding order — achieved median gap ≥ ${result.gap_c} °C` }),
    ...result.clusters.map(c => el('p', { text: `Stage ${c.stage} · ${c.name}: median ${c.median_c.toFixed(1)} °C (${c.min_c.toFixed(1)}–${c.max_c.toFixed(1)} °C; ${c.count} staples)` })),
    ...result.stages.map(s => el('p', { text: `Stage ${s.stage}: ${s.crossover_repeat_bp} bp repeats; ${s.length_cap_nt == null ? 'baseline lengths' : `${s.length_cap_nt} nt cap`}; ${s.added_nicks} added nicks` })),
    el('p', { text: `${result.default_routed_staples} staples outside the temperature objective (Undefined or crossing cluster boundaries).` }),
    el('p', { className: 'tool-help', text: 'Estimated independent-staple Tfold at 10 mM Mg²⁺ / 200 nM staple. Temperature distributions may overlap. Cooperative folding order requires experimental validation.' }),
  ] })
}
