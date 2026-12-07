import { expect, it } from 'vitest'
import { createModifierBaseDrill } from './modifier_base_drill.js'
it.each(['ctrlKey', 'shiftKey', 'metaKey'])('retains base granularity with %s through toggling the last base off', modifier => {
  let items = [{kind:'base',key:'a'}], level = 'default'
  const drill = createModifierBaseDrill(() => level, () => items)
  expect(drill.level({[modifier]:true})).toBe('base')
  items = []
  expect(drill.level({[modifier]:true})).toBe('base')
  expect(drill.level({})).toBe('default')
  expect(drill.level({[modifier]:true})).toBe('default')
  items = [{kind:'base'}]; level = 'strand'
  expect(drill.level({[modifier]:true})).toBe('strand')
})
it('respects mixed selections, Alt and explicit reset', () => {
  let items = [{kind:'base'}]
  const drill = createModifierBaseDrill(() => 'default', () => items)
  expect(drill.level({ctrlKey:true})).toBe('base')
  expect(drill.level({ctrlKey:true,altKey:true})).toBe('default')
  items.push({kind:'strand'})
  expect(drill.level({shiftKey:true})).toBe('default')
  items = [{kind:'base'}]; drill.level({ctrlKey:true}); drill.reset(); items=[]
  expect(drill.level({ctrlKey:true})).toBe('default')
})
