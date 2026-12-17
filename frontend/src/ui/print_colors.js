import { colormapHex } from './colormaps.js'

/** Compile only the categories present in the active print scene. */
const names = {
  scaffold: 'Scaffold', staple: 'Staples', ss_scaffold: 'Unpaired scaffold',
  ss_staple: 'Unpaired staples', overhang: 'Overhangs', extension: 'Extensions',
  loop: 'Insertion loops', insert: 'Extra crossover bases', linker: 'Chemical linkers',
  gold: 'Gold nanoparticles', dot: 'Quantum dots', protein: 'Proteins',
  coating: 'Streptavidin coating', set_a: 'Staples A', set_b: 'Staples B', set_c: 'Staples C',
}
const colors = {
  dna: '#29b6f6', scaffold: '#29b6f6', staple: '#ff6b6b', ss: '#646bff', duplex: '#e0e5ea',
  overhang: '#4378dd', insert: '#b965de', linker: '#ef5858', gold: '#f2b632', dot: '#ab69e1',
  particle: '#f2b632', cargo: '#f2b632', protein: '#4bbb82', coating: '#49bbaf',
  set_a: '#ff6b6b', set_b: '#6bcb77', set_c: '#ffd93d',
}
const spare = ['#e7649f', '#5298de', '#92c15a', '#fa995a', '#52c0c8', '#9671e0', '#d4c2a0', '#b4bbca']
const cargo = ['gold', 'dot', 'protein', 'coating']
const schemes = {
  structural: ['Structural', 'Map adjacent staples to different filaments where possible.'],
  functional: ['Functional', 'Distinguish duplex DNA, single strands, nanoparticles and proteins.'],
  material: ['Material', 'Separate DNA, gold, quantum dots and proteins.'],
  conjugation: ['Conjugation', 'Highlight handles and chemical linkers between DNA and cargo.'],
  architecture: ['DNA architecture', 'Distinguish scaffold, staples, overhangs and inserted bases.'],
  custom: ['Custom', 'Assign each category to a filament. Shared slots use the same color.'],
}

export function suggestedScheme(info) {
  return info.categories.some(k => cargo.includes(k)) ? 'functional' : 'structural'
}

// Start with the broadest useful split. Refine a group only if another
// filament is available. Absent categories never consume a slot.
function grouping(k, scheme, level) {
  const particle = k === 'gold' || k === 'dot'
  const protein = k === 'coating' || k === 'protein'
  const ss = !['scaffold', 'staple'].includes(k)
  const scaffold = k === 'scaffold' || k === 'ss_scaffold'
  if (scheme === 'structural') return cargo.includes(k) || k === 'linker' ? 'scaffold' : k
  if (scheme === 'architecture') {
    if (cargo.includes(k) || k === 'linker') return 'scaffold'
    if (level >= 4 && k === 'insert') return 'insert'
    if (level >= 3 && ss && !k.startsWith('ss_')) return 'overhang'
    return scaffold ? 'scaffold' : 'staple'
  }
  if (scheme === 'conjugation') {
    if (cargo.includes(k)) return 'cargo'
    if (k === 'linker' && level >= 4) return 'linker'
    return ss && level >= 3 ? 'overhang' : 'duplex'
  }
  if (particle || protein) {
    if (level < 3) return 'cargo'
    if (particle) return level >= (scheme === 'material' ? 4 : 7) ? k : 'particle'
    return 'protein'
  }
  if (scheme === 'material') return 'dna'
  if (level >= 5 && k === 'linker') return 'linker'
  if (level >= 4 && ss) return 'ss'
  if (level >= 6 && !ss) return k
  return 'duplex'
}

export function makeColorPlan(info, scheme, count) {
  const sets = scheme === 'structural'
    ? Math.min(3, info.staples, Math.max(1, count - Number(info.scaffold))) : 0
  const keys = sets ? [
    ...(info.scaffold ? ['scaffold'] : []),
    ...['set_a', 'set_b', 'set_c'].slice(0, sets),
    ...info.categories.filter(k => cargo.includes(k) || k === 'linker'),
  ] : info.categories
  let groups = keys.map(() => 'dna')
  if (scheme === 'custom') {
    groups = keys.map((k, i) => keys[Math.min(i, count - 1)])
  } else {
    for (let level = 2; level <= 7; level++) {
      const candidate = keys.map(k => grouping(k, scheme, level))
      if (new Set(candidate).size <= count) groups = candidate
    }
  }
  if (scheme === 'structural' && !info.scaffold && sets) {
    groups = keys.map(k => k.startsWith('set_') ? k : 'set_a')
  }
  const unique = [...new Set(groups)]
  const slots = Object.fromEntries(keys.map((k, i) => [k, unique.indexOf(groups[i])]))
  const palette = []
  for (let i = 0; i < count; i++) {
    const preferred = colors[unique[i]]
    palette.push(preferred && !palette.includes(preferred) ? preferred
      : [...spare, ...Object.values(colors)].find(c => !palette.includes(c)))
  }
  return { slots, palette, staple_sets: sets }
}

function simulationBands(map, count) {
  const slots = {}, palette = [], labels = { unmapped: 'Without map data' }
  const edge = i => Number((map.lo + i * (map.hi - map.lo) / count).toPrecision(4))
  for (let i = 0; i < count; i++) {
    const key = 'band_' + (i + 1)
    slots[key] = i
    labels[key] = edge(i) + ' – ' + edge(i + 1) + ' ' + (map.unit || '')
    const t = map.hi === map.lo ? 0 : count === 1 ? 0.5 : i / (count - 1)
    palette.push('#' + colormapHex(map.colormap, t).toString(16).padStart(6, '0'))
  }
  slots.unmapped = 0
  return { plan: { slots, palette }, labels }
}

export function mountPrintColors(host, info, map = null) {
  if (!info?.categories?.length) throw new Error('No visible printable geometry.')
  host.innerHTML = `
    <div class="print-presets">
      <label>Color scheme<select class="input" name="scheme"></select></label>
      <label>Available filaments<select class="input" name="filaments"></select></label>
    </div>
    <p data-description></p>
    <div class="print-assignments"></div>
    <p data-summary aria-live="polite"></p>
    <label class="print-choice"><input type="checkbox" name="simplify"> Simplify small color regions</label>
    <label class="print-width">Merge regions below (mm³)
      <input type="number" class="input" name="island" value="0.5" min="0.001" step="any" disabled required>
    </label>
    <p>Small regions take the color of the neighbor sharing the most surface area. Separate pieces keep their colors.</p>`
  const { scheme, filaments, simplify, island } = host.closest('form').elements
  for (const [key, [label]] of Object.entries(schemes)) scheme.add(new Option(label, key))
  if (map) scheme.add(new Option((map.title || 'Simulation') + ' map', 'map'), 0)
  scheme.value = map ? 'map' : suggestedScheme(info)
  const maximum = Math.max(6, info.categories.length, Math.min(info.staples, 3) + Number(info.scaffold)
    + info.categories.filter(k => cargo.includes(k) || k === 'linker').length)
  for (let n = 1; n <= maximum; n++) filaments.add(new Option(n, n))
  filaments.value = '4'
  let plan
  function refresh() {
    const count = new Set(Object.values(plan.slots)).size
    host.querySelector('[data-summary]').textContent = count + ' of ' + plan.palette.length + ' filaments assigned'
    for (const input of host.querySelectorAll('[type=color]')) {
      const slot = plan.slots[input.dataset.key]
      input.value = plan.palette[slot]
      input.title = 'Edit filament ' + (slot + 1) + ' color for all assigned categories'
    }
  }
  function reset() {
    const count = Number(filaments.value)
    const bands = scheme.value === 'map' ? simulationBands(map, count) : null
    plan = bands?.plan ?? makeColorPlan(info, scheme.value, count)
    const labels = bands?.labels ?? names
    host.querySelector('[data-description]').textContent = bands
      ? 'Equal bands use the displayed scale. Values outside the range use the nearest end color.'
      : schemes[scheme.value][1]
    const rows = host.querySelector('.print-assignments')
    rows.replaceChildren()
    for (const [key, slot] of Object.entries(plan.slots)) {
      const row = document.createElement('div')
      const label = document.createElement('span')
      label.textContent = labels[key]
      const select = document.createElement('select')
      select.className = 'input'
      select.setAttribute('aria-label', labels[key] + ' filament')
      plan.palette.forEach((_, i) => select.add(new Option('Filament ' + (i + 1), i)))
      select.value = String(slot)
      select.onchange = () => { plan.slots[key] = Number(select.value); refresh() }
      const paint = document.createElement('input')
      paint.type = 'color'
      paint.dataset.key = key
      paint.setAttribute('aria-label', labels[key] + ' color')
      paint.oninput = () => { plan.palette[plan.slots[key]] = paint.value; refresh() }
      row.append(label, select, paint)
      rows.append(row)
    }
    refresh()
  }
  scheme.onchange = filaments.onchange = reset
  simplify.onchange = () => { island.disabled = !simplify.checked }
  reset()
  return () => ({ ...plan, island_mm3: simplify.checked ? island.valueAsNumber : 0 })
}
