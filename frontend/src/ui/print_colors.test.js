import { describe, expect, it } from 'vitest'
import { makeColorPlan, suggestedScheme } from './print_colors.js'
import { choosePrintOptions } from './print_options.js'

const hybrid = {
  categories: ['scaffold', 'staple', 'overhang', 'insert', 'linker', 'gold', 'protein'],
  scaffold: true, staples: 16,
}
const tick = () => new Promise(resolve => setTimeout(resolve, 0))

describe('3MF color schemes', () => {
  it('selects functional for hybrids and structural for DNA alone', () => {
    expect(suggestedScheme(hybrid)).toBe('functional')
    expect(suggestedScheme({ categories: ['scaffold', 'insert'] })).toBe('structural')
  })

  it('splits the functional groups progressively with each extra filament', () => {
    const assignments = n => makeColorPlan(hybrid, 'functional', n).slots
    for (let n = 1; n <= 6; n++) expect(new Set(Object.values(assignments(n))).size).toBe(n)
    expect(assignments(2).gold).toBe(assignments(2).protein)
    expect(assignments(3).gold).not.toBe(assignments(3).protein)
    expect(assignments(4).insert).toBe(assignments(4).overhang)
    expect(assignments(5).linker).not.toBe(assignments(5).overhang)
    expect(assignments(6).scaffold).not.toBe(assignments(6).staple)
  })

  it('retains staple map coloring and handles a single slot', () => {
    const plan = makeColorPlan(hybrid, 'structural', 4)
    expect(plan.staple_sets).toBe(3)
    expect(plan.slots).toMatchObject({ scaffold: 0, set_a: 1, set_b: 2, set_c: 3 })
    expect(Object.values(makeColorPlan(hybrid, 'structural', 1).slots).every(v => v === 0)).toBe(true)
  })

  it('separates material, conjugation, and architecture features', () => {
    const info = { ...hybrid, categories: [...hybrid.categories, 'dot', 'coating'] }
    const material = makeColorPlan(info, 'material', 4).slots
    expect(material.gold).not.toBe(material.dot)
    expect(material.protein).toBe(material.coating)
    expect(material.scaffold).toBe(material.overhang)
    const conjugation = makeColorPlan(info, 'conjugation', 4).slots
    expect(conjugation.gold).toBe(conjugation.protein)
    expect(conjugation.overhang).not.toBe(conjugation.linker)
    const dna = makeColorPlan(info, 'architecture', 4).slots
    expect(new Set([dna.scaffold, dna.staple, dna.insert, dna.overhang]).size).toBe(4)
  })

  it('changes all swatches sharing a filament and submits manual assignments', async () => {
    const result = choosePrintOptions('3MF', async () => hybrid)
    await tick()
    const form = document.querySelector('#print-options form')
    const { scheme, filaments } = form.elements
    scheme.value = 'custom'
    scheme.dispatchEvent(new Event('change'))
    filaments.value = '3'
    filaments.dispatchEvent(new Event('change'))
    const assign = form.querySelector('[aria-label="Gold nanoparticles filament"]')
    assign.value = '0'
    assign.dispatchEvent(new Event('change'))
    const paint = form.querySelector('[data-key=gold]')
    paint.value = '#123456'
    paint.dispatchEvent(new Event('input'))
    expect(form.querySelector('[data-key=scaffold]').value).toBe('#123456')
    form.querySelector('[type=submit]').click()
    const { colorPlan } = await result
    expect(colorPlan.slots.gold).toBe(0)
    expect(colorPlan.palette).toHaveLength(3)
    expect(colorPlan.palette[0]).toBe('#123456')
  })
})

describe('displayed simulation printing', () => {
  const view = () => ({
    name: 'oxDNA', trajectory: { frame: 17 },
    positions: [{ helix_id: 'h', bp_index: 4, direction: 1, backbone_position: [1, 2, 3] }],
    coloring: { title: 'RMSF', unit: 'nm', lo: 0, hi: 2, colormap: 'viridis',
      values: [{ helix_id: 'h', bp_index: 4, direction: 1, value: 1.5 }] },
  })
  it('freezes playback on open and carries only the shape for STL', async () => {
    const frame = view()
    const result = choosePrintOptions('STL', null, frame)
    frame.positions[0].backbone_position[0] = 100
    expect(document.querySelector('#print-options option').textContent).toContain('frame 17')
    document.querySelector('#print-options [type=submit]').click()
    const { visualization } = await result
    expect(visualization.positions[0].backbone_position).toEqual([1, 2, 3])
    expect(visualization.coloring).toBeUndefined()
  })
  it('can switch back to a native design and clears the map', async () => {
    const result = choosePrintOptions('3MF', async () => hybrid, view())
    await tick()
    const form = document.querySelector('#print-options form')
    expect(form.elements.scheme.value).toBe('map')
    expect(form.textContent).toContain('1.5 – 2 nm')
    const source = form.querySelector('select')
    source.value = 'design'
    source.dispatchEvent(new Event('change'))
    expect(form.elements.scheme.value).toBe('functional')
    form.querySelector('[type=submit]').click()
    expect((await result).visualization).toBeUndefined()
  })
})
