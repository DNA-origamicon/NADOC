import { it, expect } from 'vitest'
import { captureContextPartView, freshContextPartView } from './context_part_view.js'
it('isolates part display data without clearing assembly state', () => {
  const state = { currentDesign: { id: 'prior' }, currentGeometry: [{}], assemblyActive: true, currentAssembly: { id: 'assembly' }, strandColors: { old: 'red' } }
  const saved = captureContextPartView(state)
  const editing = { ...state, ...freshContextPartView() }
  expect(editing.strandColors).toEqual({})
  expect(editing.currentAssembly).toBe(state.currentAssembly)
  expect(saved.currentDesign).toBe(state.currentDesign)
  expect(saved.strandColors).toEqual({ old: 'red' })
  expect(saved).not.toHaveProperty('currentAssembly')
  expect(freshContextPartView().unligatedCrossoverIds).not.toBe(freshContextPartView().unligatedCrossoverIds)
})
