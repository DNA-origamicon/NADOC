// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import { chooseAutostapleMethod, chooseExperimentalAutostaple, showExperimentalAutostapleReport } from './autostaple_options.js'
import { runAutostapleCommand } from './region_autostaple.js'
const button = label => [...document.querySelectorAll('button')].find(n => n.textContent === label)
const input = label => document.querySelector(`[aria-label="${label}"]`)
it('shows cluster folding order and keeps default routing unchanged', async () => {
  const pending = chooseExperimentalAutostaple({ design: { lattice_type: 'HONEYCOMB', cluster_transforms: [
    { id: 'a', name: 'Cluster 1' }, { id: 'b', name: 'Cluster 2', folding_order: 1 },
    { id: 'c', name: 'Cluster 3', folding_order: 2 },
  ] } })
  expect(document.body.textContent).toContain('Stage 1: Cluster 2 → Stage 2: Cluster 3')
  expect(document.body.textContent).toContain('Undefined — default routing: Cluster 1')
  const routing = input('Folding-order routing')
  routing.value = 'ordered'; routing.dispatchEvent(new Event('change'))
  expect(button('Apply').disabled).toBe(false)
  routing.value = 'default'; routing.dispatchEvent(new Event('change'))
  expect(button('Apply').disabled).toBe(false)
  button('Apply').click()
  expect(await pending).not.toHaveProperty('folding_order')
})
it('submits folding order and validates the temperature gap', async () => {
  const pending = chooseExperimentalAutostaple({ design: { lattice_type: 'HONEYCOMB',
    cluster_transforms: [{ folding_order: 1 }, { folding_order: 2 }] } })
  input('Folding-order routing').value = 'ordered'
  input('Folding-order routing').dispatchEvent(new Event('change'))
  input('Temperature gap').value = '0'
  button('Apply').click()
  expect(document.querySelector('[role="alert"]').textContent).toContain('temperature gap')
  input('Temperature gap').value = '3.5'
  button('Apply').click()
  expect(await pending).toMatchObject({ folding_order: true, temperature_gap_c: 3.5 })
})
it('blocks ordering for regional requests and missing stages', async () => {
  for (const regional of [true, false]) {
    const pending = chooseExperimentalAutostaple({ regional, design: { lattice_type: 'HONEYCOMB' } })
    input('Folding-order routing').value = 'ordered'
    input('Folding-order routing').dispatchEvent(new Event('change'))
    expect(button('Apply').disabled).toBe(true)
    button('Cancel').click()
    expect(await pending).toBeNull()
  }
})
it('reports achieved cluster temperatures and actual nick choices', () => {
  showExperimentalAutostapleReport({ crossover_repeat_bp: 42, pattern: 0, folding_result: {
    gap_c: 2, default_routed_staples: 4,
    clusters: [{ stage: 1, name: 'Early', median_c: 64.1, min_c: 60, max_c: 68, count: 5 }],
    stages: [{ stage: 1, crossover_repeat_bp: 42, length_cap_nt: null, added_nicks: 0 }],
  } })
  expect(document.body.textContent).toContain('median 64.1 °C')
  expect(document.body.textContent).toContain('4 staples outside the temperature objective')
  expect(document.body.textContent).toContain('42 bp repeats')
  expect(document.body.textContent).toContain('baseline lengths')
})
afterEach(() => { button('Cancel')?.click(); button('Close')?.click(); document.body.innerHTML = '' })

it('defaults to Standard, offers Thermodynamic, and cancels without running', async () => {
  let pending = chooseAutostapleMethod()
  expect(input('Method').value).toBe('standard')
  expect(input('Method').options[1].textContent).toBe('Thermodynamic')
  expect(input('Maximum staple length')).toBeNull()
  input('Method').value = 'experimental'; button('OK').click()
  expect(await pending).toBe('experimental')
  pending = chooseAutostapleMethod(); button('Cancel').click()
  expect(await pending).toBeNull()
})
it('uses the assigned scaffold and reports sequence fallback without a fabricated score', async () => {
  const autostaple = vi.fn(async () => ({ full_autostaple: { experimental: {
    min_length: 21, crossover_repeat_bp: 32, staple_lengths: { 42: 4 },
    nick_report: { placed_nicks: 3, tight_nicks: 0, thermodynamics: {
      temperature_c: 50, paired_nt: 0, scored_staples: 0, fallback_staples: 4,
    } },
  } } }))
  await runAutostapleCommand({ design: { helices: [{}], strands: [{ strand_type: 'scaffold', sequence: 'NNN' }] },
    chooseMethod: async () => 'experimental', chooseExperimental: async () => ({}),
    autostaple, showProgress: vi.fn(), hideProgress: vi.fn(), toast: vi.fn() })
  expect(autostaple).toHaveBeenCalledWith({ scaffold_name: 'assigned', experimental: {} })
  const report = input('Thermodynamic autostaple results')
  expect(report.textContent).toContain('4 used length-based routing')
  expect(report.textContent).not.toContain('Log probability')
})
it('shows 42 bp options only in Experimental, validates and submits chosen values', async () => {
  const pending = chooseExperimentalAutostaple({ design: { lattice_type: 'HONEYCOMB' }, regional: true })
  expect(document.body.textContent).toContain('every touching staple')
  expect(input('HC crossover repeat').value).toBe('42')
  input('Minimum staple length').value = '80'; button('Apply').click()
  expect(document.querySelector('[role="alert"]').textContent).toContain('minimum')
  input('Staple merge limit').value = '84'; input('Pattern').value = '1'; button('Apply').click()
  expect(await pending).toEqual({ crossover_repeat_bp: 42, pattern: 1, preserve_overhang_nicks: true, min_length: 80, max_merged_length: 84, max_staple_length: 60 })
})
it('rejects empty inputs and disables unsupported lattices', async () => {
  let pending = chooseExperimentalAutostaple({ design: { lattice_type: 'HONEYCOMB' } })
  input('Minimum staple length').value = ''; button('Apply').click()
  expect(document.querySelector('[role="alert"]').textContent).toBeTruthy()
  button('Cancel').click(); expect(await pending).toBeNull()
  pending = chooseExperimentalAutostaple({ design: { lattice_type: 'UNKNOWN' } })
  expect(button('Apply').disabled).toBe(true)
  button('Cancel').click(); expect(await pending).toBeNull()
})
it.each([['SQUARE', 'Square', 32], ['HONEYCOMB', 'HC', 21]])('keeps full density on %s Joins by default', async (lattice_type, label, period) => {
  const pending = chooseExperimentalAutostaple({ design: { lattice_type, helices: [{ phase_miter: { paired: {} } }] } })
  expect(input('Preserve overhang-compatible nicks').checked).toBe(true)
  expect(document.body.textContent).toContain('up to ' + (period === 21 ? 3 : 4) + ' bp')
  const repeat = input(label + ' crossover repeat')
  expect(repeat.value).toBe(String(period))
  expect(input('Pattern').disabled).toBe(true)
  expect(button('Apply').disabled).toBe(false)
  repeat.value = String(2 * period)
  repeat.dispatchEvent(new Event('change'))
  expect(input('Pattern').disabled).toBe(false)
  button('Apply').click()
  expect(await pending).toMatchObject({ crossover_repeat_bp: 2 * period, max_staple_length: 60 })
})
it('passes experimental options and scope together, and displays realized results', async () => {
  const experimental = { crossover_repeat_bp: 42, pattern: 0, min_length: 21, max_merged_length: 84 }
  const report = { ...experimental, staple_lengths: { 42: 5 }, domain_lengths: { 28: 3 } }
  const deps = { design: { helices: [{}] }, region: [{ helix_id: 'h', lo_bp: 0, hi_bp: 10 }],
    chooseMethod: async () => 'experimental', choose: async () => 'region', chooseExperimental: async () => experimental,
    autostaple: vi.fn(async () => ({ full_autostaple: { experimental: report } })),
    showProgress: vi.fn(), hideProgress: vi.fn(), toast: vi.fn() }
  await runAutostapleCommand(deps)
  expect(deps.autostaple).toHaveBeenCalledWith({ scaffold_name: 'M13mp18', region: deps.region, experimental })
  expect(document.body.textContent).toContain('42 nt: 5')
  button('Close').click()
  deps.autostaple.mockClear(); deps.chooseExperimental = async () => null
  await runAutostapleCommand(deps)
  expect(deps.autostaple).not.toHaveBeenCalled()
  deps.chooseMethod = async () => null
  await runAutostapleCommand(deps)
  expect(deps.autostaple).not.toHaveBeenCalled()
})
it('reports empty scope distributions', () => {
  showExperimentalAutostapleReport({ crossover_repeat_bp: 42, pattern: 1 })
  expect(document.body.textContent).toContain('pattern B')
  expect(document.body.textContent).toContain('No staples')
})

it('distinguishes short staples from cuts near crossovers', () => {
  showExperimentalAutostapleReport({ crossover_repeat_bp: 21, min_length: 21,
    staple_lengths: { 6: 12, 21: 1, 33: 4 }, nick_report: { placed_nicks: 55, tight_nicks: 0 } })
  expect(document.body.textContent).toContain('0 of those cuts')
  expect(document.body.textContent).toContain('12 staples are below the preferred 21 nt minimum')
  expect(document.body.textContent).toContain('every repeat')
})
it('confirms when shorter terminal domains allow all staples to meet the minimum', () => {
  showExperimentalAutostapleReport({ crossover_repeat_bp: 32, min_length: 21,
    staple_lengths: { 25: 20, 60: 2 }, nick_report: { placed_nicks: 12, tight_nicks: 5 } })
  expect(document.body.textContent).toContain('All routed staples meet the 21 nt minimum')
  expect(document.body.textContent).toContain('5 of those cuts')
})

it('validates the hard maximum inside Experimental and sends the user value', async () => {
  const pending = chooseExperimentalAutostaple({ design: { lattice_type: 'HONEYCOMB' } })
  input('Maximum staple length').value = '20'; button('Apply').click()
  expect(document.querySelector('[role="alert"]').textContent).toContain('21 and 300')
  const preserve = input('Preserve overhang-compatible nicks')
  expect(preserve.checked).toBe(true)
  preserve.click()
  input('Maximum staple length').value = '80'; button('Apply').click()
  const settings = await pending
  const autostaple = vi.fn(async () => ({}))
  await runAutostapleCommand({ design: { helices: [{}] }, chooseMethod: async () => 'experimental',
    chooseExperimental: async () => settings, autostaple, showProgress: vi.fn(), hideProgress: vi.fn(), toast: vi.fn() })
  expect(autostaple).toHaveBeenCalledWith({ scaffold_name: 'M13mp18', max_staple_length: 80,
    experimental: { crossover_repeat_bp: 42, pattern: 0, preserve_overhang_nicks: false, min_length: 21, max_merged_length: 56 } })
})
it('keeps the Standard request unchanged and never opens Experimental settings', async () => {
  const pending = chooseAutostapleMethod()
  expect(input('Maximum staple length')).toBeNull()
  button('OK').click()
  const method = await pending
  const autostaple = vi.fn(async () => ({}))
  const chooseExperimental = vi.fn()
  await runAutostapleCommand({ design: { helices: [{}] }, chooseMethod: async () => method,
    chooseExperimental, autostaple, showProgress: vi.fn(), hideProgress: vi.fn(), toast: vi.fn() })
  expect(chooseExperimental).not.toHaveBeenCalled()
  expect(autostaple).toHaveBeenCalledWith({ scaffold_name: 'M13mp18' })
})

it('reports moved overhang pairs and includes their cost in the displayed score', () => {
  showExperimentalAutostapleReport({ crossover_repeat_bp: 32, min_length: 21,
    nick_report: { placed_nicks: 10, tight_nicks: 0,
      overhang_alignment: { aligned_nicks: 6, moved_nicks: 4, radius_bp: 4, cost_change: 2 },
      thermodynamics: { temperature_c: 50, paired_nt: 100, scored_staples: 3, fallback_staples: 0,
        initial_cost: 20, final_cost: 15 },
    } })
  const text = input('Thermodynamic autostaple results').textContent
  expect(text).toContain('6 aligned · 4 moved up to 4 bp')
  expect(text).toContain('from -0.2000 to -0.1700')
})
