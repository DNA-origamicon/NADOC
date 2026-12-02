import { afterEach, expect, it, vi } from 'vitest'
import { createMockStore } from '../test-helpers/mock_store.js'
import { initStapleGroupPersistence } from './staple_group_persistence.js'
afterEach(() => vi.useRealTimers())
it('coalesces rapid sidebar edits and cancels a pending save when history navigation starts', () => {
  vi.useFakeTimers()
  const store = createMockStore({ currentDesign: { id: 'part' }, strandGroups: [] })
  const api = { saveStapleGroups: vi.fn() }
  const close = initStapleGroupPersistence({ store, api })
  for (let i = 0; i < 20; i++) {
    store.setState({ strandGroups: [{ id: 'np', name: `Edit ${i}`, strandIds: ['s'] }] })
    vi.advanceTimersByTime(10)
  }
  expect(api.saveStapleGroups).not.toHaveBeenCalled()
  vi.advanceTimersByTime(100)
  expect(api.saveStapleGroups).toHaveBeenCalledExactlyOnceWith([
    { id: 'np', name: 'Edit 19', strandIds: ['s'] },
  ])
  store.setState({ strandGroups: [] })
  store.setState({ featureSeekPending: true })
  vi.runAllTimers()
  expect(api.saveStapleGroups).toHaveBeenCalledTimes(1)
  close()
})

it('does not write synchronized groups or a historical display back to the recipe', () => {
  vi.useFakeTimers()
  const source = { id: 'part' }, store = createMockStore({ currentDesign: source, strandGroups: [] })
  const api = { saveStapleGroups: vi.fn() }
  const close = initStapleGroupPersistence({ store, api })
  store.setState({ currentDesign: { id: 'part' }, strandGroups: [{ id: 'np', strandIds: [] }] })
  vi.runAllTimers()
  expect(api.saveStapleGroups).not.toHaveBeenCalled()
  store.setState({ strandGroups: [{ id: 'np', name: 'User edit', strandIds: ['s'] }] })
  vi.runAllTimers()
  expect(api.saveStapleGroups).toHaveBeenCalledTimes(1)
  store.setState({ strandGroups: [] })
  store.setState({ currentDesign: { id: 'different' } })
  vi.runAllTimers()
  expect(api.saveStapleGroups).toHaveBeenCalledTimes(1)
  close()
})
